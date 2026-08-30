from __future__ import annotations

from pathlib import Path

import pytest

from tasklift.migration import (
    MappingError,
    compile_task,
    parse_path_mappings,
    parse_user_mappings,
)
from tasklift.model import MigrationResult
from tasklift.xmlio import NS, load_task

TASK_NS = "http://schemas.microsoft.com/windows/2004/02/mit/task"


def bound_task_xml(*, extra_action: str = "", security_descriptor: str = "") -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Task version="1.4" xmlns="{TASK_NS}">
  <RegistrationInfo>
    <URI>\\Backups\\Nightly</URI>
    {security_descriptor}
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger><UserId>OLDPC\\Alice</UserId><Enabled>true</Enabled></LogonTrigger>
    <EventTrigger><Subscription>*[System/EventID=42]</Subscription></EventTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>OLDPC\\Alice</UserId>
      <LogonType>InteractiveToken</LogonType>
    </Principal>
  </Principals>
  <Settings><NetworkProfileName>Old office</NetworkProfileName></Settings>
  <Actions Context="Author">
    <Exec>
      <Command>C:\\Users\\Alice\\Scripts\\backup.ps1</Command>
      <Arguments>-File "C:\\Users\\Alice\\Scripts\\backup.ps1" --quiet</Arguments>
      <WorkingDirectory>C:\\Users\\Alice\\Scripts</WorkingDirectory>
    </Exec>
    {extra_action}
  </Actions>
</Task>
"""


def write_task(tmp_path: Path, xml: str | None = None) -> Path:
    source = tmp_path / "nightly.xml"
    source.write_text(xml or bound_task_xml(), encoding="utf-8")
    return source


def finding_codes(result: MigrationResult) -> list[str]:
    return [finding.code for finding in result.findings]


def test_unmapped_machine_bindings_are_blockers_and_arguments_are_review_only(
    tmp_path: Path,
) -> None:
    document = load_task(write_task(tmp_path))

    result = compile_task(document, path_mappings=(), user_mappings=())

    assert result.has_errors
    assert finding_codes(result) == ["TL201", "TL202", "TL203", "TL203", "TL302", "TL303"]
    assert result.rewrites == ()


def test_explicit_mappings_rewrite_copies_but_not_arguments_or_source(tmp_path: Path) -> None:
    source = write_task(tmp_path)
    source_bytes = source.read_bytes()
    document = load_task(source)
    original_command = document.root.find("task:Actions/task:Exec/task:Command", NS)
    assert original_command is not None

    result = compile_task(
        document,
        path_mappings=parse_path_mappings([r"C:\Users\Alice=D:\Profiles\Alice"]),
        user_mappings=parse_user_mappings([r"OLDPC\Alice=NEWPC\Alice"]),
    )

    assert not result.has_errors
    assert finding_codes(result) == ["TL302", "TL303"]
    assert [rewrite.field for rewrite in result.rewrites] == [
        "Actions/Exec[1]/Command",
        "Actions/Exec[1]/WorkingDirectory",
        "Principals/Principal[1]/UserId",
        "Triggers/LogonTrigger[1]/UserId",
    ]
    assert [rewrite.after for rewrite in result.rewrites] == [
        r"D:\Profiles\Alice\Scripts\backup.ps1",
        r"D:\Profiles\Alice\Scripts",
        r"NEWPC\Alice",
        r"NEWPC\Alice",
    ]

    copied_command = result.root.find("task:Actions/task:Exec/task:Command", NS)
    copied_arguments = result.root.find("task:Actions/task:Exec/task:Arguments", NS)
    assert copied_command is not None
    assert copied_arguments is not None
    assert copied_command.text == r"D:\Profiles\Alice\Scripts\backup.ps1"
    assert copied_arguments.text == r'-File "C:\Users\Alice\Scripts\backup.ps1" --quiet'
    assert original_command.text == r"C:\Users\Alice\Scripts\backup.ps1"
    assert source.read_bytes() == source_bytes


def test_longest_component_bounded_path_mapping_wins() -> None:
    mappings = parse_path_mappings([r"C:\Users=D:\Users", r"C:\Users\Alice=E:\People\Alice"])

    assert mappings.rewrite(r"C:\Users\Alice\job.cmd") == r"E:\People\Alice\job.cmd"
    assert mappings.rewrite(r"C:\Users\Alice2\job.cmd") == r"D:\Users\Alice2\job.cmd"
    assert mappings.rewrite(r"C:\Windows\System32\cmd.exe") is None


def test_drive_root_mapping_matches_descendants() -> None:
    mappings = parse_path_mappings(["C:\\=D:\\"])

    assert mappings.rewrite(r"C:\Users\Alice\job.cmd") == r"D:\Users\Alice\job.cmd"


@pytest.mark.parametrize(
    "raw",
    [
        "missing-separator",
        r"relative=D:\Target",
        r"C:\Source=relative",
        r"C:\Source=",
    ],
)
def test_invalid_path_mapping_fails_fast(raw: str) -> None:
    with pytest.raises(MappingError):
        parse_path_mappings([raw])


def test_duplicate_mapping_sources_are_rejected() -> None:
    with pytest.raises(MappingError):
        parse_path_mappings([r"C:\Source=D:\One", r"c:\source=E:\Two"])
    with pytest.raises(MappingError):
        parse_user_mappings([r"OLDPC\Alice=NEW\Alice", r"oldpc\alice=OTHER\Alice"])


def test_builtin_identity_and_portable_command_need_no_mapping(tmp_path: Path) -> None:
    xml = (
        bound_task_xml()
        .replace("OLDPC\\Alice", "SYSTEM")
        .replace(r"C:\Users\Alice\Scripts\backup.ps1", "notepad.exe")
        .replace(r"C:\Users\Alice\Scripts", "%USERPROFILE%")
    )
    result = compile_task(load_task(write_task(tmp_path, xml)), path_mappings=(), user_mappings=())

    assert finding_codes(result) == ["TL301", "TL303"]
    assert not result.has_errors


def test_principal_group_id_is_mapped_like_other_account_bound_identities(tmp_path: Path) -> None:
    xml = bound_task_xml().replace(
        "<UserId>OLDPC\\Alice</UserId>\n      <LogonType>",
        "<GroupId>OLDPC\\Operators</GroupId>\n      <LogonType>",
        1,
    )
    document = load_task(write_task(tmp_path, xml))

    blocked = compile_task(document, path_mappings=(), user_mappings=())
    assert any(
        finding.code == "TL203" and finding.field.endswith("/GroupId")
        for finding in blocked.findings
    )

    mapped = compile_task(
        document,
        path_mappings=parse_path_mappings([r"C:\Users\Alice=D:\Profiles\Alice"]),
        user_mappings=parse_user_mappings([r"OLDPC\Operators=NEWPC\Operators"]),
    )
    group = mapped.root.find("task:Principals/task:Principal/task:GroupId", NS)
    assert group is not None and group.text == r"NEWPC\Operators"
    assert any(rewrite.field.endswith("/GroupId") for rewrite in mapped.rewrites)


def test_unsupported_action_and_security_descriptor_block_compilation(tmp_path: Path) -> None:
    xml = bound_task_xml(
        extra_action="<ComHandler><ClassId>{00000000-0000-0000-0000-000000000000}</ClassId></ComHandler>",
        security_descriptor="<SecurityDescriptor>D:(A;;FA;;;SY)</SecurityDescriptor>",
    )

    result = compile_task(
        load_task(write_task(tmp_path, xml)),
        path_mappings=parse_path_mappings([r"C:\Users\Alice=D:\Profiles\Alice"]),
        user_mappings=parse_user_mappings([r"OLDPC\Alice=NEWPC\Alice"]),
    )

    assert result.has_errors
    assert finding_codes(result) == ["TL204", "TL205", "TL302", "TL303"]
