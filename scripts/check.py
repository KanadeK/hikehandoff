from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from hikehandoff import __version__

ROOT = Path(__file__).resolve().parents[1]
VERSION = __version__
PYTHON = sys.executable


def run(command: list[str], *, expected: int = 0) -> None:
    print("+", subprocess.list2cmdline(command), flush=True)
    result = subprocess.run(command, cwd=ROOT, check=False)
    if result.returncode != expected:
        raise SystemExit(
            f"command returned {result.returncode}; expected {expected}: "
            f"{subprocess.list2cmdline(command)}"
        )


def compare_reports(first: Path, second: Path) -> None:
    for name in ("plan.json", "plan.md", "plan.html"):
        if (first / name).read_bytes() != (second / name).read_bytes():
            raise SystemExit(f"non-deterministic report: {name}")


def main() -> None:
    build_dir = ROOT / "build"
    dist_dir = ROOT / "dist"
    release_dir = ROOT / "release"
    test_temp = ROOT / ".test-tmp"
    for path in (build_dir, dist_dir, release_dir, test_temp):
        if path.exists():
            shutil.rmtree(path)

    run(
        [
            PYTHON,
            "-m",
            "pytest",
            "--cov",
            "--cov-branch",
            "--cov-report=term-missing",
            "--cov-fail-under=90",
            "--basetemp",
            str(test_temp),
            "-p",
            "no:cacheprovider",
        ]
    )
    run([PYTHON, "-m", "ruff", "check", "src", "tests", "scripts"])
    run([PYTHON, "-m", "ruff", "format", "--check", "src", "tests", "scripts"])
    run([PYTHON, "-m", "mypy", "src", "tests"])
    run([PYTHON, "-m", "pip_audit", "--skip-editable", "--progress-spinner", "off"])
    run([PYTHON, "-m", "build", "--outdir", str(dist_dir)])

    release_dir.mkdir()
    for artifact in sorted(dist_dir.iterdir()):
        shutil.copy2(artifact, release_dir / artifact.name)

    zipapp = release_dir / f"hikehandoff-{VERSION}.pyz"
    run(
        [
            PYTHON,
            "-m",
            "zipapp",
            "src",
            "-m",
            "hikehandoff:main",
            "-o",
            str(zipapp),
            "-p",
            "/usr/bin/env python3",
        ]
    )

    example_bundle = release_dir / f"hikehandoff-{VERSION}-examples.zip"
    with ZipFile(example_bundle, "w", ZIP_DEFLATED) as archive:
        for path in sorted((ROOT / "examples").glob("*.json")):
            archive.write(path, f"hikehandoff-examples/{path.name}")
        archive.write(ROOT / "examples" / "README.md", "hikehandoff-examples/README.md")

    feasible = ROOT / "examples" / "feasible.json"
    blocked_examples = sorted((ROOT / "examples").glob("blocked-*.json"))
    with tempfile.TemporaryDirectory(prefix="hikehandoff-check-") as raw_temp:
        temp = Path(raw_temp)
        first = temp / "first"
        second = temp / "second"
        run([PYTHON, "-m", "hikehandoff", "check", str(feasible)])
        run([PYTHON, "-m", "hikehandoff", "plan", str(feasible), "--output", str(first)])
        run([PYTHON, "-m", "hikehandoff", "plan", str(feasible), "--output", str(second)])
        compare_reports(first, second)
        compare_reports(first, ROOT / "examples" / "generated")
        for example in blocked_examples:
            run(
                [PYTHON, "-m", "hikehandoff", "check", str(example), "--json"],
                expected=1,
            )

        run([PYTHON, "-S", str(zipapp), "version"])
        run([PYTHON, "-S", str(zipapp), "check", str(feasible)])

        wheels = sorted(release_dir.glob("*.whl"))
        if len(wheels) != 1:
            raise SystemExit(f"expected one wheel, found {len(wheels)}")
        clean_env = temp / "clean-env"
        venv.EnvBuilder(with_pip=True).create(clean_env)
        clean_python = clean_env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        clean_cli = clean_env / (
            "Scripts/hikehandoff.exe" if os.name == "nt" else "bin/hikehandoff"
        )
        run(
            [
                str(clean_python),
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-deps",
                str(wheels[0]),
            ]
        )
        run([str(clean_cli), "version"])
        run([str(clean_cli), "check", str(feasible)])

    assets = sorted(release_dir.iterdir())
    checksum_lines = [
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}" for path in assets
    ]
    (release_dir / "checksums.txt").write_text(
        "\n".join(checksum_lines) + "\n", encoding="utf-8", newline="\n"
    )
    print("Release assets:")
    for path in sorted(release_dir.iterdir()):
        print(f"- {path.name}")
    print(f"PASS HikeHandoff {VERSION} release gate")


if __name__ == "__main__":
    main()
