# Implementation plan: TaskLift v0.1.0

## Architecture

One boundary module parses and validates XML into task documents. Pure policy
functions emit findings. A rewrite pass consumes explicit mappings and records
receipts. The CLI orchestrates audit or an atomic output directory; reporting
never owns policy.

## Phase 1: contract and parser

- [ ] Task 1: initialize package and prove the XML boundary with failing tests.
- [ ] Task 2: implement deterministic task discovery and schema subset checks.

### Checkpoint

- [ ] Valid Task Scheduler XML loads; malformed/root/action failures are
  distinct operational errors.

## Phase 2: migration policy

- [ ] Task 3: add failing tests for absolute paths, users, unsupported actions,
  arguments, and machine-sensitive fields.
- [ ] Task 4: implement analysis and explicit longest-prefix mappings.
- [ ] Task 5: implement copied XML rewriting and atomic plan output.

### Checkpoint

- [ ] Clean audit exits 0, blocked audit exits 1, mapped plan exits 0, and a
  blocked plan writes nothing.

## Phase 3: product surface

- [ ] Task 6: add deterministic text/JSON/Markdown reports and examples.
- [ ] Task 7: add README, repair guide, contribution/security docs, packaging,
  one release gate, and CI/Release workflows.

### Checkpoint

- [ ] Full local release gate passes with at least 90% branch coverage and a
  clean installed wheel exercising both success and failure.

## Phase 4: release

- [ ] Task 8: run five-axis independent review and address every blocking
  finding.
- [ ] Task 9: commit final state, create annotated `v0.1.0`, publish the public
  GitHub repository and Release, then verify CI/assets/fresh install.
- [ ] Task 10: verify contributor hygiene and send Gmail completion notice.

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| XML rewrite drops unknown content | Preserve the parsed tree, register the default namespace, and test unrelated elements/comments |
| Prefix replacement changes a sibling path | Require a Windows component boundary and choose the longest matching source root |
| Arguments are corrupted | Never rewrite arguments; emit `TL302` |
| A partial plan looks complete | Build in a temporary sibling and rename only after every artifact succeeds |
| Cross-platform CI disagrees on paths | Use `ntpath` for all policy and test on Ubuntu plus Windows |
| Remote auth is stale | Complete local gate first, then restore only through official GitHub CLI auth and verify before writes |
