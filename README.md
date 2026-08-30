# TaskLift

Move exported Windows scheduled tasks without carrying the old machine's paths
and accounts into the new one.

TaskLift is an offline, read-only-source migration compiler for Task Scheduler
2.0 XML. It audits exported definitions, applies only explicit path and account
mappings to copied XML, and produces a field-level receipt before you import
anything. It never connects to or changes the live Task Scheduler.

> Status: v0.1.0 implementation in progress. The acceptance commands and
> release evidence will replace this notice before publication.

The complete product contract is in [docs/SPEC.md](docs/SPEC.md), and the
competitor boundary is in [docs/RESEARCH.md](docs/RESEARCH.md).
