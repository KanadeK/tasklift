# Failure and repair guide

TaskLift returns `1` for valid XML with migration blockers and `2` when it
cannot establish a valid input/output operation. A blocked `plan` leaves no
output directory.

## Operational failures (exit 2)

### TL100 - input boundary

The input is missing, is not XML/a directory, contains no XML, is a symlink,
exceeds 1,000 XML files, cannot be enumerated, or one XML file exceeds 5 MiB.

Repair: export the intended Task Scheduler 2.0 XML to a normal local directory,
remove unrelated files, and retry with that exact file or directory.

### TL101 - XML parse or namespace

The document is malformed or its root does not use
`http://schemas.microsoft.com/windows/2004/02/mit/task`.

Repair: export the task again with Windows Task Scheduler. Do not fix an
unknown format by changing only the namespace string.

### TL102 - required action structure

`Actions` is missing, or an `Exec` action lacks a non-empty `Command`.

Repair: open the original task definition on the source machine, repair its
action, then export it again.

### TL110 - output boundary

The output exists, is inside the input directory, or cannot be created/written.

Repair: choose a new sibling directory on a writable volume. TaskLift never
overwrites an earlier plan; move or review that plan explicitly.

### Mapping syntax

A `--path-map` or `--user-map` is missing `=`, has an empty side, repeats a
source, or a path side is not an absolute Windows path.

Repair: use `SOURCE=TARGET`, quote the full argument in your shell, and repeat
the option for additional mappings.

## Migration blockers (exit 1)

### TL201 - unmapped absolute command

Repair: add a path mapping for the executable or an ancestor directory. Confirm
the executable will actually exist at the mapped target.

### TL202 - unmapped absolute working directory

Repair: add a path mapping for the directory or an ancestor. Confirm the target
directory exists and has the intended permissions.

### TL203 - unmapped task identity

`UserId` or principal `GroupId` is bound to a source identity.

Repair: add an exact user mapping such as
`--user-map 'OLDPC\Alice=NEWPC\Alice'`. Confirm the target account and logon
type before registration.

### TL204 - unsupported action

Repair: install and review the required COM handler on the target, or replace
deprecated email/message actions with a reviewed executable workflow. TaskLift
will not invent a replacement.

### TL205 - security descriptor

Repair: review which target identities should read or modify the task. Remove
or recreate the descriptor deliberately in a reviewed copy; do not transfer an
unknown source ACL blindly.

## Review warnings (exit remains 0 without blockers)

### TL301 - relative command

Confirm the command resolves under the target task identity's `PATH`, or replace
it in the source with an explicit path that can be mapped.

### TL302 - path-like arguments

Read the executable's own argument grammar and update the copied XML manually
if the path moved. TaskLift does not parse nested PowerShell, cmd, or arbitrary
application quoting.

### TL303 - machine-sensitive trigger or network profile

Confirm the event channel/query and named network profile exist on the target.
The XML can be structurally valid while those external names differ.
