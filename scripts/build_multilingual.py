"""Build the optional multilingual Windows portable archive."""

from __future__ import annotations

import argparse
from importlib.metadata import version
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
EXE_NAME = "OpenCareEyes_Multilingual.exe"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    dist = args.output.resolve()
    release_version = version("opencareyes")
    dist.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
            "--workpath", str(ROOT / "build" / "multilingual"),
            "--distpath", str(dist), str(ROOT / "opencareyes.spec"),
        ],
        check=True,
        cwd=ROOT,
        env={**os.environ, "OPENCAREYES_BUILD_MULTILINGUAL": "1"},
    )
    archive = dist / f"OpenCareEyes_Multilingual_{release_version}.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
        bundle.write(dist / EXE_NAME, EXE_NAME)
        bundle.write(ROOT / "docs/multilingual.md", "README.md")
        for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
            bundle.write(ROOT / name, name)
        for path in sorted((ROOT / "licenses").rglob("*")):
            if path.is_file():
                bundle.write(path, path.relative_to(ROOT).as_posix())
    print(archive)


if __name__ == "__main__":
    main()
