# Spec: TaskLift v0.1.0

## Objective

TaskLift is an offline migration compiler for exported Windows Task Scheduler
2.0 XML. It helps a Windows administrator move a reviewed set of tasks to a
different machine or user account without editing the live scheduler.

The input is one XML file or a directory of XML files plus explicit Windows
path and user mappings. The output is a new directory containing rewritten XML
copies, a deterministic JSON manifest, and a Markdown review report. Source
files are never modified.

## Assumptions

1. The first release targets Task Scheduler 2.0 XML in Microsoft's documented
   namespace, not legacy `.job` files.
2. TaskLift rewrites only structured `Exec/Command`,
   `Exec/WorkingDirectory`, `UserId`, and principal `GroupId` elements. It does
   not guess at the quoting or grammar of `Arguments`.
3. `Exec` actions are portable candidates. COM, email, and message actions are
   blockers because a copied definition alone cannot establish their target
   machine prerequisites.
4. A migration plan must be reviewable before registration; TaskLift does not
   call `schtasks`, PowerShell registration commands, COM APIs, or the live
   Task Scheduler service.

## Tech stack

- Python 3.11 through 3.14.
- Standard library at runtime: `argparse`, `dataclasses`, `json`, `ntpath`,
  `pathlib`, `tempfile`, and `xml.etree.ElementTree`.
- `pytest`, branch coverage, Ruff, and strict mypy for development.
- `uv` for locking, Python acquisition, build, and isolated verification.

## Commands and exit codes

```powershell
# Development gate
uv run --locked python scripts/check.py

# Audit without writing
uv run --locked tasklift audit examples/broken --format text

# Compile migration copies
uv run --locked tasklift plan examples/broken `
  --path-map 'C:\Users\Alice=D:\Users\Alice' `
  --user-map 'OLDPC\Alice=NEWPC\Alice' `
  --out build/migration

# Build packages
uv build
```

- `0`: valid input and no blocking findings; plan was written when requested.
- `1`: valid task XML has unresolved migration blockers; plan writes nothing.
- `2`: usage, malformed/unsupported XML, input I/O, mapping, or output I/O
  failure.

## Public contract

### Inputs

- A `.xml` file or a directory recursively containing `.xml` files.
- Repeated `--path-map OLD=NEW` values. Matching uses case-insensitive Windows
  component boundaries and the longest source prefix.
- Repeated `--user-map OLD=NEW` values. Matching is exact and
  case-insensitive.
- An output directory that must not already exist and must not be within the
  input tree.

### Outputs

```text
OUT/
  tasks/              rewritten XML copies in stable relative paths
  manifest.json       schema version, findings, and rewrite receipts
  report.md           human review and registration checklist
```

XML copies retain the documented Task Scheduler namespace and all unmodified
elements. Every rewrite receipt records the file, XML field, source value, and
replacement value.

### Stable findings

- `TL101`: unsupported root or namespace (operational error, exit 2).
- `TL102`: missing required `Actions` or `Exec/Command` (operational error,
  exit 2).
- `TL201`: absolute command has no explicit path mapping (blocker).
- `TL202`: absolute working directory has no explicit path mapping (blocker).
- `TL203`: account-bound `UserId` or `GroupId` has no explicit user mapping
  (blocker).
- `TL204`: unsupported action requires target-machine review (blocker).
- `TL205`: security descriptor requires target-machine review (blocker).
- `TL301`: relative command depends on target PATH (warning).
- `TL302`: arguments contain a path-like token and were not rewritten
  (warning).
- `TL303`: event subscription or network profile is machine-sensitive
  (warning).

## Project structure

```text
src/tasklift/          models, XML boundary, analysis, rewriting, reports, CLI
tests/                 unit, integration, CLI, and installed-behavior tests
examples/              clean and blocked exported task fixtures
docs/                  research, repair guide, and architecture decision
tasks/                 implementation plan and completion checklist
scripts/check.py       one local/CI/release acceptance gate
.github/workflows/     CI and tagged Release automation
```

## Code style

Use immutable dataclasses for evidence and small pure functions for policy.

```python
@dataclass(frozen=True, slots=True)
class Finding:
    code: str
    severity: Literal["error", "warning"]
    file: str
    field: str
    message: str
    repair: str
```

## Testing strategy

- Unit tests: Windows prefix matching, user mapping, finding policy, ordering.
- Integration tests: parse real-shaped XML, preserve unrelated elements, and
  rewrite every supported field.
- CLI tests: exit `0/1/2`, JSON output, nonexistent output on a blocked plan,
  and refusal to overwrite.
- Release gate: format, lint, strict types, at least 90% branch coverage,
  deterministic examples, wheel/sdist inspection, clean wheel install, and
  installed success/failure commands.

## Boundaries

- Always: preserve originals, fail closed on malformed input, emit actionable
  repair text, and use deterministic ordering.
- Ask first in later work: live scheduler access, auto-registration, argument
  rewriting, or support for another scheduler format.
- Never: call a shell from untrusted XML, register a task, overwrite input or
  output, hide an unsupported action, or claim this is a security sandbox.

## Success criteria

1. The clean example audits with exit `0`.
2. The blocked example audits with exit `1` and stable `TL20x` findings.
3. Explicit mappings compile importable XML copies and receipts with exit `0`.
4. A missing mapping or malformed XML writes no plan.
5. The local gate, Linux CI, Windows CI, tagged Release workflow, public asset
   download, fresh installed command, and contributor check all pass.
6. The public repository and release are accessible without authentication,
   then a Gmail completion notice is sent to the owner.

## Open questions

None block v0.1.0. Live registration and argument rewriting are explicit
non-goals rather than deferred hidden requirements.
