# Ruff Quality Gates

**Status:** Implemented

## Goal

Establish a small, reproducible formatting and linting baseline locally and in CI without changing application behavior.

The requirements and initial rule set are defined in [Engineering Standards](../../STANDARDS.md). This change depends on the uv migration.

## Implementation steps

### 1. Add and configure Ruff

**Files:** `pyproject.toml`, `uv.lock`

- Add Ruff to the `dev` dependency group, constrained to the selected minor version.
- Set `target-version = "py311"` and `line-length = 88`.
- Enable `E4`, `E7`, `E9`, `F`, and `I` only.
- Update the lockfile through uv.

### 2. Establish the clean baseline

**Files:** Python source and test files reported by Ruff

- Preserve or coordinate unrelated working-tree changes before running repository-wide fixes; do not silently include untracked work in the change.
- Run `uv run ruff check --fix .` and review every automatic fix.
- Run `uv run ruff format .` as a separate mechanical change so formatting is easy to review.
- Resolve any remaining findings manually without broad suppressions or unrelated refactoring.
- Repeat the read-only checks until the repository is clean.

The initial read-only assessment found automatically fixable import and Pyflakes findings and substantial formatting drift. Reassess during implementation rather than treating those counts as stable.

### 3. Enforce checks in CI

**File:** `.github/workflows/ci.yml`

Add separate non-mutating steps to the existing unit-test job:

```bash
uv run ruff check .
uv run ruff format --check .
```

Keep the existing unit-test and E2E jobs and their dependency order.

### 4. Complete documentation

**Files:** `docs/STANDARDS.md`, `README.md`, `AGENTS.md`, `docs/changes/ruff-quality-gates/plan.md`

- Document local fix and read-only verification commands.
- Mark the engineering standards active and this plan implemented.
- Do not add a task runner or Git-hook layer.

## Non-goals

- Enabling `ALL`, bugbear, upgrade, security, or other rule families.
- Adding type checking, coverage thresholds, npm, Poe, or pre-commit.
- Changing application behavior or performing unrelated cleanup.

## Verification

```bash
uv sync --locked
uv run ruff check .
uv run ruff format --check .
APP_ENV=test uv run pytest tests/unittests/ -v
APP_ENV=test uv run streamlit run main.py
```

With the test-mode server running in another terminal:

```bash
APP_ENV=test uv run pytest tests/e2e/ -v -m e2e
```

E2E verification is required because the formatter may touch Streamlit pages. Review the final diff to confirm it contains only configuration, documentation, safe lint fixes, and formatting.
