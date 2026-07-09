from __future__ import annotations

import hashlib
import re
from html import unescape


def strip_html(html: str, max_length: int = 200) -> str:
    text = re.sub(r"<[^>]+>", " ", html or "")
    text = unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_length:
        return text[: max_length - 1] + "…"
    return text


def comment_hash(comment: str) -> str:
    return hashlib.md5((comment or "").encode("utf-8")).hexdigest()[:12]


def reviewer_label(reviewer: str) -> str:
    mapping = {
        "technical_expert": "技术专家组",
    }
    return mapping.get(reviewer, reviewer)
