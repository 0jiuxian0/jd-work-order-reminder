from __future__ import annotations

import time
from typing import Any

from playwright.async_api import Browser, BrowserContext, Page, Response, async_playwright

from src.config import BROWSER_STATE_PATH, ensure_storage_dir
from src.logger import console_print, get_logger, log, log_fail, log_ok

DSM_BASE = "https://sff.jd.com/api?v=1.0&appId=TVR7OH1V5QN3BI4M09IM"
API_QUERY_TICKETS = "dsm.jdo.ticket.TicketQueryService.queryTickets"
API_GET_COMMENTS = "dsm.jdo.ticket.TicketQueryService.getTicketCommentsAndFlowAppend"
LIST_PAGE_MARKER = "support/work/list"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0"
)

_DSM_XHR_JS = """
async ({ url, body, dsmEid }) => {
  return await new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url, true);
    xhr.withCredentials = true;

    const headers = {
      accept: "application/json, text/plain, */*",
      "content-type": "application/json;charset=UTF-8",
      "dsm-lang": "zh_CN",
      "dsm-platform": "pc",
      origin: "https://open-console.jd.com",
      referer: "https://open-console.jd.com/v2/",
      "x-referer-page": "https://open-console.jd.com/v2/",
      "x-requested-with": "XMLHttpRequest",
      "x-rp-client": "h5_1.0.0",
    };
    if (dsmEid) {
      headers["dsm-eid"] = dsmEid;
    }

    for (const [key, value] of Object.entries(headers)) {
      xhr.setRequestHeader(key, value);
    }

    xhr.onload = () => {
      try {
        resolve(JSON.parse(xhr.responseText));
      } catch (error) {
        resolve({
          code: xhr.status,
          msg: xhr.responseText.slice(0, 200),
          data: null,
        });
      }
    };
    xhr.onerror = () => reject(new Error("XHR request failed"));
    xhr.send(JSON.stringify(body));
  });
}
"""


class JDBrowserSession:
    def __init__(
        self,
        console_url: str,
        ticket_detail_url_template: str,
        login_url: str,
        headless: bool = True,
        login_timeout_seconds: int = 300,
    ) -> None:
        self.console_url = console_url
        self.ticket_detail_url_template = ticket_detail_url_template
        self.login_url = login_url
        self.headless = headless
        self.login_timeout_seconds = login_timeout_seconds
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        self._console_ready = False
        self._dsm_eid = ""
        self._running_headless = headless

    @property
    def page(self) -> Page:
        if self._page is None:
            raise RuntimeError("浏览器会话未启动")
        return self._page

    async def __aenter__(self) -> JDBrowserSession:
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def start(self) -> None:
        ensure_storage_dir()
        self._playwright = await async_playwright().start()
        await self._open_browser(self.headless)

        if await self._try_console_ready():
            return

        if self.headless:
            console_print("登录态无效，正在打开浏览器窗口…")
            await self._open_browser(headless=False)

        console_print(
            f"请在浏览器中完成京东登录（扫码或账号登录），最多等待 {self.login_timeout_seconds} 秒。"
        )
        console_print("登录成功后脚本会自动继续，请勿关闭浏览器窗口。")
        await self.page.goto(self.login_url, wait_until="domcontentloaded")

        if not await self._wait_until_logged_in():
            raise RuntimeError(
                f"登录超时（{self.login_timeout_seconds} 秒）。请重新运行 run.bat 并完成登录。"
            )

        await self.save_state()

    async def _open_browser(self, headless: bool) -> None:
        self._running_headless = headless
        if self._context is not None:
            await self._context.close()
            self._context = None
            self._page = None
        if self._browser is not None:
            await self._browser.close()
            self._browser = None

        self._browser = await self._playwright.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context_kwargs: dict[str, Any] = {
            "viewport": {"width": 1280, "height": 800},
            "locale": "zh-CN",
            "user_agent": USER_AGENT,
        }
        if BROWSER_STATE_PATH.exists():
            context_kwargs["storage_state"] = str(BROWSER_STATE_PATH)

        self._context = await self._browser.new_context(**context_kwargs)
        self._page = await self._context.new_page()

    async def close(self) -> None:
        if self._context is not None:
            await self.save_state()
            await self._context.close()
            self._context = None
            self._page = None
        if self._browser is not None:
            await self._browser.close()
            self._browser = None
        if self._playwright is not None:
            await self._playwright.stop()
            self._playwright = None

    async def save_state(self) -> None:
        if self._context is None:
            return
        ensure_storage_dir()
        await self._context.storage_state(path=str(BROWSER_STATE_PATH))

    async def _try_console_ready(self) -> bool:
        try:
            await self._ensure_console_ready()
            return True
        except SessionExpiredError:
            self._console_ready = False
            return False
        except Exception:
            self._console_ready = False
            return False

    async def _wait_until_logged_in(self) -> bool:
        page = self.page
        logger = get_logger("browser")
        deadline = time.monotonic() + self.login_timeout_seconds
        last_prompt = 0.0

        while time.monotonic() < deadline:
            if await self._is_on_login_page(page):
                now = time.monotonic()
                if now - last_prompt >= 10:
                    remaining = int(deadline - now)
                    console_print(f"检测到登录页，请扫码或输入账号登录…（剩余约 {remaining} 秒）")
                    last_prompt = now
                await page.wait_for_timeout(2000)
                continue

            try:
                payload = await self._fetch_query_tickets_response()
                self._validate_dsm_payload(payload, API_QUERY_TICKETS)
                self._dsm_eid = await self._read_dsm_eid()
                self._console_ready = True
                logger.info("登录成功，工单列表已就绪")
                console_print("登录成功，工单列表已就绪")
                return True
            except SessionExpiredError:
                now = time.monotonic()
                if now - last_prompt >= 10:
                    remaining = int(deadline - now)
                    console_print(f"仍在等待登录生效…（剩余约 {remaining} 秒）")
                    last_prompt = now
                await page.wait_for_timeout(3000)
            except Exception:
                await page.wait_for_timeout(3000)

        return False

    @staticmethod
    def _is_on_list_page(url: str) -> bool:
        return LIST_PAGE_MARKER in url

    async def ensure_list_page(self, refresh: bool = False) -> None:
        logger = get_logger("browser")
        page = self.page
        if not self._is_on_list_page(page.url):
            log("浏览器", f"不在工单列表页，跳转 list current_url={page.url}")
            logger.info("不在工单列表页 current_url=%s，跳转 list", page.url)
            await page.goto(self.console_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(1500)
        elif refresh:
            logger.debug("刷新工单列表页 current_url=%s", page.url)
            await page.reload(wait_until="domcontentloaded")
            await page.wait_for_timeout(1500)

    async def _fetch_query_tickets_response(self) -> dict[str, Any]:
        await self.ensure_list_page(refresh=False)
        page = self.page
        async with page.expect_response(
            lambda response: self._is_dsm_response(response, API_QUERY_TICKETS),
            timeout=30000,
        ) as response_info:
            if self._is_on_list_page(page.url):
                await page.reload(wait_until="domcontentloaded")
            else:
                await page.goto(self.console_url, wait_until="domcontentloaded")

        response = await response_info.value
        return await self._parse_response_json(response)

    async def _ensure_console_ready(self) -> None:
        if self._console_ready:
            await self.ensure_list_page(refresh=False)
            return

        logger = get_logger("browser")
        console_print("等待工单列表加载…")
        logger.info("等待工单列表加载…")
        try:
            payload = await self._fetch_query_tickets_response()
            self._validate_dsm_payload(payload, API_QUERY_TICKETS)
        except SessionExpiredError:
            raise
        except Exception as exc:
            if await self._is_on_login_page(self.page):
                raise SessionExpiredError("登录已过期，请重新登录") from exc
            raise RuntimeError(
                "工单列表加载失败，可能缺少 h5st 签名或页面尚未就绪，请稍后重试"
            ) from exc

        self._dsm_eid = await self._read_dsm_eid()
        self._console_ready = True
        await self.ensure_list_page(refresh=False)
        console_print("工单列表已就绪")
        logger.info("工单列表已就绪 current_url=%s", self.page.url)

    async def _is_on_login_page(self, page: Page) -> bool:
        url = page.url.lower()
        if "passport.jd.com" in url and "login" in url:
            return True
        if "passport.jd.com" in url:
            return True
        if "login" in url and "open-console.jd.com" not in url:
            return True

        try:
            title = (await page.title()).lower()
            if "登录" in title and "开放平台" not in title:
                return True
        except Exception:
            pass

        return False

    async def _read_dsm_eid(self) -> str:
        if self._context is None:
            return ""

        for domain in ("https://open-console.jd.com", "https://sff.jd.com", "https://jd.com"):
            for cookie in await self._context.cookies(domain):
                if cookie["name"] in {"3AB9D23F7A4B3CSS", "3AB9D23F7A4B3C9B"}:
                    return cookie["value"]

        return await self.page.evaluate(
            """
            () => {
              const match = document.cookie.match(/3AB9D23F7A4B3CSS=([^;]+)/);
              return match ? match[1] : "";
            }
            """
        )

    async def read_jd_pin(self) -> str:
        if self._context is None:
            return ""

        for domain in (
            "https://jd.com",
            "https://open-console.jd.com",
            "https://passport.jd.com",
        ):
            for cookie in await self._context.cookies(domain):
                if cookie["name"] in {"pin", "_pst"}:
                    value = str(cookie.get("value") or "").strip()
                    if value:
                        return value

        try:
            pin = await self.page.evaluate(
                """
                () => {
                  const match = document.cookie.match(/(?:^|;\\s*)pin=([^;]+)/);
                  return match ? decodeURIComponent(match[1]) : "";
                }
                """
            )
            return str(pin or "").strip()
        except Exception:
            return ""

    def _build_body(self, request_payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "request": request_payload,
            "dsmSession": {"xgTicketSource": 7},
            "accessContext": {"source": "web"},
        }

    @staticmethod
    def _is_dsm_response(response: Response, api: str) -> bool:
        return (
            response.request.method == "POST"
            and api in response.url
            and response.status == 200
        )

    @staticmethod
    async def _parse_response_json(response: Response) -> dict[str, Any]:
        payload = await response.json()
        if not isinstance(payload, dict):
            raise RuntimeError(f"DSM 响应异常: {payload!r}")
        return payload

    @staticmethod
    def _validate_dsm_payload(payload: dict[str, Any], api: str) -> None:
        code = payload.get("code")
        if code in (200, "200", 0, "0"):
            return

        msg = str(payload.get("msg") or payload.get("message") or "未知错误")
        login_markers = ("登录", "login", "未授权", "token", "未登录", "LoginPin")
        if any(keyword.lower() in msg.lower() for keyword in login_markers):
            raise SessionExpiredError(msg)
        raise RuntimeError(f"DSM 调用失败 [{api}]: {msg}")

    async def _capture_api_response(self, api: str, trigger) -> dict[str, Any]:
        page = self.page
        async with page.expect_response(
            lambda response: self._is_dsm_response(response, api),
            timeout=60000,
        ) as response_info:
            await trigger()

        response = await response_info.value
        payload = await self._parse_response_json(response)
        self._validate_dsm_payload(payload, api)
        return payload

    async def _reload_list_page(self) -> None:
        await self.ensure_list_page(refresh=True)

    async def dsm_post(self, api: str, request_payload: dict[str, Any]) -> dict[str, Any]:
        if not self._console_ready:
            await self._ensure_console_ready()

        await self.ensure_list_page(refresh=False)
        url = f"{DSM_BASE}&api={api}"
        body = self._build_body(request_payload)

        if not self._dsm_eid:
            self._dsm_eid = await self._read_dsm_eid()

        result = await self.page.evaluate(
            _DSM_XHR_JS,
            {"url": url, "body": body, "dsmEid": self._dsm_eid},
        )

        if not isinstance(result, dict):
            raise RuntimeError(f"DSM 响应异常: {result!r}")

        code = result.get("code")
        if code in (200, "200", 0, "0"):
            return result

        msg = str(result.get("msg") or result.get("message") or "未知错误")
        login_markers = ("登录", "login", "未授权", "token", "未登录", "LoginPin")
        if any(keyword.lower() in msg.lower() for keyword in login_markers):
            raise SessionExpiredError(msg)

        if api == API_QUERY_TICKETS:
            return await self._capture_api_response(api, self._reload_list_page)

        raise RuntimeError(f"DSM 调用失败 [{api}]: {msg}")

    async def fetch_comments(self, ticket_id: int | str) -> dict[str, Any]:
        logger = get_logger("browser")
        if not self._console_ready:
            await self._ensure_console_ready()

        await self.ensure_list_page(refresh=False)
        log("浏览器", f"拉取评论 ticketId={ticket_id}（列表页 XHR）")
        logger.info("拉取评论 ticketId=%s（列表页 XHR）", ticket_id)
        payload = await self.dsm_post(API_GET_COMMENTS, {"ticketId": int(ticket_id)})
        comment_count = len(payload.get("data") or [])
        log_ok("浏览器", f"评论拉取完成 ticketId={ticket_id}")
        logger.info("评论拉取完成 ticketId=%s count=%s", ticket_id, comment_count)
        return payload

    async def open_ticket_foreground(self, ticket_id: int | str) -> None:
        logger = get_logger("browser")
        detail_url = self.ticket_detail_url_template.format(ticket_id=ticket_id)
        if not self._console_ready:
            await self._ensure_console_ready()

        page = self.page
        log("浏览器", f"打开工单详情 ticketId={ticket_id}")
        logger.info("打开工单详情 ticketId=%s url=%s", ticket_id, detail_url)
        await page.bring_to_front()
        await page.goto(detail_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        logger.info("工单详情已打开 ticketId=%s current_url=%s", ticket_id, page.url)
        await self.ensure_list_page(refresh=False)
        if not self._is_on_list_page(page.url):
            log_fail("浏览器", f"详情页跳转异常 ticketId={ticket_id} url={page.url}")
            logger.warning("详情页跳转异常，强制回到列表 ticketId=%s url=%s", ticket_id, page.url)
            await page.goto(self.console_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(1500)
        log_ok("浏览器", f"已回到工单列表 ticketId={ticket_id}")
        logger.info("已回到工单列表 current_url=%s", page.url)

    async def verify_session(self) -> bool:
        return self._console_ready or await self._try_console_ready()


class SessionExpiredError(RuntimeError):
    pass
