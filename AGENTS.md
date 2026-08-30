# TaskLift contributor rules

## Product boundary

TaskLift reads exported Windows Task Scheduler XML and writes a new migration
directory. It never registers, edits, enables, disables, or deletes a live task.

## Stack and commands

- Python 3.11+ with no runtime dependencies.
- Full gate: `uv run --locked python scripts/check.py`
- Focused tests: `uv run --no-sync pytest tests/test_NAME.py`
- Lint: `uv run --no-sync ruff check .`
- Types: `uv run --no-sync mypy src tests scripts`

## Conventions

- Validate XML and CLI input at the boundary; trust internal dataclasses.
- Preserve source evidence. Rewrites apply only to copied XML.
- Use `ntpath` for Windows path semantics on every host.
- Do not parse or rewrite `<Arguments>` as a command line. Report a review
  finding when it contains a path-like token.
- A blocked plan writes no output directory.
- Do not add a runtime dependency without changing the accepted ADR.

## Git discipline

- Stage exact paths; never use `git add .` or `git add -A`.
- Run the relevant test before each implementation commit and the full gate
  before release.
- Never commit generated `build/`, `dist/`, cache, or environment files.
