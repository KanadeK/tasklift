"""Build deterministic TaskLift example and checksum release assets."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).parents[1]
VERSION = "0.1.0"


def build_assets(output: Path) -> None:
    wheel = output / f"tasklift-{VERSION}-py3-none-any.whl"
    source = output / f"tasklift-{VERSION}.tar.gz"
    for artifact in (wheel, source):
        if not artifact.is_file():
            raise SystemExit(f"required build artifact is missing: {artifact}")

    examples_zip = output / f"tasklift-examples-v{VERSION}.zip"
    with ZipFile(examples_zip, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted((ROOT / "examples").rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(ROOT).as_posix()
            info = ZipInfo(f"tasklift-examples-v{VERSION}/{relative}", (1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes())

    assets = sorted((wheel, source, examples_zip), key=lambda path: path.name)
    lines = [f"{_sha256(path)}  {path.name}" for path in assets]
    (output / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="ascii")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python scripts/release_assets.py OUTPUT_DIRECTORY")
    build_assets(Path(sys.argv[1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
