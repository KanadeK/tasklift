# Contributing

TaskLift welcomes narrow, evidence-backed improvements to exported Task
Scheduler XML migration.

## Setup

```powershell
git clone https://github.com/KanadeK/tasklift.git
cd tasklift
uv sync --locked
uv run --locked python scripts/check.py
```

## Change rules

- Start behavioral changes with a failing test.
- Keep source XML immutable and never access the live scheduler in tests or
  product code.
- Add or change a stable rule only with a fixture, expected exit code, repair
  text, and documentation update.
- Do not rewrite `Arguments` without a new accepted design decision covering
  executable-specific grammar and quoting.
- Do not add runtime dependencies unless the standard library is proven
  insufficient and the supply-chain cost is reviewed.

The full contributor context is in [AGENTS.md](AGENTS.md). Pull requests should
state the tested command and show the input-to-finding or input-to-output
behavior they change.
