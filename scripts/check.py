"""Run TaskLift's complete local, CI, and release acceptance gate."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from pathlib import Path
from typing import cast
from zipfile import ZipFile

ROOT = Path(__file__).parents[1]
PORTABLE = ROOT / "examples" / "portable"
MAPPED = ROOT / "examples" / "mapped"
BLOCKED = ROOT / "examples" / "blocked"
INVALID = ROOT / "examples" / "invalid" / "malformed.xml"
ENVIRONMENT = os.environ.copy()
ENVIRONMENT["PYTHONUTF8"] = "1"
ENVIRONMENT["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
ENVIRONMENT.setdefault("UV_CACHE_DIR", str(ROOT / ".uv-cache"))


def run(
    command: Sequence[str], *, expected: int = 0, capture: bool = False
) -> subprocess.CompletedProcess[str]:
    print(f"+ {' '.join(command)}", flush=True)
    result = subprocess.run(
        list(command),
        cwd=ROOT,
        env=ENVIRONMENT,
        check=False,
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )
    if result.returncode != expected:
        if capture:
            print(result.stdout, end="", file=sys.stdout)
            print(result.stderr, end="", file=sys.stderr)
        raise SystemExit(
            f"command exited {result.returncode}; expected {expected}: {' '.join(command)}"
        )
    return result


def check_runtime_dependencies() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    dependencies = cast(list[object], project["dependencies"])
    if dependencies:
        raise SystemExit(f"runtime dependencies must remain empty: {dependencies}")


def exercise_examples(temporary: Path) -> None:
    python = sys.executable
    portable = run([python, "-m", "tasklift", "audit", str(PORTABLE)], capture=True)
    if "WARNING TL301" not in portable.stdout:
        raise SystemExit("portable example did not preserve its PATH review warning")

    mapped = run([python, "-m", "tasklift", "audit", str(MAPPED)], expected=1, capture=True)
    if "ERROR TL201" not in mapped.stdout or "ERROR TL203" not in mapped.stdout:
        raise SystemExit("mapped example did not expose path and identity blockers")

    blocked_output = temporary / "blocked-output"
    blocked = run(
        [python, "-m", "tasklift", "plan", str(BLOCKED), "--out", str(blocked_output)],
        expected=1,
        capture=True,
    )
    if blocked_output.exists() or "ERROR TL204" not in blocked.stdout:
        raise SystemExit("blocked example wrote output or hid its unsupported action")

    invalid = run([python, "-m", "tasklift", "audit", str(INVALID)], expected=2, capture=True)
    if "TL101" not in invalid.stderr:
        raise SystemExit("malformed example did not preserve the operational error contract")

    output = temporary / "mapped-output"
    run(
        [
            python,
            "-m",
            "tasklift",
            "plan",
            str(MAPPED),
            "--path-map",
            r"C:\Users\Alice=D:\Profiles\Alice",
            "--user-map",
            r"OLDPC\Alice=NEWPC\Alice",
            "--out",
            str(output),
        ]
    )
    expected_files = {"manifest.json", "report.md", "tasks/backup.xml"}
    actual_files = {
        path.relative_to(output).as_posix() for path in output.rglob("*") if path.is_file()
    }
    if actual_files != expected_files:
        raise SystemExit(f"mapped example wrote unexpected files: {sorted(actual_files)}")
    manifest = cast(
        dict[str, object], json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    )
    summary = cast(dict[str, object], manifest["summary"])
    if summary != {"errors": 0, "rewrites": 4, "tasks": 1, "warnings": 1}:
        raise SystemExit(f"mapped example has unexpected summary: {summary}")
    tree = ET.parse(output / "tasks" / "backup.xml")
    namespace = "{http://schemas.microsoft.com/windows/2004/02/mit/task}"
    command = tree.getroot().find(f"{namespace}Actions/{namespace}Exec/{namespace}Command")
    if command is None or command.text != r"D:\Profiles\Alice\Scripts\backup.cmd":
        raise SystemExit("mapped example did not rewrite the command")


def exercise_package(temporary: Path) -> None:
    assets = temporary / "assets"
    run(
        [
            "uv",
            "build",
            "--no-sources",
            "--clear",
            "--no-create-gitignore",
            "--out-dir",
            str(assets),
        ]
    )
    run([sys.executable, "scripts/release_assets.py", str(assets)])
    expected_assets = {
        "SHA256SUMS.txt",
        "tasklift-0.1.0-py3-none-any.whl",
        "tasklift-0.1.0.tar.gz",
        "tasklift-examples-v0.1.0.zip",
    }
    actual_assets = {path.name for path in assets.iterdir()}
    if actual_assets != expected_assets:
        raise SystemExit(f"unexpected release assets: {sorted(actual_assets)}")

    wheel = assets / "tasklift-0.1.0-py3-none-any.whl"
    with ZipFile(wheel) as archive:
        names = set(archive.namelist())
        required = {
            "tasklift/__init__.py",
            "tasklift/__main__.py",
            "tasklift/cli.py",
            "tasklift/migration.py",
            "tasklift/model.py",
            "tasklift/plan.py",
            "tasklift/report.py",
            "tasklift/xmlio.py",
        }
        if not required.issubset(names):
            raise SystemExit(f"wheel is missing modules: {sorted(required - names)}")

    examples_zip = assets / "tasklift-examples-v0.1.0.zip"
    with ZipFile(examples_zip) as archive:
        if "tasklift-examples-v0.1.0/examples/mapped/backup.xml" not in archive.namelist():
            raise SystemExit("examples release asset is missing the mapped fixture")

    clean_environment = temporary / "clean-environment"
    run([sys.executable, "-m", "venv", str(clean_environment)])
    clean_python = python_in(clean_environment)
    run([str(clean_python), "-m", "pip", "install", "--no-deps", str(wheel)])
    executable = executable_in(clean_environment, "tasklift")
    version = run([str(executable), "--version"], capture=True)
    if version.stdout.strip() != "tasklift 0.1.0":
        raise SystemExit(f"unexpected installed version: {version.stdout!r}")

    installed_output = temporary / "installed-output"
    run(
        [
            str(executable),
            "plan",
            str(MAPPED),
            "--path-map",
            r"C:\Users\Alice=D:\Profiles\Alice",
            "--user-map",
            r"OLDPC\Alice=NEWPC\Alice",
            "--out",
            str(installed_output),
        ]
    )
    installed_failure = run(
        [str(executable), "plan", str(BLOCKED), "--out", str(temporary / "installed-fail")],
        expected=1,
        capture=True,
    )
    if "ERROR TL204" not in installed_failure.stdout:
        raise SystemExit("installed CLI did not preserve the blocked failure path")


def executable_in(virtual_environment: Path, name: str) -> Path:
    if os.name == "nt":
        return virtual_environment / "Scripts" / f"{name}.exe"
    return virtual_environment / "bin" / name


def python_in(virtual_environment: Path) -> Path:
    if os.name == "nt":
        return virtual_environment / "Scripts" / "python.exe"
    return virtual_environment / "bin" / "python"


def main() -> int:
    run(["uv", "lock", "--check"])
    run(["uv", "--preview-features", "audit-command", "audit", "--locked"])
    run(["uv", "run", "--no-sync", "ruff", "format", "--check", "."])
    run(["uv", "run", "--no-sync", "ruff", "check", "."])
    run(["uv", "run", "--no-sync", "mypy", "src", "tests", "scripts"])
    with tempfile.TemporaryDirectory(prefix="tasklift-check-") as directory:
        temporary = Path(directory)
        run(
            [
                "uv",
                "run",
                "--no-sync",
                "pytest",
                "--basetemp",
                str(temporary / "pytest"),
                "--cov=tasklift",
                "--cov-branch",
                "--cov-report=term-missing",
                "--cov-fail-under=90",
            ]
        )
        check_runtime_dependencies()
        exercise_examples(temporary)
        exercise_package(temporary)
    print("TASKLIFT_RELEASE_GATE=PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
