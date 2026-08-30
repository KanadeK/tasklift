from __future__ import annotations

import json
from pathlib import Path

import pytest

from tasklift.cli import main

TASK_NS = "http://schemas.microsoft.com/windows/2004/02/mit/task"


def xml(*, command: str, user: str = "SYSTEM") -> str:
    return f"""<Task version="1.4" xmlns="{TASK_NS}">
  <Principals><Principal><UserId>{user}</UserId></Principal></Principals>
  <Actions><Exec><Command>{command}</Command></Exec></Actions>
</Task>
"""


def test_audit_text_and_json_exit_contract(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    portable = tmp_path / "portable.xml"
    portable.write_text(xml(command="notepad.exe"), encoding="utf-8")

    assert main(["audit", str(portable)]) == 0
    captured = capsys.readouterr()
    assert "TaskLift audit" in captured.out
    assert "WARNING TL301" in captured.out

    assert main(["audit", str(portable), "--format", "json"]) == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["summary"] == {"errors": 0, "rewrites": 0, "tasks": 1, "warnings": 1}


def test_blocked_audit_and_plan_exit_one_without_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    blocked = tmp_path / "blocked.xml"
    blocked.write_text(
        xml(command=r"C:\Users\Alice\job.cmd", user=r"OLDPC\Alice"), encoding="utf-8"
    )

    assert main(["audit", str(blocked)]) == 1
    captured = capsys.readouterr()
    assert "ERROR TL201" in captured.out
    assert "ERROR TL203" in captured.out

    output = tmp_path / "output"
    assert main(["plan", str(blocked), "--out", str(output)]) == 1
    capsys.readouterr()
    assert not output.exists()


def test_mapped_plan_and_version_exit_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    blocked = tmp_path / "blocked.xml"
    blocked.write_text(
        xml(command=r"C:\Users\Alice\job.cmd", user=r"OLDPC\Alice"), encoding="utf-8"
    )
    output = tmp_path / "output"

    assert (
        main(
            [
                "plan",
                str(blocked),
                "--path-map",
                r"C:\Users\Alice=D:\Profiles\Alice",
                "--user-map",
                r"OLDPC\Alice=NEWPC\Alice",
                "--out",
                str(output),
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert "written:" in captured.out
    assert main(["--version"]) == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == "tasklift 0.1.0"


def test_operational_failures_exit_two_with_actionable_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    malformed = tmp_path / "malformed.xml"
    malformed.write_text("<Task>", encoding="utf-8")

    assert main(["audit", str(malformed)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "TL101" in captured.err

    valid = tmp_path / "valid.xml"
    valid.write_text(xml(command="notepad.exe"), encoding="utf-8")
    assert main(["plan", str(valid), "--path-map", "invalid", "--out", str(tmp_path / "x")]) == 2
    captured = capsys.readouterr()
    assert "SOURCE=TARGET" in captured.err
