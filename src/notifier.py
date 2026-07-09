from __future__ import annotations

import subprocess
import traceback
import winsound
from typing import TYPE_CHECKING

from src.detector import NewReply
from src.logger import get_logger, log, log_fail, log_ok
from src.utils import reviewer_label

if TYPE_CHECKING:
    from src.browser import JDBrowserSession


def _try_winotify(title: str, message: str) -> bool:
    logger = get_logger("notify")
    logger.info("尝试 winotify title=%r", title)
    try:
        from winotify import Notification

        toast = Notification(
            app_id="Microsoft.Windows.Shell.RunDialog",
            title=title,
            msg=message,
            duration="long",
        )
        toast.show()
        logger.info("winotify toast.show() 已调用")
        return True
    except Exception as exc:
        logger.error("winotify 异常 %s: %s", type(exc).__name__, exc)
        logger.debug(traceback.format_exc())
        return False


def _try_powershell_toast(title: str, message: str) -> bool:
    logger = get_logger("notify")
    logger.info("尝试 PowerShell Toast title=%r", title)
    safe_title = title.replace("'", "''")
    safe_message = message.replace("'", "''")
    script = f"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$template = @"
<toast activationType="foreground">
  <visual>
    <binding template="ToastGeneric">
      <text>{safe_title}</text>
      <text>{safe_message}</text>
    </binding>
  </visual>
  <audio src="ms-winsoundevent:Notification.Default"/>
</toast>
"@
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml($template)
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("Microsoft.Windows.Shell.RunDialog").Show($toast)
"""
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
            check=False,
            capture_output=True,
            text=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        logger.info(
            "PowerShell Toast exit_code=%s stdout=%r stderr=%r",
            result.returncode,
            result.stdout.strip(),
            result.stderr.strip(),
        )
        return result.returncode == 0
    except Exception as exc:
        logger.error("PowerShell Toast 异常 %s: %s", type(exc).__name__, exc)
        logger.debug(traceback.format_exc())
        return False


def _show_desktop_notification(title: str, message: str) -> None:
    logger = get_logger("notify")
    if _try_winotify(title, message):
        return
    if _try_powershell_toast(title, message):
        return
    logger.error("desktop 通知未成功 title=%r message=%r", title, message)


def _try_play_sound() -> None:
    logger = get_logger("notify")
    logger.info("尝试 winsound.MessageBeep")
    try:
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        logger.info("winsound.MessageBeep 已调用")
    except Exception as exc:
        logger.error("winsound 异常 %s: %s", type(exc).__name__, exc)
        logger.debug(traceback.format_exc())


async def notify_new_reply(
    reply: NewReply,
    *,
    session: JDBrowserSession | None = None,
    desktop: bool = True,
    open_browser: bool = True,
    play_sound: bool = True,
    ticket_detail_url_template: str,
) -> None:
    logger = get_logger("notify")
    title = f"京东工单新回复 #{reply.ticket_id}"
    reviewer = reviewer_label(reply.reviewer)
    body = reply.summary or "(无文本内容)"
    message = f"回复人：{reviewer} | {body}"

    logger.info(
        "新回复 ticketId=%s reviewer=%s time=%s content=%r",
        reply.ticket_id,
        reply.reviewer,
        reply.create_time,
        body,
    )
    log("通知", f"新回复 ticketId={reply.ticket_id} reviewer={reviewer}")

    if desktop:
        _show_desktop_notification(title, message)
        log_ok("通知", f"桌面通知已发送 ticketId={reply.ticket_id}")
    else:
        logger.info("desktop 通知已关闭")

    if play_sound:
        _try_play_sound()
    else:
        logger.info("提示音已关闭")

    if open_browser:
        if session is not None:
            try:
                await session.open_ticket_foreground(reply.ticket_id)
            except Exception as exc:
                log_fail(
                    "通知",
                    f"打开工单详情失败 ticketId={reply.ticket_id}: {type(exc).__name__}: {exc}",
                )
                logger.error(
                    "打开工单详情失败 ticketId=%s %s: %s",
                    reply.ticket_id,
                    type(exc).__name__,
                    exc,
                )
                logger.debug(traceback.format_exc())
        else:
            import webbrowser

            url = ticket_detail_url_template.format(ticket_id=reply.ticket_id)
            logger.info("webbrowser.open url=%s", url)
            try:
                opened = webbrowser.open(url)
                logger.info("webbrowser.open 返回 %r", opened)
            except Exception as exc:
                logger.error("webbrowser.open 异常 %s: %s", type(exc).__name__, exc)
                logger.debug(traceback.format_exc())
    else:
        logger.info("open_browser 已关闭")
