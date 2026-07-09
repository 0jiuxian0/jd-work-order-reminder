from __future__ import annotations

import logging
from datetime import datetime

from src.config import LOG_FILE_PATH, ensure_storage_dir
from src.table_format import format_box_table

_initialized = False

_COMPONENT_LOGGERS = {
    "启动": "main",
    "轮询": "poll",
    "浏览器": "browser",
    "通知": "notify",
}


def setup_logging() -> None:
    global _initialized
    if _initialized:
        return

    ensure_storage_dir()
    root = logging.getLogger("jd-ticket")
    root.setLevel(logging.DEBUG)
    root.handlers.clear()

    file_handler = logging.FileHandler(LOG_FILE_PATH, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] [%(name)s] %(message)s")
    )
    root.addHandler(file_handler)
    _initialized = True


def get_logger(name: str) -> logging.Logger:
    setup_logging()
    return logging.getLogger(f"jd-ticket.{name}")


def _file_logger(component: str) -> logging.Logger:
    return get_logger(_COMPONENT_LOGGERS.get(component, component))


def console_print(message: str) -> None:
    print(message)


def log(component: str, message: str) -> None:
    line = f"[{datetime.now():%H:%M:%S}] [{component}] {message}"
    print(line)
    _file_logger(component).info(message)


def log_ok(component: str, message: str) -> None:
    log(component, f"OK {message}")


def log_fail(component: str, message: str) -> None:
    line = f"[{datetime.now():%H:%M:%S}] [{component}] FAIL {message}"
    print(line)
    _file_logger(component).error(f"FAIL {message}")


def log_table(
    component: str,
    title: str,
    headers: tuple[str, ...],
    rows: list[tuple[str, ...]],
) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] [{component}] {title}")

    if not rows:
        _file_logger(component).info("%s\n(无)", title)
        return

    table_lines = format_box_table(
        headers,
        rows,
        min_widths=(10, 10, 12, 40),
        max_widths=(12, 12, 14, 56),
    )
    for line in table_lines:
        print(f"  {line}")

    _file_logger(component).info("%s\n%s", title, "\n".join(table_lines))
