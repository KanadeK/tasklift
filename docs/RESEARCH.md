# Research and differentiation

Research date: 2026-08-30. This is a bounded public search, not proof that no
private, unindexed, or future implementation exists.

## Portfolio exclusion

The local `D:\我的\GitHub` portfolio and prior project memory were checked
before selection. Existing projects already cover release archives,
cross-platform filenames, environment reduction, PC wiring, Home Assistant,
OBS migration, import diagnostics, and many physical planners. Readable local
READMEs contained no Windows Task Scheduler XML migration compiler.

Four earlier candidates were rejected rather than cosmetically renamed:

1. Python import-side-effect evidence overlapped Facebook Lifeguard and the
   importguard roadmap.
2. Cross-platform filename migration directly duplicated local
   `archive-compat` and several public tools.
3. OBS scene asset migration overlapped OBS Scene Transporter and scene
   management tools.
4. GPIO pin allocation overlapped uPinly's multi-MCU allocation and conflict
   checks.

## Problem and official format evidence

Microsoft documents that Task Scheduler XML is the definition format accepted
for task registration, with a fixed namespace and required `Actions` part:

- <https://learn.microsoft.com/en-us/windows/win32/taskschd/task-scheduler-schema>
- <https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-tsch/0d6383e4-de92-43e7-b0bb-a60cfa36379f>

The documented `Exec` action separates command, arguments, and working
directory, and Microsoft shows XML registration through `schtasks /create
/XML ... /tn ...`:

- <https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-workingdirectory-exectype-element>
- <https://learn.microsoft.com/en-us/windows/win32/taskschd/daily-trigger-example--xml->

That structure supports a conservative migration compiler: rewrite explicit
fields and report ambiguous argument text rather than guessing.

## Representative alternatives

| Project | Existing job | TaskLift boundary |
| --- | --- | --- |
| [Task Scheduler Studio](https://github.com/MarkHopper24/Task-Scheduler-Studio) | Live Windows task management, risk analysis, XML import/export, and folder backup/restore | TaskLift never connects to the live scheduler; it compiles offline copies through explicit path/account mappings and records each rewrite |
| [TaskAudit](https://github.com/scarja268/TaskAudit) | Audits live tasks for failures, missed runs, expired credentials, and definition drift | TaskLift analyzes exported definitions before a machine move; it does not inspect runtime history or health |
| [MigrationMerlin](https://github.com/supermarsx/migration-merlin) | Broad USMT-based Windows profile migration | TaskLift is a scheduler-definition compiler, not a user-state transfer suite |
| [UserFolderMigrator](https://github.com/tariprathamesh55/UserFolderMigrator) | Broad profile/folder migration and scheduled automation | TaskLift's source of truth is exported Task Scheduler XML plus reviewable field-level mappings |
| [TaskScheduler library](https://github.com/dahall/TaskScheduler) | .NET API wrapper with XML import/export examples | TaskLift is an end-user portability policy and deterministic artifact workflow, not an API wrapper |

The closest alternative, Task Scheduler Studio, does overlap on XML backup and
risk analysis. The material gap retained here is the combination of offline
input, explicit longest-prefix path mapping, account mapping across every
documented `UserId` site, fail-closed unsupported-action policy, immutable
source, and a field-level rewrite receipt. If that boundary disappears in a
future competitor release, TaskLift's differentiation must be reassessed.

## Name check

Exact searches for `TaskLift` with Windows Task Scheduler terms and for a
`tasklift` PyPI project returned no indexed project during this pass. Search
availability and package ownership can change; the release workflow verifies
the GitHub name again before creation.

## Attention hypothesis

Stars cannot be guaranteed. TaskLift is designed to earn discovery through a
one-sentence Windows migration problem, a 60-second broken-to-portable demo,
zero runtime dependencies, machine-readable reports, and a contributor-friendly
set of stable rules. It avoids a GUI so the first release's value is the
migration evidence itself.
