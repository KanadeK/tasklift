from __future__ import annotations

import json
from pathlib import Path

import pytest

from tasklift.migration import parse_path_mappings, parse_user_mappings
from tasklift.plan import PlanOutputError, audit_target, plan_target
from tasklift.xmlio import NS, load_task

TASK_NS = "http://schemas.microsoft.com/windows/2004/02/mit/task"


def mapped_task_xml() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Task version="1.4" xmlns="{TASK_NS}">
  <!-- keep this review note -->
  <RegistrationInfo><URI>\\Backups\\Nightly</URI></RegistrationInfo>
  <Triggers><LogonTrigger><UserId>OLDPC\\Alice</UserId></LogonTrigger></Triggers>
  <Principals><Principal id="Author"><UserId>OLDPC\\Alice</UserId></Principal></Principals>
  <Settings><Enabled>true</Enabled></Settings>
  <Actions Context="Author">
    <Exec>
      <Command>C:\\Users\\Alice\\Scripts\\backup.cmd</Command>
      <WorkingDirectory>C:\\Users\\Alice\\Scripts</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def test_audit_aggregates_tasks_without_writing(tmp_path: Path) -> None:
    source = tmp_path / "exports"
    source.mkdir()
    (source / "one.xml").write_text(mapped_task_xml(), encoding="utf-8")
    (source / "two.xml").write_text(
        mapped_task_xml().replace("OLDPC\\Alice", "SYSTEM"), encoding="utf-8"
    )

    report = audit_target(source)

    assert report.mode == "audit"
    assert report.files == ("one.xml", "two.xml")
    assert report.error_count == 6
    assert report.warning_count == 0
    assert list(tmp_path.rglob("manifest.json")) == []


def test_plan_writes_rewritten_xml_manifest_and_review_report_atomically(tmp_path: Path) -> None:
    source = tmp_path / "exports"
    nested = source / "Backups"
    nested.mkdir(parents=True)
    task = nested / "nightly.xml"
    task.write_text(mapped_task_xml(), encoding="utf-8")
    source_bytes = task.read_bytes()
    output = tmp_path / "migration"

    report = plan_target(
        source,
        output,
        path_mappings=parse_path_mappings([r"C:\Users\Alice=D:\Profiles\Alice"]),
        user_mappings=parse_user_mappings([r"OLDPC\Alice=NEWPC\Alice"]),
    )

    assert not report.has_errors
    assert report.output == str(output)
    assert {
        path.relative_to(output).as_posix() for path in output.rglob("*") if path.is_file()
    } == {
        "manifest.json",
        "report.md",
        "tasks/Backups/nightly.xml",
    }
    copied = load_task(output / "tasks" / "Backups" / "nightly.xml")
    command = copied.root.find("task:Actions/task:Exec/task:Command", NS)
    user = copied.root.find("task:Principals/task:Principal/task:UserId", NS)
    assert command is not None and command.text == r"D:\Profiles\Alice\Scripts\backup.cmd"
    assert user is not None and user.text == r"NEWPC\Alice"
    assert "keep this review note" in (output / "tasks" / "Backups" / "nightly.xml").read_text(
        encoding="utf-8"
    )
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == 1
    assert manifest["summary"] == {"errors": 0, "rewrites": 4, "tasks": 1, "warnings": 0}
    assert [item["field"] for item in manifest["rewrites"]] == [
        "Actions/Exec[1]/Command",
        "Actions/Exec[1]/WorkingDirectory",
        "Principals/Principal[1]/UserId",
        "Triggers/LogonTrigger[1]/UserId",
    ]
    assert task.read_bytes() == source_bytes


def test_blocked_plan_writes_no_output(tmp_path: Path) -> None:
    source = tmp_path / "blocked.xml"
    source.write_text(mapped_task_xml(), encoding="utf-8")
    output = tmp_path / "migration"

    report = plan_target(source, output)

    assert report.has_errors
    assert report.output is None
    assert not output.exists()


def test_plan_rejects_existing_or_nested_output_before_writing(tmp_path: Path) -> None:
    source = tmp_path / "exports"
    source.mkdir()
    (source / "task.xml").write_text(mapped_task_xml(), encoding="utf-8")
    existing = tmp_path / "existing"
    existing.mkdir()

    for output in (existing, source / "generated"):
        with pytest.raises(PlanOutputError):
            plan_target(source, output)


def test_manifest_and_markdown_are_deterministic_for_same_inputs(tmp_path: Path) -> None:
    source = tmp_path / "task.xml"
    source.write_text(
        mapped_task_xml()
        .replace("OLDPC\\Alice", "SYSTEM")
        .replace(r"C:\Users\Alice\Scripts\backup.cmd", "notepad.exe")
        .replace(r"C:\Users\Alice\Scripts", "%USERPROFILE%"),
        encoding="utf-8",
    )

    first = tmp_path / "first"
    second = tmp_path / "second"
    plan_target(source, first)
    plan_target(source, second)

    assert (first / "manifest.json").read_bytes() == (second / "manifest.json").read_bytes()
    assert (first / "report.md").read_bytes() == (second / "report.md").read_bytes()
