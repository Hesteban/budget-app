# Monthly AI Summary

**Status:** Implemented (historical)

**Original branch:** `feature/monthly-ai-summary`

This is a curated record of the original change, not a current implementation specification.

## Goal

Allow Laerke and Hector to generate an on-demand English Markdown narrative of a month's common, personal, and fixed spending, persist it, and read it later without regenerating it.

## Implementation record

- Extend the repository protocol, Supabase implementation, fake repository, and database delegates with monthly-report read and upsert operations.
- Persist reports in a `monthly_reports` table with a uniqueness constraint on `(month, year)` and a generation timestamp.
- Generate the report through an AI agent using monthly transactions and fixed expenses. The AI agent modules now live under `budget/agents/`.
- Include household totals, notable common transactions, each user's personal spending, fixed expenses, and key observations.
- Provide generate and regenerate actions, persist the generated content, and keep the displayed report in Streamlit session state.
- Do not require all transactions to be categorized before generating a report.

## Verification

The original verification required existing unit tests to remain green, fake-repository round trips to work without Supabase, and manual checks of report generation, persistence, reload, and regeneration. The original change did not add E2E coverage; current changes must follow the testing requirements in `docs/STANDARDS.md`.
