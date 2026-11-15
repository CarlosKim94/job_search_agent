# Agent Instructions

## Commands

- `uv sync` — install dependencies
- `uv run pytest` — run the whole test suite
- `uv run pytest tests/test_home.py` — run one test file

## Rules

- `_docs/tasks.md` is the build order and `_docs/architecture.md` is the design. Read the task and the part of the architecture it touches before building it
- Configuration comes from the environment. A new setting means a new env var and a line in `.env.example`, never a hardcoded value or a checked-in secret.
- Tests live in `tests/`, `config/settings_test.py` supplies their environment, so production settings stay strict.
- Add dependencies in `pyproject.toml`. Ask before adding a dependency.
- Commit regularly.
