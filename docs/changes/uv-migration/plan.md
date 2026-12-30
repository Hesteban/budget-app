# uv Migration

**Status:** Implemented

## Goal

Make uv and a committed lockfile the single dependency and command-management system for local development, CI, and Streamlit Community Cloud without changing application behavior.

The requirements are defined in [Engineering Standards](../../STANDARDS.md).

## Implementation steps

### 1. Declare the project and dependencies

**Files:** `pyproject.toml`, `.python-version`, `uv.lock`, `requirements.txt`, `requirements-test.txt`

- Add project metadata with `requires-python = ">=3.11"` and `[tool.uv] package = false`.
- Pin the development interpreter to Python 3.12 in `.python-version`.
- Move runtime dependencies from `requirements.txt` into `[project.dependencies]`, retaining their existing version constraints.
- Move pytest, pytest-playwright, and Playwright into the `dev` dependency group.
- Generate and commit `uv.lock`.
- Remove `requirements.txt` and `requirements-test.txt` so Streamlit and contributors have one dependency source.
- Keep `pytest.ini` unchanged; consolidating pytest configuration is not required for this migration.

### 2. Migrate CI

**File:** `.github/workflows/ci.yml`

- Install uv with the official setup action and enable its dependency cache.
- Use Python 3.12 and `uv sync --locked` in both test jobs.
- Run pytest, Playwright installation, Streamlit, and supporting Python commands through `uv run`.
- Preserve the existing unit-test and E2E behavior and environment variables.

### 3. Update operational documentation

**Files:** `README.md`, `AGENTS.md`, `docs/changes/uv-migration/plan.md`

- Replace pyenv, virtual-environment activation, and pip setup instructions with uv commands.
- Document `uv sync`, `uv run streamlit run main.py`, and uv-based test commands.
- Mark this plan implemented after verification. `docs/STANDARDS.md` remains proposed until the Ruff rollout is complete.

## Non-goals

- Adding Ruff, a task runner, pre-commit, or a type checker.
- Changing application code, database schema, or dependency versions beyond normal lockfile resolution.
- Consolidating unrelated configuration files.

## Verification

```bash
uv sync --locked
APP_ENV=test uv run pytest tests/unittests/ -v
APP_ENV=test uv run streamlit run main.py
```

With the test-mode server running in another terminal:

```bash
APP_ENV=test uv run pytest tests/e2e/ -v -m e2e
```

Also verify that CI uses no pip installation steps and that Streamlit Community Cloud detects `uv.lock` and deploys successfully. If branch deployment is available, validate it before merge; otherwise verify immediately after merge.
