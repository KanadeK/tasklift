# TaskLift examples

- `portable/notepad.xml`: valid relative command with a `TL301` review warning;
  audit and plan both exit `0`.
- `mapped/backup.xml`: old profile paths and account; audit exits `1`, while
  the mappings shown in the main README compile a plan with one `TL302` warning.
- `blocked/legacy.xml`: adds a COM action and security descriptor; it remains
  blocked even after path/account mappings.
- `invalid/malformed.xml`: intentionally malformed XML; audit exits `2`.

All identities and paths are synthetic.
