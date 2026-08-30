from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from tasklift.model import TaskDocument

TASK_NAMESPACE = "http://schemas.microsoft.com/windows/2004/02/mit/task"
NS = {"task": TASK_NAMESPACE}
MAX_TASK_FILES = 1_000
MAX_TASK_XML_BYTES = 5 * 1024 * 1024


class TaskXmlError(RuntimeError):
    """Input cannot be treated as a supported Task Scheduler XML document."""

    def __init__(self, code: str, source: Path, message: str) -> None:
        super().__init__(f"{code} {source}: {message}")
        self.code = code
        self.source = source


def discover_task_files(target: Path) -> list[Path]:
    """Return a stable list of XML files below one input boundary."""

    if not target.exists():
        raise TaskXmlError("TL100", target, "input does not exist")
    if target.is_symlink():
        raise TaskXmlError("TL100", target, "symbolic-link inputs are not accepted")
    if target.is_file():
        if target.suffix.lower() != ".xml":
            raise TaskXmlError("TL100", target, "input file must have an .xml suffix")
        return [target]
    if not target.is_dir():
        raise TaskXmlError("TL100", target, "input is neither a file nor a directory")

    files: list[Path] = []
    try:
        for path in target.rglob("*"):
            if path.is_file() and path.suffix.lower() == ".xml":
                if path.is_symlink():
                    raise TaskXmlError("TL100", path, "symbolic-link inputs are not accepted")
                files.append(path)
                if len(files) > MAX_TASK_FILES:
                    raise TaskXmlError(
                        "TL100", target, f"directory exceeds the {MAX_TASK_FILES}-file limit"
                    )
    except OSError as error:
        raise TaskXmlError("TL100", target, f"cannot enumerate input directory: {error}") from error
    files.sort(key=lambda path: path.relative_to(target).as_posix().casefold())
    if not files:
        raise TaskXmlError("TL100", target, "directory contains no .xml files")
    return files


def load_task(source: Path) -> TaskDocument:
    """Parse and validate the TaskLift-supported Task Scheduler schema boundary."""

    try:
        size = source.stat().st_size
    except OSError as error:
        raise TaskXmlError("TL100", source, f"cannot inspect input: {error}") from error
    if size > MAX_TASK_XML_BYTES:
        raise TaskXmlError("TL100", source, "task XML exceeds the 5 MiB limit")

    try:
        data = source.read_bytes()
        if _contains_forbidden_declaration(data):
            raise TaskXmlError("TL101", source, "DTD and entity declarations are not accepted")
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
        root = ET.fromstring(data, parser=parser)
    except (ET.ParseError, OSError) as error:
        raise TaskXmlError("TL101", source, f"cannot parse task XML: {error}") from error
    assert root is not None
    if root.tag != _tag("Task"):
        raise TaskXmlError("TL101", source, "root must use the Task Scheduler 2.0 namespace")

    actions = root.find("task:Actions", NS)
    if actions is None:
        raise TaskXmlError("TL102", source, "task must contain Actions")
    for action in actions.findall("task:Exec", NS):
        command = action.find("task:Command", NS)
        if command is None or not (command.text or "").strip():
            raise TaskXmlError("TL102", source, "every Exec action must contain a command")

    uri_element = root.find("task:RegistrationInfo/task:URI", NS)
    uri = (uri_element.text or "").strip() if uri_element is not None else None
    return TaskDocument(source=source, root=root, uri=uri or None)


def _tag(local_name: str) -> str:
    return f"{{{TASK_NAMESPACE}}}{local_name}"


def _contains_forbidden_declaration(data: bytes) -> bool:
    upper = data.upper()
    for token in ("<!DOCTYPE", "<!ENTITY"):
        if any(
            token.encode(encoding).upper() in upper
            for encoding in ("ascii", "utf-16le", "utf-16be")
        ):
            return True
    return False
