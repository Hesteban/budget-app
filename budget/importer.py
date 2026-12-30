"""
XLS/XLSX and CSV importer for bank exports.

Supports the following formats:
  - XLS/XLSX "account"  : Fecha de operación | Fecha valor | Concepto | Importe | Divisa | Saldo | Nº mov | Oficina
  - XLS/XLSX "card"     : Fecha operación | Hora | Nombre comercio | Concepto | Importe | Divisa
  - CSV                 : dispatched to a CSVParser from budget.csv_importers (registry).
                         TradeBankCSV is the first concrete implementation.
"""

from __future__ import annotations

import io
from datetime import date

import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------------
# Configuration — driven by .streamlit/secrets.toml [bank] header_row
# Falls back to 10 (row 11 in Excel) if secrets not available.
# ---------------------------------------------------------------------------
try:
    BANK_HEADER_ROW: int = int(st.secrets["bank"]["header_row"])
except Exception:
    BANK_HEADER_ROW: int = 10  # 0-based: row 11 in Excel

ACCOUNT_COLS = {"fecha de operación", "concepto", "importe", "saldo"}
CARD_COLS = {"fecha operación", "nombre comercio", "importe", "hora"}


def detect_format(df: pd.DataFrame) -> str:
    """Return 'account', 'card', or raise ValueError."""
    cols_lower = {c.lower().strip() for c in df.columns}
    if ACCOUNT_COLS.issubset(cols_lower):
        return "account"
    if CARD_COLS.issubset(cols_lower):
        return "card"
    raise ValueError(f"Unrecognised XLS format. Detected columns: {list(df.columns)}")


def _clean_amount(val) -> float | None:
    """Convert various amount representations to float."""
    if pd.isna(val):
        return None
    s = str(val).strip().replace("\xa0", "").replace(" ", "")
    # Handle European decimal comma
    # Remove thousands separator (dot) if followed by 3 digits, then swap comma→dot
    import re

    s = re.sub(r"\.(?=\d{3}(?:[,\.]|$))", "", s)
    s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _parse_date(val) -> date | None:
    if pd.isna(val):
        return None
    if isinstance(val, (pd.Timestamp, date)):
        return pd.Timestamp(val).date()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return pd.to_datetime(str(val), format=fmt).date()
        except Exception:
            pass
    return None


def parse_account_format(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise account movement export."""
    # Normalise column names
    df.columns = [c.lower().strip() for c in df.columns]
    df = df.rename(
        columns={
            "fecha de operación": "date",
            "concepto": "description",
            "importe": "amount",
        }
    )
    df = df[["date", "description", "amount"]].copy()
    df["date"] = df["date"].apply(_parse_date)
    df["amount"] = df["amount"].apply(_clean_amount)
    df["source"] = "account"
    return df.dropna(subset=["date", "amount"])


def parse_card_format(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise card movement export."""
    df.columns = [c.lower().strip() for c in df.columns]
    df = df.rename(
        columns={
            "fecha operación": "date",
            "nombre comercio": "description",
            "importe": "amount",
        }
    )
    # Some card exports use 'concepto' as description fallback
    if "description" not in df.columns and "concepto" in df.columns:
        df["description"] = df["concepto"]
    df = df[["date", "description", "amount"]].copy()
    df["date"] = df["date"].apply(_parse_date)
    df["amount"] = df["amount"].apply(_clean_amount)
    df["source"] = "card"
    return df.dropna(subset=["date", "amount"])


def load_xls(file_bytes: bytes, filename: str) -> pd.DataFrame:
    """Read raw XLS/XLSX bytes into a DataFrame, skipping bank header rows."""
    buf = io.BytesIO(file_bytes)
    engine = "xlrd" if filename.lower().endswith(".xls") else "openpyxl"
    df = pd.read_excel(buf, engine=engine, header=BANK_HEADER_ROW)
    # Sanity check: if none of the expected columns are found, fall back to
    # auto-detection (header=None then find the right row)
    cols_lower = {str(c).lower().strip() for c in df.columns}
    if not (ACCOUNT_COLS | CARD_COLS) & cols_lower:
        buf.seek(0)
        raw = pd.read_excel(buf, engine=engine, header=None)
        for i, row in raw.iterrows():
            row_vals = {str(v).lower().strip() for v in row.values if pd.notna(v)}
            if ACCOUNT_COLS & row_vals or CARD_COLS & row_vals:
                buf.seek(0)
                df = pd.read_excel(buf, engine=engine, header=i)
                break
    return df


def load_csv(file_bytes: bytes) -> pd.DataFrame:
    """Read raw CSV bytes into a DataFrame."""
    buf = io.BytesIO(file_bytes)
    return pd.read_csv(buf)


def _post_process(
    df: pd.DataFrame,
    user: str,
    month: int | None = None,
    year: int | None = None,
) -> pd.DataFrame:
    """
    Common normalisation applied to both XLS and CSV parsed DataFrames.

    - Assigns user / month / year.
    - Default category='uncategorized' and reasoning='', then runs `apply_rules`.
    - Converts date objects to ISO 'YYYY-MM-DD' strings (idempotent if already a string).
    - Strips description, drops null amounts, dedups on (user, date, description, amount, source).

    `month` and `year` are passed for single-month parsing; when omitted
    (bulk parsing) they are derived from each row's date.
    """
    df = df.copy()
    df["user"] = user
    if month is not None:
        df["month"] = month
    else:
        df["month"] = df["date"].apply(
            lambda d: d.month if hasattr(d, "month") else None
        )
    if year is not None:
        df["year"] = year
    else:
        df["year"] = df["date"].apply(lambda d: d.year if hasattr(d, "year") else None)

    df["category"] = "uncategorized"
    df["reasoning"] = ""
    from budget.rule_categorizer import apply_rules

    df = apply_rules(df)
    df["date"] = df["date"].apply(
        lambda d: (
            d.isoformat() if hasattr(d, "isoformat") and not isinstance(d, str) else d
        )
    )
    df["description"] = df["description"].fillna("").str.strip()

    df = df[df["amount"].notna()].copy()
    df = df.drop_duplicates(subset=["user", "date", "description", "amount", "source"])
    return df


def _parse_csv_bank_file(
    file_bytes: bytes,
    filename: str,
    user: str,
    month: int,
    year: int,
) -> tuple[pd.DataFrame, str]:
    """
    Parse a CSV bank export by dispatching to a registered CSVParser.

    Returns (df, fmt) where fmt is the parser's `name` (e.g. 'card' for TradeBankCSV).
    Raises ValueError if no registered parser matches the columns.
    """
    from budget.csv_importers import detect_csv_parser

    raw = load_csv(file_bytes)
    raw = raw.dropna(how="all").reset_index(drop=True)

    parser = detect_csv_parser(raw)  # raises ValueError if no match

    df = parser.parse(raw)

    mask = (df["date"].apply(lambda d: d.month if d else None) == month) & (
        df["date"].apply(lambda d: d.year if d else None) == year
    )
    df = df.loc[mask].copy()

    df = _post_process(df, user, month, year)
    return df, parser.name


def parse_bank_file(
    file_bytes: bytes,
    filename: str,
    user: str,
    month: int,
    year: int,
) -> tuple[pd.DataFrame, str]:
    """
    Parse a bank export file (XLS/XLSX or CSV) and return a normalised DataFrame
    ready for Supabase insertion, plus the detected format string.

    CSV files are dispatched to the CSVParser registry in budget.csv_importers.
    XLS/XLSX files use the legacy account/card format detection.

    Returned DataFrame columns:
        user, month, year, date (str ISO), description, amount, source, category, reasoning
    """
    if filename.lower().endswith(".csv"):
        return _parse_csv_bank_file(file_bytes, filename, user, month, year)

    raw = load_xls(file_bytes, filename)

    # Drop fully empty rows/cols
    raw = raw.dropna(how="all").reset_index(drop=True)

    fmt = detect_format(raw)

    if fmt == "account":
        df = parse_account_format(raw)
    else:
        df = parse_card_format(raw)

    # Filter to the selected month/year
    mask = (df["date"].apply(lambda d: d.month if d else None) == month) & (
        df["date"].apply(lambda d: d.year if d else None) == year
    )
    df = df.loc[mask].copy()

    df = _post_process(df, user, month, year)
    return df, fmt


def parse_bank_file_bulk(
    file_bytes: bytes,
    filename: str,
    user: str,
) -> tuple[pd.DataFrame, str]:
    """
    Parse a bank export file (XLS/XLSX) and return a normalised DataFrame
    containing transactions for ALL months in the file (no month/year filtering).
    Month and year are derived from each row's date.

    Returned DataFrame columns:
        user, month, year, date (str ISO), description, amount, source, category, reasoning
    """
    if filename.lower().endswith(".csv"):
        raise NotImplementedError(
            "CSV bulk import is not yet supported. Use single-month upload for CSV files."
        )

    raw = load_xls(file_bytes, filename)

    # Drop fully empty rows/cols
    raw = raw.dropna(how="all").reset_index(drop=True)

    fmt = detect_format(raw)

    if fmt == "account":
        df = parse_account_format(raw)
    else:
        df = parse_card_format(raw)

    # Derive month and year from date (no filtering)
    df["month"] = df["date"].apply(lambda d: d.month if d else None)
    df["year"] = df["date"].apply(lambda d: d.year if d else None)

    df = _post_process(df, user)
    return df, fmt


def df_to_records(df: pd.DataFrame) -> list[dict]:
    """Convert DataFrame to list of dicts for Supabase upsert."""
    cols = [
        "user",
        "month",
        "year",
        "date",
        "description",
        "amount",
        "source",
        "category",
        "reasoning",
    ]
    return df[cols].to_dict(orient="records")
