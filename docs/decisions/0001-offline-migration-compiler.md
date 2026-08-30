# ADR-0001: Compile offline XML copies with explicit mappings

## Status

Accepted

## Date

2026-08-30

## Context

Task Scheduler Studio and Windows APIs can edit live scheduled tasks, but the
target failure occurs before import: exported definitions still contain paths,
accounts, and machine-specific actions from the old machine. A live editor
would broaden permissions and make it harder to review exactly what changed.

Task Scheduler XML gives `Command`, `Arguments`, and `WorkingDirectory`
separate fields. Only the first and third have reliable path semantics.

## Decision

TaskLift parses exported XML with the Python standard library, analyzes every
task offline, and writes a new directory only when explicit mappings resolve
all blockers. It rewrites structured path and Task Scheduler identity fields
only. Arguments stay byte-for-text identical and receive a warning when they
look path-bound.

The source tree is immutable, output is nonexistent-before-run, and a blocked
plan leaves no output. The tool never registers tasks.

## Alternatives considered

### Call the live Task Scheduler API

Rejected. It requires Windows permissions, changes real state, and duplicates
existing managers without solving reviewable migration planning.

### Search-and-replace every XML text node

Rejected. Arguments, event queries, descriptions, and arbitrary Data fields
have different grammars. Global replacement can silently corrupt behavior.

### Parse Windows command-line arguments

Rejected for v0.1. Executable-specific argument grammars, nested PowerShell,
and quoting rules make a generic rewrite unsafe. TaskLift reports the exact
field for review instead.

### Add an XML/XSD dependency

Rejected. The Microsoft schema boundary needed by v0.1 can be checked directly,
while a runtime dependency would add installation and supply-chain cost. The
tool does not claim full XSD validation.

## Consequences

- The same audit runs on Windows, Linux, and macOS CI using Windows path rules.
- Migration copies are inspectable and registration remains a deliberate human
  step.
- Arguments containing old paths can remain unresolved warnings and must be
  reviewed manually.
- Unsupported actions block compilation rather than receiving speculative
  compatibility behavior.
