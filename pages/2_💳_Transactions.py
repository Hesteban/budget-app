"""
Page 2 — View and categorise transactions for a given month.
Shows a 🔴 badge in the sidebar when uncategorised transactions exist.
"""

import calendar

import pandas as pd
import streamlit as st

from budget import calculator, db
from budget.agents import ai_summarizer

if not st.session_state.get("authenticated"):
    st.warning("Please log in from the Home page.")
    st.stop()

active_user: str = st.session_state.get("active_user", "")


with st.sidebar:
    st.header("Filter")
    col1, col2 = st.columns(2)
    with col1:
        month = st.selectbox(
            "Month",
            options=list(range(1, 13)),
            format_func=lambda m: calendar.month_name[m],
            index=pd.Timestamp.now().month - 1,
            key="tx_month",
        )
    with col2:
        year = st.number_input(
            "Year",
            min_value=2020,
            max_value=2100,
            value=pd.Timestamp.now().year,
            step=1,
            key="tx_year",
        )
    month = int(month)
    year = int(year)

    user_filter = st.selectbox(
        "User",
        options=["All", "Laerke", "Hector"],
        index=0,
        key="tx_user_filter",
    )
    cat_filter = st.selectbox(
        "Category",
        options=["All", "uncategorized", "personal", "common", "covered"],
        index=0,
        key="tx_cat_filter",
    )

all_tx = db.get_transactions(
    month, year, user=None if user_filter == "All" else user_filter
)

has_uncategorized = any(t["category"] == "uncategorized" for t in all_tx)

# Page title with badge
badge = " 🔴" if has_uncategorized else ""
st.title(f"💳 Transactions{badge}")
st.caption(
    f"**{calendar.month_name[month]} {year}** — "
    f"{len(all_tx)} transaction(s) loaded"
    + (" — 🔴 Uncategorised transactions remain" if has_uncategorized else "")
)

if not all_tx:
    st.info("No transactions found. Upload a bank file first.")
    st.stop()

# Apply category filter
if cat_filter != "All":
    display_tx = [t for t in all_tx if t["category"] == cat_filter]
else:
    display_tx = all_tx

df = pd.DataFrame(display_tx)
df = df[["id", "user", "date", "description", "amount", "source", "category"]].copy()
df["date"] = pd.to_datetime(df["date"]).dt.strftime("%d/%m/%Y")
df["amount"] = df["amount"].apply(lambda x: float(x))
# ponytail: selection column is the cheapest multi-row selector available
# in st.data_editor; no extra widget or dependency needed.
df["select"] = False

# Category column as a selectable type
CATEGORIES = ["uncategorized", "personal", "common", "covered"]

edited_df = st.data_editor(
    df,
    column_config={
        "id": None,  # hidden
        "select": st.column_config.CheckboxColumn("✓", width="small"),
        "user": st.column_config.TextColumn("User", disabled=True, width="small"),
        "date": st.column_config.TextColumn("Date", disabled=False, width="small"),
        "description": st.column_config.TextColumn(
            "Description", disabled=False, width="large"
        ),
        "amount": st.column_config.NumberColumn(
            "Amount (€)", disabled=True, format="€%.2f", width="small"
        ),
        "source": st.column_config.TextColumn("Source", disabled=True, width="small"),
        "category": st.column_config.SelectboxColumn(
            "Category",
            options=CATEGORIES,
            required=True,
            width="medium",
        ),
    },
    hide_index=True,
    use_container_width=True,
    num_rows="fixed",
    # ponytail: changing filters resets the selection for free via key change;
    # tx_sel_gen does the same after a bulk apply.
    key=f"tx_editor_{month}_{year}_{user_filter}_{cat_filter}_"
    f"{st.session_state.get('tx_sel_gen', 0)}",
)

desc_changed = edited_df[edited_df["description"] != df["description"]]
cat_changed = edited_df[edited_df["category"] != df["category"]]
date_changed = edited_df[edited_df["date"] != df["date"]]
total_changes = len(desc_changed) + len(cat_changed) + len(date_changed)

# ponytail: selected rows are computed once after the data editor so both
# Save changes and Apply to selected can reuse the same frame.
selected = edited_df[edited_df["select"]]

st.divider()

edit_col, bulk_col = st.columns([1, 1])

with edit_col:
    if st.button("＋ Add Transaction", use_container_width=True):
        st.session_state["show_add_tx_form"] = True

    if st.button(
        f"💾 Save changes ({total_changes} pending)",
        type="primary",
        disabled=total_changes == 0,
        use_container_width=True,
    ):
        bad_dates = []
        for _, row in date_changed.iterrows():
            try:
                pd.to_datetime(row["date"], format="%d/%m/%Y")
            except ValueError:
                bad_dates.append(row["date"])
        if bad_dates:
            for d in bad_dates:
                st.error(f"Invalid date '{d}' — expected DD/MM/YYYY.")
        else:
            with st.spinner("Saving…"):
                for _, row in desc_changed.iterrows():
                    db.update_transaction_description(row["id"], row["description"])
                for _, row in date_changed.iterrows():
                    iso_date = pd.to_datetime(row["date"], format="%d/%m/%Y").strftime(
                        "%Y-%m-%d"
                    )
                    db.update_transaction_date(row["id"], iso_date)
                if len(cat_changed) > 0:
                    cat_updates = cat_changed[["id", "category"]].to_dict(
                        orient="records"
                    )
                    db.bulk_update_categories(cat_updates)
                calculator.calculate_settlement(month, year)
            st.success(f"Saved {total_changes} change(s) and updated settlement.")
            st.rerun()

with bulk_col:
    st.caption("Bulk category")
    bulk_category = st.selectbox(
        "Set category for selected rows",
        options=CATEGORIES,
        index=CATEGORIES.index("common"),
        key="bulk_category",
        label_visibility="collapsed",
    )
    already_same = not selected.empty and (selected["category"] == bulk_category).all()
    if st.button(
        f"Apply to selected ({len(selected)})",
        disabled=len(selected) == 0 or already_same,
        type="primary" if len(selected) > 0 else "secondary",
        use_container_width=True,
    ):
        if total_changes > 0:
            st.warning(
                "You have unsaved row edits. Save or discard them before bulk-applying."
            )
        else:
            updates = [
                {"id": row["id"], "category": bulk_category}
                for _, row in selected.iterrows()
            ]
            db.bulk_update_categories(updates)
            calculator.calculate_settlement(month, year)
            st.session_state["tx_sel_gen"] = st.session_state.get("tx_sel_gen", 0) + 1
            st.rerun()

# Add transaction form (full width, below the action bar)
if st.session_state.get("show_add_tx_form"):
    with st.form(key=f"add_tx_form_{month}_{year}", clear_on_submit=True):
        col_date, col_desc, col_amount = st.columns([1, 2, 1])
        with col_date:
            new_date = st.date_input(
                "Date", value=pd.Timestamp.today(), key="new_tx_date"
            )
        with col_desc:
            new_description = st.text_input(
                "Description", placeholder="e.g. Grocery shopping", key="new_tx_desc"
            )
        with col_amount:
            new_amount = st.number_input("Amount (€)", step=0.01, key="new_tx_amount")
        col_source, col_cat = st.columns(2)
        with col_source:
            new_source = st.selectbox(
                "Source", options=["account", "card"], key="new_tx_source"
            )
        with col_cat:
            new_category = st.selectbox(
                "Category", options=CATEGORIES, key="new_tx_category"
            )
        submitted = st.form_submit_button("Add", type="primary")
        if submitted:
            if not active_user:
                st.error("No active user. Please log in from the Home page.")
            elif not new_description:
                st.error("Please fill in all required fields.")
            elif new_amount is None:
                st.error("Please fill in all required fields.")
            elif new_date.month != month or new_date.year != year:
                st.error(f"Date must be within {calendar.month_name[month]} {year}.")
            else:
                new_tx = {
                    "user": active_user,
                    "month": month,
                    "year": year,
                    "date": new_date.isoformat(),
                    "description": new_description,
                    "amount": new_amount,
                    "source": new_source,
                    "category": new_category,
                    "reasoning": "",
                }
                db.upsert_transactions([new_tx])
                calculator.calculate_settlement(month, year)
                st.session_state["show_add_tx_form"] = False
                st.rerun()
    if st.button("Cancel"):
        st.session_state["show_add_tx_form"] = False
        st.rerun()

uncategorized_rows = [t for t in all_tx if t["category"] == "uncategorized"]
if st.button(
    f"🤖 Auto-categorize ({len(uncategorized_rows)} left)",
    disabled=len(uncategorized_rows) == 0,
    use_container_width=True,
):
    from budget.agents.ai_categorizer import (  # noqa: PLC0415
        CONFIDENCE_THRESHOLD,
        categorize_transaction,
    )

    updates = []
    categorized_results = []
    skipped_results = []
    placeholder = st.empty()
    total = len(uncategorized_rows)
    for i, tx in enumerate(uncategorized_rows, start=1):
        placeholder.caption(f"Categorizing {i}/{total}: {tx['description']}…")
        result = categorize_transaction(tx["description"], tx["amount"], tx["source"])
        entry = {
            "description": tx["description"],
            "amount": tx["amount"],
            "category": result.category,
            "confidence": result.confidence,
            "reasoning": result.reasoning,
        }
        if result.confidence >= CONFIDENCE_THRESHOLD:
            updates.append(
                {
                    "id": tx["id"],
                    "category": result.category,
                    "reasoning": result.reasoning,
                }
            )
            categorized_results.append(entry)
        else:
            skipped_results.append(entry)
    placeholder.empty()
    if updates:
        db.bulk_update_categories(updates)
        calculator.calculate_settlement(month, year)
    st.session_state["categorization_results"] = {
        "categorized": categorized_results,
        "skipped": skipped_results,
    }
    st.rerun()

# Running totals (full width, below the action bar)
common_df = edited_df[edited_df["category"] == "common"]
personal_df = edited_df[edited_df["category"] == "personal"]
uncategorized_df = edited_df[edited_df["category"] == "uncategorized"]

st.caption(
    f"**Common:** €{abs(common_df['amount'].sum()):.2f} &nbsp;|&nbsp; "
    f"**Personal:** €{abs(personal_df['amount'].sum()):.2f} &nbsp;|&nbsp; "
    f"**Uncategorised:** {len(uncategorized_df)}"
)

# --- Autocategorization summary (session-only) ---
if "categorization_results" in st.session_state:
    results = st.session_state["categorization_results"]
    categorized = results["categorized"]
    skipped = results["skipped"]

    with st.expander(
        f"🤖 Auto-categorization Summary — "
        f"{len(categorized)} categorized, {len(skipped)} skipped",
        expanded=True,
    ):
        if categorized:
            st.subheader("✅ Categorized")
            cat_df = pd.DataFrame(categorized)
            cat_df["confidence"] = cat_df["confidence"].apply(lambda x: f"{x:.0%}")
            cat_df["amount"] = cat_df["amount"].apply(lambda x: f"€{abs(x):.2f}")
            st.dataframe(
                cat_df[
                    ["description", "amount", "category", "confidence", "reasoning"]
                ],
                column_config={
                    "description": "Description",
                    "amount": "Amount",
                    "category": "Category",
                    "confidence": "Confidence",
                    "reasoning": "Reasoning",
                },
                hide_index=True,
                use_container_width=True,
            )
        else:
            st.info("No transactions were auto-categorized.")

        if skipped:
            st.subheader("⏭️ Skipped (low confidence)")
            skip_df = pd.DataFrame(skipped)
            skip_df["confidence"] = skip_df["confidence"].apply(lambda x: f"{x:.0%}")
            skip_df["amount"] = skip_df["amount"].apply(lambda x: f"€{abs(x):.2f}")
            st.dataframe(
                skip_df[["description", "amount", "confidence", "reasoning"]],
                column_config={
                    "description": "Description",
                    "amount": "Amount",
                    "confidence": "Confidence",
                    "reasoning": "Reasoning",
                },
                hide_index=True,
                use_container_width=True,
            )

        if st.button("Dismiss summary"):
            del st.session_state["categorization_results"]
            st.rerun()


# --- Monthly Summary section ---
st.divider()
st.subheader("📝 Monthly Summary")

# On page load: hydrate summary from DB into session state
summary_key = f"monthly_summary_{month}_{year}"
if summary_key not in st.session_state:
    st.session_state[summary_key] = db.get_monthly_report(month, year)  # str | None

existing_report = st.session_state[summary_key]

if existing_report:
    # Show report + regenerate button
    with st.expander("View report", expanded=True):
        st.markdown(existing_report)
    if st.button("🔄 Regenerate summary"):
        with st.spinner("Generating summary…"):
            content = ai_summarizer.generate_monthly_summary(month, year)
        db.upsert_monthly_report(month, year, content)
        st.session_state[summary_key] = content
        st.rerun()
else:
    # No report yet
    st.caption("No summary generated yet for this month.")
    if st.button("🤖 Generate Monthly Summary"):
        with st.spinner("Generating summary…"):
            content = ai_summarizer.generate_monthly_summary(month, year)
        db.upsert_monthly_report(month, year, content)
        st.session_state[summary_key] = content
        st.rerun()
