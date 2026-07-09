from __future__ import annotations

from typing import Any

from src.browser import JDBrowserSession

API_QUERY_TICKETS = "dsm.jdo.ticket.TicketQueryService.queryTickets"
API_GET_TICKET = "dsm.jdo.ticket.TicketQueryService.getTicket"
API_GET_COMMENTS = "dsm.jdo.ticket.TicketQueryService.getTicketCommentsAndFlowAppend"


class JDTicketClient:
    def __init__(self, session: JDBrowserSession) -> None:
        self.session = session

    async def query_tickets(
        self,
        index: int = 1,
        page_size: int = 50,
        status: list[int] | None = None,
    ) -> dict[str, Any]:
        payload = {
            "index": index,
            "pageSize": page_size,
            "status": status if status is not None else [],
            "processId": None,
            "keyDesc": None,
        }
        return await self.session.dsm_post(API_QUERY_TICKETS, payload)

    async def list_active_tickets(
        self,
        status_codes: list[int] | None = None,
        page_size: int = 50,
    ) -> list[dict[str, Any]]:
        status_codes = status_codes or [0]
        active: list[dict[str, Any]] = []
        index = 1
        total_count = 0

        while True:
            result = await self.query_tickets(index=index, page_size=page_size, status=[])
            data = result.get("data") or {}
            page_list = data.get("pageList") or []
            if index == 1:
                total_count = int(data.get("totalCount") or 0)

            if not page_list:
                break

            for ticket in page_list:
                if ticket.get("status") in status_codes:
                    active.append(ticket)

            if index * page_size >= total_count:
                break
            index += 1

        return active

    async def get_ticket(self, ticket_id: int | str) -> dict[str, Any]:
        return await self.session.dsm_post(API_GET_TICKET, {"ticketId": int(ticket_id)})

    async def get_comments(self, ticket_id: int | str) -> list[dict[str, Any]]:
        result = await self.session.fetch_comments(ticket_id)
        data = result.get("data")
        if isinstance(data, list):
            return data
        return []
