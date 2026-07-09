from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from runtime_bootstrap import (
    RuntimeLayout,
    copy_tree,
    ensure_browsers,
    ensure_python,
    log,
)

APP_FILES = (
    "main.py",
    "requirements.txt",
    "README.md",
    "启动.bat",
    "reset-login.bat",
    "config.yaml",
)


def build_portable(stage: Path, *, force: bool = False, download_mode: str = "auto") -> Path:
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    layout = RuntimeLayout.for_pack_cache(ROOT)
    python_exe = ensure_python(layout, force=force)
    ensure_browsers(
        layout,
        python_exe,
        force=force,
        download_mode=download_mode,
    )

    copy_tree(layout.python_dir, stage / "runtime" / "python")
    copy_tree(layout.browsers_dir, stage / "browsers")

    scripts_dir = stage / "scripts"
    scripts_dir.mkdir(parents=True)
    for name in ("runtime_bootstrap.py", "ensure_runtime.py", "bootstrap.ps1"):
        shutil.copy2(ROOT / "scripts" / name, scripts_dir / name)

    for filename in APP_FILES:
        source = ROOT / filename
        if source.exists():
            shutil.copy2(source, stage / filename)

    copy_tree(ROOT / "src", stage / "src")

    zip_path = stage.with_suffix(".zip")
    if zip_path.exists():
        zip_path.unlink()
    shutil.make_archive(str(stage), "zip", root_dir=stage.parent, base_dir=stage.name)
    return zip_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build portable Windows package")
    parser.add_argument(
        "--output",
        default=str(ROOT / "dist" / "jd-work-order-reminder-portable"),
        help="Staging directory for portable package",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Ignore cache and rebuild browsers/runtime",
    )
    parser.add_argument(
        "--download",
        choices=("auto", "local", "mirror", "cdn"),
        default="auto",
        help="Browser source when download is required",
    )
    args = parser.parse_args()

    stage = Path(args.output)
    zip_path = build_portable(stage, force=args.force, download_mode=args.download)
    log("")
    log(f"Portable package ready: {stage}")
    log(f"Zip created: {zip_path}")
    log("Send the zip to colleagues. They only need to unzip and double-click 启动.bat")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        sys.exit(1)
