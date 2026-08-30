from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class TaskDocument:
    """A validated Task Scheduler XML document and its source evidence."""

    source: Path
    tree: ET.ElementTree[ET.Element[str]]
    root: ET.Element[str]
    uri: str | None
