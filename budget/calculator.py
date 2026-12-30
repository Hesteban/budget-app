"""
Settlement calculator.

Logic:
  total_common_per_user  = sum of transactions tagged 'common'
  fixed_per_user         = sum of active fixed expenses
  total_per_user         = total_common + fixed
  fair_share             = (total_laerke + total_hector) / 2
  balance                = total_laerke - total_hector  (positive → Laerke paid more)
  delta                  = abs(balance) / 2
  who_pays_whom          = "Hector pays Laerke €X" or vice versa

Fixed expenses auto-carry: when a new month is opened (first upload for that
month), copy all active fixed expenses from the most recent previous month
that has data (or from the base fixed_expenses table).
"""

from __future__ import annotations

import re

from budget import db

# Matches credit-card reconciliation entries on the account, e.g.:
#   "REC.MCARD 05/01/2026 MOD.ACUM."
_MCARD_RE = re.compile(r"REC\.MCARD\s+\d{2}/\d{2}/\d{4}", re.IGNORECASE)

# Payroll description keywords (case-insensitive substring match on transaction description)
_LAERKE_PAYROLL_KW = "MONKIMUN"
_HECTOR_PAYROLL_KW = "TELFISA"


def ensure_month_exists(month: int, year: int) -> None:
    """
    Called before the first import of a month.
    Ensures a monthly_summary row exists and that fixed expenses are recorded.
    Fixed expenses live in the fixed_expenses table directly (not per-month),
    so no copy is needed — they are always pulled live.
    This function just guarantees a monthly_summary seed row exists.
    """
    existing = db.get_monthly_summary(month, year)
    if existing is None:
        db.upsert_monthly_summary(
            {
                "month": month,
                "year": year,
                "laerke_common": 0,
                "hector_common": 0,
                "fixed_laerke": 0,
                "fixed_hector": 0,
                "laerke_personal": 0,
                "hector_personal": 0,
                "balance": 0,
                "who_pays_whom": None,
            }
        )


def calculate_settlement(month: int, year: int) -> dict:
    """
    Recompute and persist the monthly summary for the given month/year.
    Returns the summary dict.
    """
    transactions = db.get_transactions(month, year)
    fixed_expenses = db.get_fixed_expenses(year=year)
    direct_expenses = db.get_direct_expenses(year=year)

    # --- Common transactions per user (expenses net of refunds) ---
    laerke_common_tx = [
        t for t in transactions if t["user"] == "Laerke" and t["category"] == "common"
    ]
    hector_common_tx = [
        t for t in transactions if t["user"] == "Hector" and t["category"] == "common"
    ]
    laerke_common = sum(-t["amount"] for t in laerke_common_tx)
    hector_common = sum(-t["amount"] for t in hector_common_tx)

    # --- Personal transactions per user ---
    # Exclude account-side card reconciliation rows — spending already captured
    # on the card; the REC.MCARD entry is just the repayment transfer.
    laerke_personal_tx = [
        t
        for t in transactions
        if t["user"] == "Laerke"
        and t["category"] == "personal"
        and (
            # Expenses: any negative personal transaction except REC.MCARD account entries
            (
                t["amount"] < 0
                and not (
                    t["source"] == "account"
                    and _MCARD_RE.search(t["description"] or "")
                )
            )
            # Refunds: only card-source credits (account credits are income/transfers, not refunds)
            or (t["amount"] > 0 and t["source"] == "card")
        )
    ]
    hector_personal_tx = [
        t
        for t in transactions
        if t["user"] == "Hector"
        and t["category"] == "personal"
        and (
            (
                t["amount"] < 0
                and not (
                    t["source"] == "account"
                    and _MCARD_RE.search(t["description"] or "")
                )
            )
            or (t["amount"] > 0 and t["source"] == "card")
        )
    ]
    laerke_personal = sum(-t["amount"] for t in laerke_personal_tx)
    hector_personal = sum(-t["amount"] for t in hector_personal_tx)

    # --- Active fixed expenses per user ---
    fixed_laerke = sum(
        fe["amount"] for fe in fixed_expenses if fe["user"] == "Laerke" and fe["active"]
    )
    fixed_hector = sum(
        fe["amount"] for fe in fixed_expenses if fe["user"] == "Hector" and fe["active"]
    )

    # --- Income per user (payroll credits) ---
    laerke_income = sum(
        t["amount"]
        for t in transactions
        if t["user"] == "Laerke"
        and _LAERKE_PAYROLL_KW in (t["description"] or "").upper()
        and t["amount"] > 0
    )
    hector_income = sum(
        t["amount"]
        for t in transactions
        if t["user"] == "Hector"
        and _HECTOR_PAYROLL_KW in (t["description"] or "").upper()
        and t["amount"] > 0
    )

    # --- Settlement (50/50 on common + fixed) ---
    total_laerke = laerke_common + fixed_laerke
    total_hector = hector_common + fixed_hector
    total_combined = total_laerke + total_hector
    fair_share = total_combined / 2

    # Positive → Laerke paid more than her share → Hector owes Laerke
    balance = total_laerke - fair_share  # amount Laerke is owed (or owes if negative)

    if balance > 0.005:
        who_pays_whom = f"Hector pays Laerke €{balance:.2f}"
    elif balance < -0.005:
        who_pays_whom = f"Laerke pays Hector €{abs(balance):.2f}"
    else:
        who_pays_whom = "All settled ✓"

    # --- Direct expenses (shared household costs settled outside the app) ---
    direct_per_person = sum(de["amount"] for de in direct_expenses if de["active"]) / 2

    laerke_savings = laerke_income - laerke_personal - fair_share - direct_per_person
    hector_savings = hector_income - hector_personal - fair_share - direct_per_person

    summary = {
        "month": month,
        "year": year,
        "laerke_common": round(laerke_common, 2),
        "hector_common": round(hector_common, 2),
        "fixed_laerke": round(fixed_laerke, 2),
        "fixed_hector": round(fixed_hector, 2),
        "laerke_personal": round(laerke_personal, 2),
        "hector_personal": round(hector_personal, 2),
        "balance": round(balance, 2),
        "who_pays_whom": who_pays_whom,
        "fair_share": round(fair_share, 2),
        "laerke_income": round(laerke_income, 2),
        "hector_income": round(hector_income, 2),
        "laerke_savings": round(laerke_savings, 2),
        "hector_savings": round(hector_savings, 2),
        "direct_per_person": round(direct_per_person, 2),
    }

    db.upsert_monthly_summary(summary)
    return summary


def get_or_calculate(month: int, year: int) -> dict | None:
    """Return existing summary or calculate fresh if transactions exist."""
    txs = db.get_transactions(month, year)
    if not txs:
        return None
    return calculate_settlement(month, year)
