from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from src.config import SEEN_STATE_PATH, ensure_storage_dir
from src.utils import comment_hash, strip_html


@dataclass
class NewReply:
    ticket_id: str
    question_des: str
    reviewer: str
    create_time: str
    create_time_stamp: str
    comment_text: str

    @property
    def summary(self) -> str:
        return strip_html(self.comment_text)


class ReplyDetector:
    def __init__(self, jd_pin: str, state_path=SEEN_STATE_PATH) -> None:
        self.jd_pin = jd_pin
        self.state_path = state_path
        self._state = self._load_state()

    def _load_state(self) -> dict[str, Any]:
        if not self.state_path.exists():
            return {"initialized": False, "message_keys": [], "tracked_tickets": {}}
        try:
            with self.state_path.open(encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            return {"initialized": False, "message_keys": [], "tracked_tickets": {}}

        data.setdefault("message_keys", [])
        data.setdefault("initialized", False)
        data.setdefault("tracked_tickets", {})
        return data

    def save(self) -> None:
        ensure_storage_dir()
        with self.state_path.open("w", encoding="utf-8") as f:
            json.dump(self._state, f, ensure_ascii=False, indent=2)

    @property
    def initialized(self) -> bool:
        return bool(self._state.get("initialized"))

    def get_tracked_ticket_ids(self) -> set[str]:
        tracked = self._state.get("tracked_tickets") or {}
        return {str(ticket_id) for ticket_id in tracked.keys()}

    def update_tracked_tickets(self, tickets: list[dict[str, Any]]) -> list[dict[str, Any]]:
        tracked: dict[str, Any] = dict(self._state.get("tracked_tickets") or {})
        current_ids = {
            str(ticket.get("ticketId") or ticket.get("id") or "")
            for ticket in tickets
            if ticket.get("ticketId") or ticket.get("id")
        }

        removed_tickets = [
            {
                "ticketId": ticket_id,
                "questionDes": tracked[ticket_id].get("questionDes", ""),
            }
            for ticket_id in sorted(set(tracked.keys()) - current_ids)
        ]

        self._state["tracked_tickets"] = {
            str(ticket.get("ticketId") or ticket.get("id") or ""): {
                "questionDes": ticket.get("questionDes") or ticket.get("processName") or "",
            }
            for ticket in tickets
            if ticket.get("ticketId") or ticket.get("id")
        }
        return removed_tickets

    def _message_key(self, ticket_id: str, comment: dict[str, Any]) -> str:
        reviewer = comment.get("reviewer") or ""
        ts = str(comment.get("createTimeStamp") or comment.get("createTime") or "")
        digest = comment_hash(comment.get("comment") or "")
        return f"{ticket_id}:{ts}:{reviewer}:{digest}"

    def _is_own_comment(self, comment: dict[str, Any]) -> bool:
        return (comment.get("reviewer") or "") == self.jd_pin

    def process_ticket(
        self,
        ticket: dict[str, Any],
        comments: list[dict[str, Any]],
    ) -> list[NewReply]:
        ticket_id = str(ticket.get("ticketId") or ticket.get("id") or "")
        question_des = ticket.get("questionDes") or ticket.get("processName") or ""
        known_keys = set(self._state.get("message_keys") or [])
        new_replies: list[NewReply] = []
        pending_keys: list[str] = []

        for comment in comments:
            if self._is_own_comment(comment):
                continue

            key = self._message_key(ticket_id, comment)
            if key in known_keys:
                continue

            pending_keys.append(key)
            if self.initialized:
                new_replies.append(
                    NewReply(
                        ticket_id=ticket_id,
                        question_des=question_des,
                        reviewer=comment.get("reviewer") or "未知",
                        create_time=str(comment.get("createTime") or ""),
                        create_time_stamp=str(comment.get("createTimeStamp") or ""),
                        comment_text=comment.get("comment") or "",
                    )
                )

        for key in pending_keys:
            known_keys.add(key)

        self._state["message_keys"] = sorted(known_keys)
        return new_replies

    def mark_initialized(self) -> None:
        self._state["initialized"] = True
