from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import argparse
import asyncio
import traceback

from src.browser import JDBrowserSession, SessionExpiredError
from src.config import load_config
from src.detector import ReplyDetector
from src.jd_api import JDTicketClient
from src.logger import console_print, get_logger, log, log_fail, log_ok, setup_logging
from src.poll import poll_once


async def run_loop(config: dict, once: bool = False) -> None:
    logger = get_logger("main")
    browser_cfg = config.get("browser") or {}
    poll_interval = int(config.get("poll_interval_seconds") or 60)
    config_pin = str(config.get("jd_pin") or "").strip()
    headless = bool(browser_cfg.get("headless", False))

    async with JDBrowserSession(
        console_url=browser_cfg.get("console_url", "https://open-console.jd.com/v2/#/support/work/list"),
        ticket_detail_url_template=browser_cfg.get(
            "ticket_detail_url_template",
            "https://open-console.jd.com/v2/#/support/work/detail?ticketId={ticket_id}",
        ),
        login_url=browser_cfg.get(
            "login_url",
            "https://passport.jd.com/new/login.aspx?ReturnUrl=https%3A%2F%2Fjos.jd.com%2F",
        ),
        headless=headless,
        login_timeout_seconds=int(browser_cfg.get("login_timeout_seconds") or 300),
    ) as session:
        if not await session.verify_session():
            raise RuntimeError("会话无效，请运行 reset-login.bat 后重新登录")

        jd_pin = config_pin or await session.read_jd_pin()
        if not jd_pin:
            raise RuntimeError("无法读取京东 pin，请确认已在浏览器中登录京东账号")

        headless_desc = "无界面运行" if headless else "显示浏览器窗口"
        pin_source = "配置文件指定" if config_pin else "登录后自动读取"
        log("启动", f"轮询间隔 {poll_interval} 秒（poll_interval_seconds，每隔多久检查工单新回复）")
        log("启动", f"浏览器 {headless_desc}（browser.headless={headless}，false=可见窗口，便于登录）")
        log("启动", f"京东 pin {jd_pin}（jd_pin，{pin_source}，用于区分客服回复与商家回复）")
        logger.info(
            "启动 headless=%s poll_interval=%s jd_pin=%s auto_pin=%s log_file=storage/app.log",
            headless,
            poll_interval,
            jd_pin,
            not bool(config_pin),
        )

        detector = ReplyDetector(jd_pin=jd_pin)
        client = JDTicketClient(session)
        log_ok("启动", f"轮询已启动，间隔 {poll_interval} 秒，按 Ctrl+C 退出")

        while True:
            try:
                await poll_once(client, detector, session, config)
            except SessionExpiredError as exc:
                log_fail("启动", f"登录已过期: {exc}")
                logger.error("登录已过期: %s", exc)
                break
            except Exception as exc:
                log_fail("轮询", f"轮询异常 {type(exc).__name__}: {exc}")
                logger.error("轮询异常 %s: %s", type(exc).__name__, exc)
                logger.debug(traceback.format_exc())

            if once:
                break

            await asyncio.sleep(poll_interval)


def main() -> None:
    setup_logging()
    parser = argparse.ArgumentParser(description="京东开放平台工单回复提醒")
    parser.add_argument("--once", action="store_true", help="只执行一次轮询（用于测试）")
    parser.add_argument("--config", default=None, help="配置文件路径")
    args = parser.parse_args()

    config = load_config()
    if args.config:
        from pathlib import Path

        config = load_config(Path(args.config))

    try:
        asyncio.run(run_loop(config, once=args.once))
    except KeyboardInterrupt:
        console_print("已停止监控")
        sys.exit(0)


if __name__ == "__main__":
    main()
