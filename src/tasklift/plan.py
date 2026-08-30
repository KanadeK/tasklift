from __future__ import annotations

import os
import shutil
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from tasklift.migration import PathMappings, UserMappings, compile_task
from tasklift.model import MigrationResult, RunReport
from tasklift.report import render_json, render_markdown
from tasklift.xmlio import TASK_NAMESPACE, discover_task_files, load_task


class PlanOutputError(RuntimeError):
    """A migration output cannot be created without violating the contract."""


@dataclass(frozen=True, slots=True)
class _CompiledTask:
    relative_path: str
    result: MigrationResult


def audit_target(
    target: Path,
    *,
    path_mappings: PathMappings | None = None,
    user_mappings: UserMappings | None = None,
) -> RunReport:
    compiled = _compile_target(
        target,
        path_mappings=path_mappings or PathMappings(()),
        user_mappings=user_mappings or UserMappings(()),
    )
    return _report("audit", target, compiled)


def plan_target(
    target: Path,
    output: Path,
    *,
    path_mappings: PathMappings | None = None,
    user_mappings: UserMappings | None = None,
) -> RunReport:
    _validate_output_boundary(target, output)
    compiled = _compile_target(
        target,
        path_mappings=path_mappings or PathMappings(()),
        user_mappings=user_mappings or UserMappings(()),
    )
    pending = _report("plan", target, compiled)
    if pending.has_errors:
        return pending

    completed = RunReport(
        mode="plan",
        source=pending.source,
        files=pending.files,
        findings=pending.findings,
        rewrites=pending.rewrites,
        output=str(output),
    )
    _write_plan(output, compiled, completed)
    return completed


def _compile_target(
    target: Path,
    *,
    path_mappings: PathMappings,
    user_mappings: UserMappings,
) -> tuple[_CompiledTask, ...]:
    files = discover_task_files(target)
    base = target if target.is_dir() else target.parent
    compiled: list[_CompiledTask] = []
    for source in files:
        relative_path = source.relative_to(base).as_posix()
        result = compile_task(
            load_task(source), path_mappings=path_mappings, user_mappings=user_mappings
        )
        compiled.append(_CompiledTask(relative_path, result))
    return tuple(compiled)


def _report(
    mode: Literal["audit", "plan"], target: Path, compiled: tuple[_CompiledTask, ...]
) -> RunReport:
    findings = tuple(finding for task in compiled for finding in task.result.findings)
    rewrites = tuple(rewrite for task in compiled for rewrite in task.result.rewrites)
    return RunReport(
        mode=mode,
        source=str(target),
        files=tuple(task.relative_path for task in compiled),
        findings=findings,
        rewrites=rewrites,
    )


def _validate_output_boundary(target: Path, output: Path) -> None:
    if output.exists():
        raise PlanOutputError(f"TL110 {output}: output already exists; choose a new directory")
    if target.is_dir() and output.resolve().is_relative_to(target.resolve()):
        raise PlanOutputError(f"TL110 {output}: output cannot be inside the input directory")


def _write_plan(output: Path, compiled: tuple[_CompiledTask, ...], report: RunReport) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        staging = Path(tempfile.mkdtemp(prefix=f".{output.name}-", dir=output.parent))
    except OSError as error:
        raise PlanOutputError(
            f"TL110 {output}: cannot create staging directory: {error}"
        ) from error

    try:
        task_root = staging / "tasks"
        ET.register_namespace("", TASK_NAMESPACE)
        for task in compiled:
            destination = task_root / Path(task.relative_path)
            destination.parent.mkdir(parents=True, exist_ok=True)
            ET.ElementTree(task.result.root).write(
                destination, encoding="utf-8", xml_declaration=True, short_empty_elements=True
            )
        (staging / "manifest.json").write_text(render_json(report), encoding="utf-8", newline="\n")
        (staging / "report.md").write_text(render_markdown(report), encoding="utf-8", newline="\n")
        os.replace(staging, output)
    except OSError as error:
        shutil.rmtree(staging)
        raise PlanOutputError(f"TL110 {output}: cannot write migration plan: {error}") from error
