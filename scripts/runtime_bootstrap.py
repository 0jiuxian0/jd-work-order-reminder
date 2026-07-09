from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

PYTHON_VERSION = "3.12.7"
EMBED_NAME = f"python-{PYTHON_VERSION}-embed-amd64.zip"
EMBED_URL = f"https://www.python.org/ftp/python/{PYTHON_VERSION}/{EMBED_NAME}"
GET_PIP_URL = "https://bootstrap.pypa.io/get-pip.py"
NP_MIRROR_CFT = "https://cdn.npmmirror.com/binaries/chrome-for-testing"
NP_MIRROR_PW = "https://cdn.npmmirror.com/binaries/playwright"


@dataclass(frozen=True)
class RuntimeLayout:
    root: Path
    python_dir: Path
    browsers_dir: Path
    download_dir: Path
    requirements_stamp: Path

    @classmethod
    def for_project(cls, root: Path) -> RuntimeLayout:
        cache = root / "build" / "cache"
        return cls(
            root=root,
            python_dir=root / "runtime" / "python",
            browsers_dir=root / "browsers",
            download_dir=cache / "downloads",
            requirements_stamp=cache / "requirements.txt",
        )

    @classmethod
    def for_pack_cache(cls, root: Path) -> RuntimeLayout:
        cache = root / "build" / "cache"
        return cls(
            root=root,
            python_dir=cache / "runtime" / "python",
            browsers_dir=cache / "browsers",
            download_dir=cache / "downloads",
            requirements_stamp=cache / "requirements.txt",
        )


def log(message: str) -> None:
    print(message, flush=True)


def download(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        return

    log(f"Downloading {url}")

    def report(block_num: int, block_size: int, total_size: int) -> None:
        if total_size <= 0:
            return
        downloaded = block_num * block_size
        percent = min(downloaded * 100 // total_size, 100)
        if block_num == 0 or percent % 10 == 0:
            log(f"  progress: {percent}%")

    urllib.request.urlretrieve(url, destination, reporthook=report)


def copy_tree(source: Path, destination: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
    )


def python_ready(layout: RuntimeLayout) -> bool:
    return (layout.python_dir / "python.exe").is_file()


def browsers_ready(path: Path) -> bool:
    if not path.is_dir():
        return False
    return any(
        item.is_dir() and item.name.startswith("chromium-") and not item.name.startswith("chromium_headless")
        for item in path.iterdir()
    )


def runtime_ready(layout: RuntimeLayout) -> bool:
    return python_ready(layout) and browsers_ready(layout.browsers_dir)


def _requirements_changed(layout: RuntimeLayout) -> bool:
    requirements = layout.root / "requirements.txt"
    if not layout.requirements_stamp.exists():
        return True
    return layout.requirements_stamp.read_text(encoding="utf-8") != requirements.read_text(encoding="utf-8")


def _write_requirements_stamp(layout: RuntimeLayout) -> None:
    layout.requirements_stamp.parent.mkdir(parents=True, exist_ok=True)
    layout.requirements_stamp.write_text(
        (layout.root / "requirements.txt").read_text(encoding="utf-8"),
        encoding="utf-8",
    )


def _build_embed_python(layout: RuntimeLayout) -> Path:
    embed_zip = layout.download_dir / EMBED_NAME
    download(EMBED_URL, embed_zip)

    if layout.python_dir.exists():
        shutil.rmtree(layout.python_dir)
    layout.python_dir.mkdir(parents=True)

    with zipfile.ZipFile(embed_zip) as archive:
        archive.extractall(layout.python_dir)

    site_packages = layout.python_dir / "Lib" / "site-packages"
    site_packages.mkdir(parents=True, exist_ok=True)

    pth_files = list(layout.python_dir.glob("python*._pth"))
    if not pth_files:
        raise RuntimeError("Embeddable python ._pth file not found")
    pth_files[0].write_text(
        "\n".join(
            [
                "python312.zip",
                ".",
                "Lib/site-packages",
                "import site",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    python_exe = layout.python_dir / "python.exe"
    if not python_exe.exists():
        raise RuntimeError("python.exe not found in embed package")

    get_pip = layout.download_dir / "get-pip.py"
    download(GET_PIP_URL, get_pip)
    subprocess.run([str(python_exe), str(get_pip), "--no-warn-script-location"], check=True)
    subprocess.run(
        [
            str(python_exe),
            "-m",
            "pip",
            "install",
            "-r",
            str(layout.root / "requirements.txt"),
            "--no-warn-script-location",
        ],
        check=True,
    )
    _write_requirements_stamp(layout)
    return python_exe


def ensure_python(layout: RuntimeLayout, *, force: bool = False) -> Path:
    if python_ready(layout) and not force and not _requirements_changed(layout):
        log(f"Using project Python: {layout.python_dir / 'python.exe'}")
        return layout.python_dir / "python.exe"

    log(f"Installing project Python to {layout.python_dir}")
    return _build_embed_python(layout)


def _load_browsers_manifest(layout: RuntimeLayout) -> dict:
    candidates = [
        layout.python_dir / "Lib" / "site-packages" / "playwright" / "driver" / "package" / "browsers.json",
        layout.root / ".venv" / "Lib" / "site-packages" / "playwright" / "driver" / "package" / "browsers.json",
    ]
    for path in candidates:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    raise RuntimeError("browsers.json not found; install project Python first")


def _browser_entry(manifest: dict, name: str) -> dict:
    for browser in manifest.get("browsers", []):
        if browser.get("name") == name:
            return browser
    raise RuntimeError(f"Browser definition not found: {name}")


def _copy_playwright_browsers(source: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        if item.name.startswith("chromium_headless_shell"):
            continue
        target = destination / item.name
        if item.is_dir():
            copy_tree(item, target)
        else:
            shutil.copy2(item, target)


def _extract_zip(zip_path: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(destination)


def _mark_installed(directory: Path) -> None:
    (directory / "INSTALLATION_COMPLETE").write_text("", encoding="utf-8")


def _download_npmmirror_browsers(layout: RuntimeLayout, destination: Path) -> None:
    manifest = _load_browsers_manifest(layout)
    chromium = _browser_entry(manifest, "chromium")
    ffmpeg = _browser_entry(manifest, "ffmpeg")
    winldd = _browser_entry(manifest, "winldd")

    revision = chromium["revision"]
    browser_version = chromium["browserVersion"]

    chromium_dir = destination / f"chromium-{revision}"
    chromium_zip = layout.download_dir / f"chromium-{revision}-win64.zip"
    chromium_url = f"{NP_MIRROR_CFT}/{browser_version}/win64/chrome-win64.zip"
    download(chromium_url, chromium_zip)
    if chromium_dir.exists():
        shutil.rmtree(chromium_dir)
    _extract_zip(chromium_zip, chromium_dir)
    _mark_installed(chromium_dir)

    ffmpeg_dir = destination / f"ffmpeg-{ffmpeg['revision']}"
    ffmpeg_zip = layout.download_dir / f"ffmpeg-{ffmpeg['revision']}-win64.zip"
    ffmpeg_url = f"{NP_MIRROR_PW}/builds/ffmpeg/{ffmpeg['revision']}/ffmpeg-win64.zip"
    download(ffmpeg_url, ffmpeg_zip)
    if ffmpeg_dir.exists():
        shutil.rmtree(ffmpeg_dir)
    _extract_zip(ffmpeg_zip, ffmpeg_dir)
    _mark_installed(ffmpeg_dir)

    winldd_dir = destination / f"winldd-{winldd['revision']}"
    winldd_zip = layout.download_dir / f"winldd-{winldd['revision']}-win64.zip"
    winldd_url = f"{NP_MIRROR_PW}/builds/winldd/{winldd['revision']}/winldd-win64.zip"
    download(winldd_url, winldd_zip)
    if winldd_dir.exists():
        shutil.rmtree(winldd_dir)
    _extract_zip(winldd_zip, winldd_dir)
    _mark_installed(winldd_dir)


def _download_official_browsers(python_exe: Path, destination: Path) -> None:
    env = os.environ.copy()
    env["PLAYWRIGHT_BROWSERS_PATH"] = str(destination.resolve())
    subprocess.run(
        [str(python_exe), "-m", "playwright", "install", "chromium", "--no-shell"],
        env=env,
        check=True,
    )


def _local_ms_playwright_dir() -> Path | None:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return None
    path = Path(local_app_data) / "ms-playwright"
    if browsers_ready(path):
        return path
    return None


def ensure_browsers(
    layout: RuntimeLayout,
    python_exe: Path,
    *,
    force: bool = False,
    download_mode: str = "auto",
) -> None:
    if browsers_ready(layout.browsers_dir) and not force:
        log(f"Using project browsers: {layout.browsers_dir}")
        return

    layout.browsers_dir.mkdir(parents=True, exist_ok=True)

    local_browsers = None if force else _local_ms_playwright_dir()
    if local_browsers is not None and download_mode in {"auto", "local"}:
        log(f"Copying browsers into project from {local_browsers}")
        _copy_playwright_browsers(local_browsers, layout.browsers_dir)
        return

    if download_mode in {"auto", "mirror"}:
        log(f"Downloading browsers into project from npmmirror: {layout.browsers_dir}")
        try:
            _download_npmmirror_browsers(layout, layout.browsers_dir)
            return
        except Exception as exc:
            if download_mode == "mirror":
                raise
            log(f"npmmirror download failed: {exc}")
            log("Falling back to Playwright official CDN")

    log(f"Downloading browsers into project from official CDN: {layout.browsers_dir}")
    _download_official_browsers(python_exe, layout.browsers_dir)


def ensure_project_runtime(
    root: Path,
    *,
    force_python: bool = False,
    force_browsers: bool = False,
    download_mode: str = "auto",
) -> Path:
    layout = RuntimeLayout.for_project(root)
    if runtime_ready(layout) and not force_python and not force_browsers:
        log("Project runtime is ready")
        return layout.python_dir / "python.exe"

    python_exe = ensure_python(layout, force=force_python)
    ensure_browsers(
        layout,
        python_exe,
        force=force_browsers,
        download_mode=download_mode,
    )
    return python_exe
