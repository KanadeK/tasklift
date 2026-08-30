from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass(slots=True)
class TaskDocument:
    """A validated Task Scheduler XML document and its source evidence."""

    source: Path
    tree: ET.ElementTree[ET.Element[str]]
    root: ET.Element[str]
    uri: str | None


@dataclass(frozen=True, slots=True)
class Finding:
    code: str
    severity: Literal["error", "warning"]
    file: str
    field: str
    message: str
    repair: str


@dataclass(frozen=True, slots=True)
class Rewrite:
    file: str
    field: str
    before: str
    after: str


@dataclass(frozen=True, slots=True)
class MigrationResult:
    root: ET.Element[str]
    findings: tuple[Finding, ...]
    rewrites: tuple[Rewrite, ...]

    @property
    def has_errors(self) -> bool:
        return any(finding.severity == "error" for finding in self.findings)


@dataclass(frozen=True, slots=True)
class RunReport:
    mode: Literal["audit", "plan"]
    source: str
    files: tuple[str, ...]
    findings: tuple[Finding, ...]
    rewrites: tuple[Rewrite, ...]
    output: str | None = None

    @property
    def error_count(self) -> int:
        return sum(finding.severity == "error" for finding in self.findings)

    @property
    def warning_count(self) -> int:
        return sum(finding.severity == "warning" for finding in self.findings)

    @property
    def has_errors(self) -> bool:
        return self.error_count > 0
