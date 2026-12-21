# TaskLift

[![CI](https://github.com/KanadeK/tasklift/actions/workflows/ci.yml/badge.svg)](https://github.com/KanadeK/tasklift/actions/workflows/ci.yml)
[![Python 3.11-3.14](https://img.shields.io/badge/python-3.11--3.14-3776AB)](https://www.python.org/)
[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)

**Move exported Windows scheduled tasks without carrying the old machine's
paths and accounts into the new one.**

TaskLift is an offline migration compiler for Windows Task Scheduler 2.0 XML.
It audits exported definitions, applies only explicit path and account mappings
to copied XML, and produces a field-level receipt before you import anything.
It never connects to or changes the live Task Scheduler.

```console
> tasklift audit examples/mapped
TaskLift audit
source: examples\mapped
tasks: 1
errors: 4
warnings: 1
rewrites: 0

ERROR TL201 ... Actions/Exec[1]/Command
  absolute command has no path mapping
  Repair: Add an explicit --path-map whose source is this path or an ancestor.
```

## Why this exists

Task Scheduler can export and import XML, but a valid export can still point at
the old user's profile, run as an old machine account, or depend on an action
that the new machine cannot reproduce. Blind search-and-replace is worse:
`Arguments`, event queries, descriptions, and application data all have
different grammars.

TaskLift uses the XML structure Microsoft already defines. It rewrites only
`Exec/Command`, `Exec/WorkingDirectory`, and documented `UserId`/principal
`GroupId` fields. A path inside `Arguments` remains untouched and gets a review
warning.

## Install

Requires Python 3.11 or newer. Install the wheel from the GitHub Release:

```powershell
python -m pip install https://github.com/KanadeK/tasklift/releases/download/v0.1.0/tasklift-0.1.0-py3-none-any.whl
```

From a checkout:

```powershell
uv sync --locked
```

## 60-second migration rehearsal

1. Export one or more tasks with Task Scheduler and place their XML files in a
   directory.
2. Audit the export without writing anything:

```powershell
tasklift audit .\exported
```

3. Compile copied XML with mappings you reviewed:

```powershell
tasklift plan .\exported `
  --path-map 'C:\Users\Alice=D:\Profiles\Alice' `
  --user-map 'OLDPC\Alice=NEWPC\Alice' `
  --out .\tasklift-migration
```

The output directory did not exist before the command and contains:

```text
tasklift-migration/
  tasks/              rewritten XML copies, retaining input subdirectories
  manifest.json       deterministic findings and field-level rewrite receipts
  report.md           human review and registration checkpoint
```

Review the copies and warnings on the target machine. TaskLift deliberately
does not register them. When you are ready, Windows supports registration from
XML with a command such as:

```powershell
schtasks /create /XML .\tasklift-migration\tasks\Nightly.xml /tn "\Nightly"
```

The task name is your decision; TaskLift does not infer or execute that command.

## What it catches

| Rule | Level | Meaning |
| --- | --- | --- |
| `TL201` | Error | Absolute command lacks an explicit path mapping |
| `TL202` | Error | Absolute working directory lacks an explicit path mapping |
| `TL203` | Error | Account-bound `UserId` or `GroupId` lacks an exact user mapping |
| `TL204` | Error | COM, email, message, or another non-Exec action needs target-machine work |
| `TL205` | Error | Security descriptor may bind source-machine identities |
| `TL301` | Warning | Relative command depends on the target `PATH` |
| `TL302` | Warning | Arguments contain a path-like token and were not rewritten |
| `TL303` | Warning | Event subscription or network profile may be machine-sensitive |

Malformed XML, unsupported namespaces, missing actions, oversized inputs,
unsafe output paths, and mapping syntax errors are operational failures. See
[the repair guide](docs/REPAIR.md) for every code and next action.

## Exit codes

- `0`: valid tasks and no migration blockers. Warnings can remain.
- `1`: valid task XML has one or more unresolved blockers. `plan` writes no
  output directory.
- `2`: usage, input XML, mapping, or output operation failed.

Text is the default. Audit and plan also support `--format json` for CI:

```powershell
tasklift audit .\exported --format json > tasklift-audit.json
```

## Mapping semantics

- Path matching uses Windows semantics on every host, so Linux CI produces the
  same plan as Windows.
- Matching is case-insensitive, component-bounded, and chooses the longest
  source prefix. Mapping `C:\Users` does not match `C:\UsersOld`.
- User mappings are exact and case-insensitive.
- `SYSTEM`, the standard `NT AUTHORITY` service identities, and their well-known
  SIDs do not need user mappings.
- Source XML is immutable. Existing output is never overwritten.

## Security and limits

Task XML is untrusted input. TaskLift never executes XML content, expands a
task action, or follows input symlinks. It accepts at most 1,000 XML files and
5 MiB per XML document, and rejects DTD/entity declarations before parsing. The
tool is not an OS sandbox and does not prove that a task is safe to run; it
proves only the documented migration checks.

Read [SECURITY.md](SECURITY.md) before using exported tasks from an untrusted
source.

## Development and acceptance

One command runs the same gate used in CI and before release:

```powershell
uv run --locked python scripts/check.py
```

It checks the lock, dependency advisories, formatting, lint, strict typing,
branch coverage, success and failure examples, package contents, release assets,
and a clean installed wheel.

- [Specification](docs/SPEC.md)
- [Research and competitor boundary](docs/RESEARCH.md)
- [Architecture decision](docs/decisions/0001-offline-migration-compiler.md)
- [Contributing](CONTRIBUTING.md)

TaskLift is MIT licensed. Stars are never guaranteed; the repository is built
to earn attention through one clear migration job, a fast demo, and evidence
that can be reviewed before state changes.
