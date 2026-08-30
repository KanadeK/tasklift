from __future__ import annotations

from pathlib import Path

import pytest

from tasklift.xmlio import MAX_TASK_XML_BYTES, TaskXmlError, discover_task_files, load_task

NS = "http://schemas.microsoft.com/windows/2004/02/mit/task"


def task_xml(*, command: str = "notepad.exe", uri: str = r"\Demo") -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Task version="1.4" xmlns="{NS}">
  <RegistrationInfo><URI>{uri}</URI></RegistrationInfo>
  <Triggers><LogonTrigger><Enabled>true</Enabled></LogonTrigger></Triggers>
  <Principals><Principal id="Author"><UserId>SYSTEM</UserId></Principal></Principals>
  <Settings><Enabled>true</Enabled></Settings>
  <Actions Context="Author"><Exec><Command>{command}</Command></Exec></Actions>
</Task>
"""


def test_discovers_one_file_or_recursive_directory_in_stable_order(tmp_path: Path) -> None:
    root = tmp_path / "exported"
    (root / "Nested").mkdir(parents=True)
    (root / "z.xml").write_text(task_xml(uri=r"\Z"), encoding="utf-8")
    (root / "Nested" / "a.XML").write_text(task_xml(uri=r"\A"), encoding="utf-8")
    (root / "ignored.txt").write_text("not a task", encoding="utf-8")

    assert discover_task_files(root) == [root / "Nested" / "a.XML", root / "z.xml"]
    assert discover_task_files(root / "z.xml") == [root / "z.xml"]


def test_discovery_rejects_missing_non_xml_and_empty_inputs(tmp_path: Path) -> None:
    missing = tmp_path / "missing"
    text = tmp_path / "task.txt"
    text.write_text(task_xml(), encoding="utf-8")
    empty = tmp_path / "empty"
    empty.mkdir()

    for target in (missing, text, empty):
        with pytest.raises(TaskXmlError) as raised:
            discover_task_files(target)
        assert raised.value.code == "TL100"


def test_loads_supported_task_and_preserves_the_document_tree(tmp_path: Path) -> None:
    source = tmp_path / "task.xml"
    source.write_text(task_xml(), encoding="utf-8")

    document = load_task(source)

    assert document.source == source
    assert document.uri == r"\Demo"
    assert document.root.tag == f"{{{NS}}}Task"
    assert document.root.find(f"{{{NS}}}Triggers") is not None


@pytest.mark.parametrize(
    ("xml", "code"),
    [
        ("<Task>", "TL101"),
        ("<Task xmlns='urn:not-task'><Actions /></Task>", "TL101"),
        (f"<Task xmlns='{NS}'><Settings /></Task>", "TL102"),
        (f"<Task xmlns='{NS}'><Actions><Exec /></Actions></Task>", "TL102"),
        (
            f"<Task xmlns='{NS}'><Actions><Exec><Command>  </Command></Exec></Actions></Task>",
            "TL102",
        ),
    ],
)
def test_rejects_malformed_or_unsupported_task_xml(tmp_path: Path, xml: str, code: str) -> None:
    source = tmp_path / "task.xml"
    source.write_text(xml, encoding="utf-8")

    with pytest.raises(TaskXmlError) as raised:
        load_task(source)

    assert raised.value.code == code
    assert str(source) in str(raised.value)


def test_rejects_xml_larger_than_the_documented_boundary(tmp_path: Path) -> None:
    source = tmp_path / "oversized.xml"
    source.write_bytes(b" " * (MAX_TASK_XML_BYTES + 1))

    with pytest.raises(TaskXmlError) as raised:
        load_task(source)

    assert raised.value.code == "TL100"
    assert "5 MiB" in str(raised.value)


def test_rejects_a_symlinked_input_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    linked = tmp_path / "linked"
    linked.mkdir()
    (linked / "task.xml").write_text(task_xml(), encoding="utf-8")
    monkeypatch.setattr(Path, "is_symlink", lambda path: path == linked)

    with pytest.raises(TaskXmlError) as raised:
        discover_task_files(linked)

    assert raised.value.code == "TL100"
    assert "symbolic-link" in str(raised.value)


def test_rejects_dtd_or_entity_declarations_before_xml_parsing(tmp_path: Path) -> None:
    source = tmp_path / "entity.xml"
    source.write_text(
        f"""<!DOCTYPE Task [<!ENTITY source "old-machine">]>
<Task xmlns="{NS}"><Actions><Exec><Command>&source;</Command></Exec></Actions></Task>
""",
        encoding="utf-8",
    )

    with pytest.raises(TaskXmlError) as raised:
        load_task(source)

    assert raised.value.code == "TL101"
    assert "DTD" in str(raised.value)


def test_loads_utf16_task_scheduler_export(tmp_path: Path) -> None:
    source = tmp_path / "utf16.xml"
    source.write_text(
        task_xml().replace('encoding="UTF-8"', 'encoding="UTF-16"'), encoding="utf-16"
    )

    assert load_task(source).uri == r"\Demo"
