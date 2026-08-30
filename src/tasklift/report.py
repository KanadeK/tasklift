from __future__ import annotations

import json
from dataclasses import asdict
from html import escape

from tasklift.model import RunReport


def report_dict(report: RunReport) -> dict[str, object]:
    return {
        "schema_version": 1,
        "mode": report.mode,
        "source": report.source,
        "tasks": list(report.files),
        "summary": {
            "errors": report.error_count,
            "rewrites": len(report.rewrites),
            "tasks": len(report.files),
            "warnings": report.warning_count,
        },
        "findings": [asdict(finding) for finding in report.findings],
        "rewrites": [asdict(rewrite) for rewrite in report.rewrites],
    }


def render_json(report: RunReport) -> str:
    return json.dumps(report_dict(report), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def render_text(report: RunReport) -> str:
    lines = [
        f"TaskLift {report.mode}",
        f"source: {report.source}",
        f"tasks: {len(report.files)}",
        f"errors: {report.error_count}",
        f"warnings: {report.warning_count}",
        f"rewrites: {len(report.rewrites)}",
    ]
    for finding in report.findings:
        lines.extend(
            [
                "",
                f"{finding.severity.upper()} {finding.code} {finding.file} {finding.field}",
                f"  {finding.message}",
                f"  Repair: {finding.repair}",
            ]
        )
    return "\n".join(lines) + "\n"


def render_markdown(report: RunReport) -> str:
    lines = [
        f"# TaskLift {report.mode} report",
        "",
        f"- Source: {_cell(report.source)}",
        f"- Tasks: {len(report.files)}",
        f"- Errors: {report.error_count}",
        f"- Warnings: {report.warning_count}",
        f"- Rewrites: {len(report.rewrites)}",
        "",
        "## Findings",
        "",
    ]
    if report.findings:
        for finding in report.findings:
            lines.extend(
                [
                    f"### {finding.severity.upper()} {finding.code}",
                    "",
                    f"- File: {_cell(finding.file)}",
                    f"- Field: {_cell(finding.field)}",
                    f"- Problem: {finding.message}",
                    f"- Repair: {finding.repair}",
                    "",
                ]
            )
    else:
        lines.extend(["No findings.", ""])

    lines.extend(["## Rewrites", ""])
    if report.rewrites:
        lines.extend(["| File | Field | Before | After |", "| --- | --- | --- | --- |"])
        for rewrite in report.rewrites:
            lines.append(
                f"| {_cell(rewrite.file)} | {_cell(rewrite.field)} | "
                f"{_cell(rewrite.before)} | {_cell(rewrite.after)} |"
            )
        lines.append("")
    else:
        lines.extend(["No fields were rewritten.", ""])

    lines.extend(
        [
            "## Registration checkpoint",
            "",
            "Review every copied XML file and finding on the target machine before using "
            "Task Scheduler or `schtasks /create /XML ... /tn ...` to register it.",
            "TaskLift did not access the live scheduler.",
            "",
        ]
    )
    return "\n".join(lines)


def _cell(value: str) -> str:
    return (
        escape(value, quote=False)
        .replace("|", "&#124;")
        .replace("`", "&#96;")
        .replace("\n", "<br>")
    )
