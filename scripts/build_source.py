from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SOURCE_FILES = (
    "main.py",
    "requirements.txt",
    "README.md",
    "run.bat",
    "reset-login.bat",
    "启动.bat",
    "config.yaml",
)

SCRIPT_FILES = (
    "runtime_bootstrap.py",
    "ensure_runtime.py",
    "bootstrap.ps1",
)


def log(message: str) -> None:
    print(message, flush=True)


def copy_tree(source: Path, destination: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
    )


def build_source(stage: Path) -> Path:
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    for filename in SOURCE_FILES:
        source = ROOT / filename
        if not source.exists():
            raise FileNotFoundError(f"Missing file: {source}")
        shutil.copy2(source, stage / filename)

    copy_tree(ROOT / "src", stage / "src")

    scripts_dir = stage / "scripts"
    scripts_dir.mkdir(parents=True)
    for filename in SCRIPT_FILES:
        shutil.copy2(ROOT / "scripts" / filename, scripts_dir / filename)

    zip_path = stage.with_suffix(".zip")
    if zip_path.exists():
        zip_path.unlink()
    shutil.make_archive(str(stage), "zip", root_dir=stage.parent, base_dir=stage.name)
    return zip_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build source Windows package")
    parser.add_argument(
        "--output",
        default=str(ROOT / "dist" / "jd-work-order-reminder-source"),
        help="Staging directory for source package",
    )
    args = parser.parse_args()

    stage = Path(args.output)
    zip_path = build_source(stage)
    log("")
    log(f"Source package ready: {stage}")
    log(f"Zip created: {zip_path}")
    log("Colleagues can unzip and double-click 启动.bat (no global Python install required)")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        sys.exit(1)
