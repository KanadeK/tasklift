from __future__ import annotations

import copy
import ntpath
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from tasklift.model import Finding, MigrationResult, Rewrite, TaskDocument
from tasklift.xmlio import NS, TASK_NAMESPACE

WINDOWS_PATH_IN_ARGUMENTS = re.compile(r"(?i)(?:[a-z]:[\\/]|\\\\[^\\\s]+[\\/])")


class MappingError(ValueError):
    """A user-supplied migration mapping is ambiguous or invalid."""


@dataclass(frozen=True, slots=True)
class PathMapping:
    source: str
    target: str


@dataclass(frozen=True, slots=True)
class PathMappings:
    items: tuple[PathMapping, ...]

    def rewrite(self, value: str) -> str | None:
        candidate = ntpath.normpath(value.strip())
        folded_candidate = ntpath.normcase(candidate)
        for mapping in self.items:
            folded_source = ntpath.normcase(mapping.source)
            if folded_candidate == folded_source:
                return mapping.target
            source_boundary = (
                folded_source if folded_source.endswith("\\") else folded_source + "\\"
            )
            if folded_candidate.startswith(source_boundary):
                return ntpath.normpath(mapping.target + candidate[len(mapping.source) :])
        return None


@dataclass(frozen=True, slots=True)
class UserMappings:
    items: tuple[tuple[str, str], ...]

    def rewrite(self, value: str) -> str | None:
        folded = value.strip().casefold()
        for source, target in self.items:
            if folded == source.casefold():
                return target
        return None


def parse_path_mappings(raw_mappings: Iterable[str]) -> PathMappings:
    mappings: list[PathMapping] = []
    sources: set[str] = set()
    for raw in raw_mappings:
        source, target = _split_mapping(raw, "path")
        if not ntpath.isabs(source) or not ntpath.isabs(target):
            raise MappingError(f"path mapping must use absolute Windows paths: {raw!r}")
        mapping = PathMapping(ntpath.normpath(source), ntpath.normpath(target))
        folded = ntpath.normcase(mapping.source)
        if folded in sources:
            raise MappingError(f"duplicate path mapping source: {source!r}")
        sources.add(folded)
        mappings.append(mapping)
    mappings.sort(
        key=lambda item: (-len(ntpath.normcase(item.source)), ntpath.normcase(item.source))
    )
    return PathMappings(tuple(mappings))


def parse_user_mappings(raw_mappings: Iterable[str]) -> UserMappings:
    mappings: list[tuple[str, str]] = []
    sources: set[str] = set()
    for raw in raw_mappings:
        source, target = _split_mapping(raw, "user")
        folded = source.casefold()
        if folded in sources:
            raise MappingError(f"duplicate user mapping source: {source!r}")
        sources.add(folded)
        mappings.append((source, target))
    mappings.sort(key=lambda item: item[0].casefold())
    return UserMappings(tuple(mappings))


def compile_task(
    document: TaskDocument,
    *,
    path_mappings: PathMappings | tuple[()],
    user_mappings: UserMappings | tuple[()],
) -> MigrationResult:
    """Analyze one task and apply explicit mappings to an in-memory copy."""

    paths = path_mappings if isinstance(path_mappings, PathMappings) else PathMappings(())
    users = user_mappings if isinstance(user_mappings, UserMappings) else UserMappings(())
    root = copy.deepcopy(document.root)
    findings: list[Finding] = []
    rewrites: list[Rewrite] = []
    argument_fields: list[str] = []

    actions = root.find("task:Actions", NS)
    assert actions is not None
    exec_index = 0
    unsupported_index = 0
    for action in actions:
        if not isinstance(action.tag, str):
            continue
        if action.tag == _tag("Exec"):
            exec_index += 1
            base = f"Actions/Exec[{exec_index}]"
            command = action.find("task:Command", NS)
            assert command is not None and command.text is not None
            _rewrite_path(
                document,
                command,
                f"{base}/Command",
                "TL201",
                paths,
                findings,
                rewrites,
                warn_relative=True,
            )
            working_directory = action.find("task:WorkingDirectory", NS)
            if working_directory is not None and (working_directory.text or "").strip():
                _rewrite_path(
                    document,
                    working_directory,
                    f"{base}/WorkingDirectory",
                    "TL202",
                    paths,
                    findings,
                    rewrites,
                    warn_relative=False,
                )
            arguments = action.find("task:Arguments", NS)
            if arguments is not None and WINDOWS_PATH_IN_ARGUMENTS.search(arguments.text or ""):
                argument_fields.append(f"{base}/Arguments")
        else:
            unsupported_index += 1
            action_name = action.tag.rsplit("}", 1)[-1]
            findings.append(
                _finding(
                    document,
                    "TL204",
                    "error",
                    f"Actions/{action_name}[{unsupported_index}]",
                    f"{action_name} action requires target-machine prerequisites",
                    "Replace it with a reviewed Exec action or recreate it manually on the target.",
                )
            )

    _rewrite_users(document, root, users, findings, rewrites)

    security_descriptor = root.find("task:RegistrationInfo/task:SecurityDescriptor", NS)
    if security_descriptor is not None and (security_descriptor.text or "").strip():
        findings.append(
            _finding(
                document,
                "TL205",
                "error",
                "RegistrationInfo/SecurityDescriptor",
                "security descriptor can bind the task to source-machine identities",
                "Review target ACL requirements and remove or recreate the descriptor explicitly.",
            )
        )

    for field in argument_fields:
        findings.append(
            _finding(
                document,
                "TL302",
                "warning",
                field,
                "arguments contain a path-like token and were not rewritten",
                "Review the executable-specific argument grammar and edit the copied XML "
                "if needed.",
            )
        )

    if root.findall(".//task:EventTrigger/task:Subscription", NS) or root.findall(
        ".//task:NetworkProfileName", NS
    ):
        findings.append(
            _finding(
                document,
                "TL303",
                "warning",
                "Task",
                "event subscription or network profile may be machine-sensitive",
                "Confirm the referenced event channel and network profile on the target machine.",
            )
        )

    return MigrationResult(root=root, findings=tuple(findings), rewrites=tuple(rewrites))


def _rewrite_path(
    document: TaskDocument,
    element: ET.Element[str],
    field: str,
    error_code: str,
    mappings: PathMappings,
    findings: list[Finding],
    rewrites: list[Rewrite],
    *,
    warn_relative: bool,
) -> None:
    value = (element.text or "").strip()
    if not ntpath.isabs(value):
        if warn_relative:
            findings.append(
                _finding(
                    document,
                    "TL301",
                    "warning",
                    field,
                    "relative command depends on the target machine's PATH",
                    "Confirm the executable resolves on the target or use an explicit mapped path.",
                )
            )
        return
    replacement = mappings.rewrite(value)
    if replacement is None:
        subject = "command" if error_code == "TL201" else "working directory"
        findings.append(
            _finding(
                document,
                error_code,
                "error",
                field,
                f"absolute {subject} has no path mapping",
                "Add an explicit --path-map whose source is this path or an ancestor.",
            )
        )
        return
    element.text = replacement
    rewrites.append(Rewrite(str(document.source), field, value, replacement))


def _rewrite_users(
    document: TaskDocument,
    root: ET.Element[str],
    mappings: UserMappings,
    findings: list[Finding],
    rewrites: list[Rewrite],
) -> None:
    fields: list[tuple[str, ET.Element[str]]] = []
    for index, principal in enumerate(root.findall("task:Principals/task:Principal", NS), start=1):
        for identity_name in ("UserId", "GroupId"):
            identity = principal.find(f"task:{identity_name}", NS)
            if identity is not None and (identity.text or "").strip():
                fields.append((f"Principals/Principal[{index}]/{identity_name}", identity))
    for trigger_name in ("LogonTrigger", "SessionStateChangeTrigger"):
        for index, trigger in enumerate(
            root.findall(f"task:Triggers/task:{trigger_name}", NS), start=1
        ):
            user = trigger.find("task:UserId", NS)
            if user is not None and (user.text or "").strip():
                fields.append((f"Triggers/{trigger_name}[{index}]/UserId", user))

    for field, element in fields:
        value = (element.text or "").strip()
        if _is_builtin_identity(value):
            continue
        replacement = mappings.rewrite(value)
        if replacement is None:
            findings.append(
                _finding(
                    document,
                    "TL203",
                    "error",
                    field,
                    "account-bound identity has no explicit user mapping",
                    "Add an exact --user-map for this identity.",
                )
            )
            continue
        element.text = replacement
        rewrites.append(Rewrite(str(document.source), field, value, replacement))


def _is_builtin_identity(value: str) -> bool:
    folded = value.strip().casefold()
    names = {
        "system",
        "local system",
        "local service",
        "network service",
        r"nt authority\system",
        r"nt authority\local service",
        r"nt authority\network service",
    }
    return (
        folded in names
        or folded in {"s-1-5-18", "s-1-5-19", "s-1-5-20"}
        or folded.startswith("s-1-5-32-")
    )


def _finding(
    document: TaskDocument,
    code: str,
    severity: Literal["error", "warning"],
    field: str,
    message: str,
    repair: str,
) -> Finding:
    return Finding(code, severity, str(document.source), field, message, repair)


def _split_mapping(raw: str, kind: str) -> tuple[str, str]:
    if "=" not in raw:
        raise MappingError(f"{kind} mapping must use SOURCE=TARGET: {raw!r}")
    source, target = (part.strip() for part in raw.split("=", 1))
    if not source or not target:
        raise MappingError(f"{kind} mapping source and target must be non-empty: {raw!r}")
    return source, target


def _tag(local_name: str) -> str:
    return f"{{{TASK_NAMESPACE}}}{local_name}"
