# Documentation

This directory is the canonical documentation source for the project and for AI-assisted development.

## Living documents

Living documents describe the project's current state and must be updated in the same PR as relevant changes.

- [Engineering standards](STANDARDS.md) — tooling, dependency, code-quality, testing, CI, and documentation requirements. Currently proposed until the uv and Ruff rollouts are complete.
- `SPEC.md` — planned product and domain specification derived from the current code. It has not been created yet.

## Change records

Each accepted change has a directory under `changes/`. Use `requirements.md` for change-specific requirements and acceptance criteria, and `plan.md` for the implementation approach and verification.

### Planned changes

- [uv migration](changes/uv-migration/plan.md)
- [Ruff quality gates](changes/ruff-quality-gates/plan.md)

### Historical changes

- [Transaction categorization requirements](changes/transaction-categorization/requirements.md)
- [Multi-row category edit](changes/multi-row-category-edit/plan.md)
- [Autocategorization summary](changes/autocategorization-summary/plan.md)
- [Monthly AI summary](changes/monthly-ai-summary/plan.md)

Historical records preserve the goals and decisions of completed work. They are not current implementation specifications; use the living documents and current code for present behavior.

## Documentation workflow

1. Use the ignored root `plans/` directory for temporary drafts. Its contents are not authoritative AI context.
2. Promote accepted work to `docs/changes/<change-name>/` with concise requirements and/or a plan.
3. Give plans a status: `Planned`, `In progress`, or `Implemented`.
4. Update affected living documents in the same PR as the change.
5. Keep records concise. Do not retain obsolete code snippets, line-number references, or instructions that could be mistaken for current guidance.
