from __future__ import annotations

import unicodedata


def _char_display_width(char: str) -> int:
    if unicodedata.combining(char):
        return 0
    east_asian = unicodedata.east_asian_width(char)
    if east_asian in ("F", "W"):
        return 2
    return 1


def display_width(text: str) -> int:
    return sum(_char_display_width(char) for char in text)


def truncate_display(text: str, max_width: int) -> str:
    if display_width(text) <= max_width:
        return text

    width = 0
    result: list[str] = []
    for char in text:
        char_width = _char_display_width(char)
        if width + char_width > max_width - 1:
            result.append("…")
            break
        result.append(char)
        width += char_width
    return "".join(result)


def pad_display(text: str, width: int) -> str:
    clipped = truncate_display(text, width)
    padding = width - display_width(clipped)
    return clipped + (" " * max(padding, 0))


def format_box_table(
    headers: tuple[str, ...],
    rows: list[tuple[str, ...]],
    *,
    min_widths: tuple[int, ...] | None = None,
    max_widths: tuple[int, ...] | None = None,
) -> list[str]:
    if len(headers) == 0:
        return []

    column_count = len(headers)
    widths = [display_width(header) for header in headers]

    for row in rows:
        for index in range(column_count):
            cell = row[index] if index < len(row) else ""
            widths[index] = max(widths[index], display_width(cell))

    if min_widths:
        for index, minimum in enumerate(min_widths):
            if index < len(widths):
                widths[index] = max(widths[index], minimum)

    if max_widths:
        for index, maximum in enumerate(max_widths):
            if index < len(widths):
                widths[index] = min(widths[index], maximum)

    def border(left: str, middle: str, right: str) -> str:
        segments = [left]
        for index, width in enumerate(widths):
            segments.append("─" * (width + 2))
            if index < len(widths) - 1:
                segments.append(middle)
        segments.append(right)
        return "".join(segments)

    def row_line(cells: tuple[str, ...]) -> str:
        parts = ["│"]
        for index, width in enumerate(widths):
            cell = cells[index] if index < len(cells) else ""
            parts.append(f" {pad_display(cell, width)} │")
        return "".join(parts)

    lines = [
        border("┌", "┬", "┐"),
        row_line(headers),
        border("├", "┼", "┤"),
    ]
    lines.extend(row_line(row) for row in rows)
    lines.append(border("└", "┴", "┘"))
    return lines
