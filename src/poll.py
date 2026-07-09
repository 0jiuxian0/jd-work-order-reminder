from __future__ import annotations

import traceback
from dataclasses import dataclass

from src.logger import get_logger, log, log_fail, log_ok, log_table


@dataclass
class TicketCheckRow:
    ticket_id: str
    ticket_status: str
    reply_status: str
    question_des: str


def _truncate_text(text: str, max_len: int = 50) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1] + "…"


def _ticket_status_label(ticket: dict) -> str:
    for key in ("statusName", "statusText"):
        value = ticket.get(key)
        if value:
            return str(value)
    status = ticket.get("status")
    if status is not None:
        return str(status)
    return "未知"


async def _resolve_ticket_status(client, ticket: dict) -> str:
    label = _ticket_status_label(ticket)
    if label != "未知":
        return label

    ticket_id = ticket.get("ticketId") or ticket.get("id")
    if not ticket_id:
        return "未知"

    logger = get_logger("poll")
    try:
        result = await client.get_ticket(ticket_id)
        data = result.get("data") or {}
        label = _ticket_status_label(data)
        if label != "未知":
            return label
    except Exception as exc:
        logger.warning(
            "获取工单状态失败 ticketId=%s %s: %s",
            ticket_id,
            type(exc).__name__,
            exc,
        )
    return "非进行中"


def _print_ticket_check_table(rows: list[TicketCheckRow]) -> None:
    log_table(
        "轮询",
        f"检查工单 ({len(rows)})",
        ("工单号", "工单状态", "回复状态", "标题"),
        [
            (row.ticket_id, row.ticket_status, row.reply_status, row.question_des)
            for row in rows
        ],
    )


async def _process_ticket_replies(
    client,
    detector,
    session,
    ticket: dict,
    notify_cfg: dict,
    detail_url_template: str,
    *,
    ticket_status: str,
) -> tuple[int, bool, TicketCheckRow]:
    logger = get_logger("poll")
    ticket_id = str(ticket.get("ticketId") or ticket.get("id") or "")
    question_des = ticket.get("questionDes") or ticket.get("processName") or ""
    short_desc = _truncate_text(question_des)
    logger.info(
        "检查工单 ticketId=%s ticket_status=%s questionDes=%r",
        ticket_id,
        ticket_status,
        question_des[:120],
    )

    try:
        comments = await client.get_comments(ticket_id)
    except Exception as exc:
        log_fail("轮询", f"获取评论失败 ticketId={ticket_id}: {type(exc).__name__}: {exc}")
        logger.debug(traceback.format_exc())
        return (
            0,
            False,
            TicketCheckRow(ticket_id, ticket_status, "失败", short_desc),
        )

    jd_replies = [c for c in comments if (c.get("reviewer") or "") != detector.jd_pin]
    logger.info(
        "评论统计 ticketId=%s total=%s jd_side=%s",
        ticket_id,
        len(comments),
        len(jd_replies),
    )
    for comment in jd_replies[-3:]:
        logger.info(
            "京东评论 ticketId=%s reviewer=%s time=%s ts=%s",
            ticket_id,
            comment.get("reviewer"),
            comment.get("createTime"),
            comment.get("createTimeStamp"),
        )

    new_replies = detector.process_ticket(ticket, comments)
    if new_replies:
        reply_status = f"新回复({len(new_replies)})"
        logger.info("发现新回复 ticketId=%s count=%s", ticket_id, len(new_replies))
    elif detector.initialized:
        reply_status = "无新回复"
        logger.info("无新回复 ticketId=%s", ticket_id)
    else:
        reply_status = "首次基线"
        logger.info(
            "首次基线 ticketId=%s recorded_jd_comments=%s skip_notify",
            ticket_id,
            len(jd_replies),
        )

    from src.notifier import notify_new_reply

    for index, reply in enumerate(new_replies):
        await notify_new_reply(
            reply,
            session=session,
            desktop=bool(notify_cfg.get("desktop", True)),
            open_browser=bool(notify_cfg.get("open_browser", True))
            and index == len(new_replies) - 1,
            play_sound=bool(notify_cfg.get("play_sound", True)),
            ticket_detail_url_template=detail_url_template,
        )
    return (
        len(new_replies),
        True,
        TicketCheckRow(ticket_id, ticket_status, reply_status, short_desc),
    )


async def poll_once(
    client,
    detector,
    session,
    config: dict,
) -> int:
    logger = get_logger("poll")
    monitor = config.get("monitor") or {}
    notify_cfg = config.get("notify") or {}
    browser_cfg = config.get("browser") or {}

    status_codes = monitor.get("status_codes") or [0]
    page_size = monitor.get("page_size") or 50
    detail_url_template = browser_cfg.get(
        "ticket_detail_url_template",
        "https://open-console.jd.com/v2/#/support/work/detail?ticketId={ticket_id}",
    )

    await session.ensure_list_page(refresh=True)
    log("轮询", "开始 queryTickets 拉取进行中工单")
    tickets = await client.list_active_tickets(status_codes=status_codes, page_size=page_size)
    removed_tickets = detector.update_tracked_tickets(tickets)
    notify_count = 0
    baseline_ok = True
    check_rows: list[TicketCheckRow] = []

    if removed_tickets:
        removed_ids = [str(t.get("ticketId") or t.get("id") or "?") for t in removed_tickets]
        logger.info(
            "工单离开监控列表 count=%s ticketIds=%s",
            len(removed_tickets),
            removed_ids,
        )
        for ticket in removed_tickets:
            ticket_status = await _resolve_ticket_status(client, ticket)
            count, ok, row = await _process_ticket_replies(
                client,
                detector,
                session,
                ticket,
                notify_cfg,
                detail_url_template,
                ticket_status=ticket_status,
            )
            check_rows.append(row)
            notify_count += count
            baseline_ok = baseline_ok and ok

    for ticket in tickets:
        ticket_status = _ticket_status_label(ticket)
        count, ok, row = await _process_ticket_replies(
            client,
            detector,
            session,
            ticket,
            notify_cfg,
            detail_url_template,
            ticket_status=ticket_status,
        )
        check_rows.append(row)
        notify_count += count
        baseline_ok = baseline_ok and ok

    _print_ticket_check_table(check_rows)

    if not detector.initialized and baseline_ok:
        detector.mark_initialized()
        log_ok("轮询", "首次运行基线完成，后续京东新回复将触发通知")
        logger.info("首次运行基线完成")

    detector.save()
    log("轮询", f"本轮结束 new_notifications={notify_count}")
    return notify_count
