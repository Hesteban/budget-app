# Transaction categorization for accurate settlement

## Source and purpose

This is a synthetic companion requirement source for [Issue #40](https://github.com/Hesteban/budget-app/issues/40), created for the QA AI SDLC pilot. It supplements the user story and acceptance criteria in that Issue; it is not a test plan or an implementation specification.

## Category requirements

- A `common` expense is shared by the two users and contributes to the shared-expense settlement using a 50/50 split.
- A `personal` expense belongs to one user and is excluded from the shared-expense balance.
- When a user changes a transaction's category to `common` or `personal` and saves it, the saved category remains unchanged after the transaction is reloaded.
- After a category is saved and the monthly settlement is recalculated, the monthly summary reflects the saved category.

## Synthetic March 2026 settlement example

The following fictional users and transactions are synthetic pilot data. Assume they are the only expenses affecting this March 2026 settlement.

| Date | Synthetic user | Description | Category | Amount (EUR) |
| --- | --- | --- | --- | ---: |
| 2026-03-03 | Synthetic User A | Shared groceries | `common` | 60.00 |
| 2026-03-10 | Synthetic User B | Shared transport | `common` | 20.00 |
| 2026-03-15 | Synthetic User A | Personal hobby | `personal` | 30.00 |

The independently calculated expected settlement is:

1. Shared-expense total: EUR 60.00 + EUR 20.00 = **EUR 80.00**.
2. Each user's 50% fair share: EUR 80.00 / 2 = **EUR 40.00**.
3. Synthetic User A paid EUR 60.00 of common expenses, which is EUR 20.00 more than that user's fair share.
4. Synthetic User B paid EUR 20.00 of common expenses, which is EUR 20.00 less than that user's fair share.
5. Therefore, **Synthetic User B owes Synthetic User A EUR 20.00**.
6. Synthetic User A's EUR 30.00 personal expense does not change the shared-expense total, either user's fair share, or the settlement balance.

## Synthetic-data and security constraints

- Use only fictional users and transactions dated in March 2026. The existing synthetic March 2026 dataset may be reused where suitable.
- Do not use real personal or financial information, real bank files, production credentials, or secrets.
- The example values in this document are synthetic and must not be replaced with real financial data.

## Open questions

The following behavior is intentionally unspecified, consistent with Issue #40:

- What should happen when saving a category fails?
- What should happen when two users edit the same transaction concurrently?

These questions remain open. This document does not prescribe failure handling, conflict resolution, or concurrency behavior.
