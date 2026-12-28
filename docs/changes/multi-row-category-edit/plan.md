# Multi-Row Category Edit

**Status:** Implemented (historical)

**Original branch:** `feature/multi-row-category-edit`

This is a curated record of the original change, not a current implementation specification.

## Goal

Allow users to select any combination of rows in the Transactions table and apply one category to all selected rows while retaining per-row inline editing.

## Implementation record

- Add a boolean selection column directly to the existing `st.data_editor`; no separate row-selection widget is required.
- Reuse `db.bulk_update_categories()` for persistence and recalculate the monthly settlement after a bulk update.
- Keep selection state separate from description, date, and category edit detection so selecting rows does not create pending edits.
- Use a stable editor key derived from the active filters, together with selection-reset state, so selections do not leak across filters or bulk operations.
- Preserve the existing AI autocategorization workflow.

## Verification

The original verification covered selecting consecutive and non-consecutive rows, applying a category, checking the reloaded values, confirming selection does not affect the pending-edit count, resetting selection after filter changes, and checking that autocategorization remains unchanged.
