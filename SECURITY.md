# Security policy

## Supported version

Security fixes are applied to the latest released version.

## Reporting

Please use GitHub's private vulnerability reporting for
`https://github.com/KanadeK/tasklift`. Do not include credentials, real task
arguments, or private machine paths in a public issue.

## Threat model

TaskLift treats exported XML and mapping arguments as untrusted input.

Enforced boundaries:

- no XML content is executed or sent to a shell;
- input symlinks are rejected;
- at most 1,000 XML files and 5 MiB per file are accepted;
- DTD and entity declarations are rejected before XML parsing;
- only the documented Task Scheduler namespace and required action structure
  are accepted;
- source files are never modified;
- a blocked plan creates no output directory;
- an existing or input-nested output directory is rejected;
- only structured path and identity fields are rewritten;
- reports escape Markdown table control characters;
- runtime dependencies remain empty.

TaskLift is not a malware scanner, Windows authorization checker, XML/XSD
validator, command-line parser, or sandbox. A task that passes can still run a
dangerous executable, use dangerous arguments, or depend on target state that
the XML does not describe. Review every copy before registration and test it
with the intended Windows identity.
