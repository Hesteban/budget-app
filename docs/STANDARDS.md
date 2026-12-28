# Engineering Standards

**Status:** Proposed

These are the target engineering requirements for the project. The uv migration activates the dependency and command standards; the Ruff change activates the formatting and linting gates. Until those changes land, the existing setup instructions in `README.md` and `AGENTS.md` remain operational.

## Python and environment

- Maintain compatibility with Python 3.11 and later.
- Use Python 3.12 for development and CI.
- Use uv to manage the project environment in `.venv`.
- Use `uv run` for project commands; manual virtual-environment activation is not required.

## Dependency management

- Declare runtime dependencies in `[project.dependencies]` in `pyproject.toml`.
- Declare test and quality tools in the `dev` dependency group.
- Set `[tool.uv] package = false`; this repository is an application, not a distributable package.
- Commit `uv.lock` and never edit it manually.
- Add dependencies with `uv add` or `uv add --group dev` rather than installing them ad hoc.
- Use `uv sync --locked` in CI so the lockfile is the reproducible dependency source.
- Do not maintain parallel `requirements.txt` files after the uv migration. Streamlit Community Cloud uses the committed `uv.lock` directly.
- Upgrade dependencies deliberately and verify the application and tests; do not combine unrelated upgrades with feature work.
- Constrain Ruff to a minor version so formatting and lint rules change only through intentional upgrades.

## Formatting and linting

Use Ruff for both formatting and linting with this initial policy:

```toml
[tool.ruff]
target-version = "py311"
line-length = 88

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I"]
```

- `E4`, `E7`, and `E9` cover import, statement, and syntax-related errors.
- `F` covers Pyflakes findings such as unused imports and undefined names.
- `I` enforces deterministic import ordering.
- Apply safe automatic fixes locally, then review the resulting diff.
- CI checks must not modify source files.
- Do not use blanket rule disables, broad `noqa` suppressions, or `select = ["ALL"]`.
- Add rule families or per-file exceptions only for a demonstrated need.

## Standard commands

```bash
# Create or update the local environment
uv sync

# Apply safe lint fixes and formatting locally
uv run ruff check --fix .
uv run ruff format .

# Verify quality without modifying files
uv run ruff check .
uv run ruff format --check .

# Run unit tests
APP_ENV=test uv run pytest tests/unittests/ -v

# Run the application
uv run streamlit run main.py

# Run the application in test mode
APP_ENV=test uv run streamlit run main.py
```

Run E2E tests with the test-mode application running in another terminal:

```bash
APP_ENV=test uv run pytest tests/e2e/ -v -m e2e
```

Do not add npm, Poe, Make, just, or pre-commit solely to wrap these commands. Reassess only when the workflow develops a concrete need for task orchestration or Git hooks.

## Testing

- Set `APP_ENV=test` for automated tests so they use the fake repository and do not require production services.
- Add or update unit tests for business-logic changes.
- Run E2E tests whenever a Streamlit page is added or changed; unit tests do not catch UI-level regressions.
- Use synthetic data in tests and documentation.
- Never commit real bank files, personal financial information, production credentials, or secrets.
- Keep test changes focused on the behavior being delivered; do not require unrelated coverage or tooling expansion.

## Continuous integration

- Install from the committed lockfile with `uv sync --locked`.
- Run Ruff lint and Ruff format verification as separate, non-mutating quality steps.
- Run unit tests before E2E tests.
- Keep quality checks in the existing CI workflow unless separate jobs provide a demonstrated benefit.
- A change is complete only when relevant quality checks, tests, documentation, and deployment verification have been addressed.

## Documentation and AI-assisted development

- Treat `docs/STANDARDS.md` as the source for engineering conventions.
- Treat `docs/SPEC.md` as the source for current product behavior once it is created.
- Store accepted change-specific requirements and plans under `docs/changes/<change-name>/`.
- Use the ignored root `plans/` directory only for temporary, non-authoritative drafts.
- Update living documentation in the same PR as relevant behavior, tooling, or workflow changes.
- Mark plans as `Planned`, `In progress`, or `Implemented`, and treat implemented plans as historical records rather than current specifications.
- Keep documentation concise and free of stale code snippets, line-number references, real financial data, and secrets.
