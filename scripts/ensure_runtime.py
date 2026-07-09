from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from runtime_bootstrap import RuntimeLayout, ensure_project_runtime, log, runtime_ready


def main() -> None:
    parser = argparse.ArgumentParser(description="Ensure project-local Python and Playwright browsers")
    parser.add_argument("--force-python", action="store_true", help="Reinstall project Python")
    parser.add_argument("--force-browsers", action="store_true", help="Reinstall project browsers")
    parser.add_argument(
        "--download",
        choices=("auto", "local", "mirror", "cdn"),
        default="auto",
        help="Browser download source when project browsers are missing",
    )
    args = parser.parse_args()

    layout = RuntimeLayout.for_project(ROOT)
    if runtime_ready(layout) and not args.force_python and not args.force_browsers:
        log("Project runtime is ready")
        return

    log("Setting up project-local runtime (runtime/python and browsers/)")
    ensure_project_runtime(
        ROOT,
        force_python=args.force_python,
        force_browsers=args.force_browsers,
        download_mode=args.download,
    )
    log("Setup complete")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Setup failed: {exc}", file=sys.stderr)
        sys.exit(1)
