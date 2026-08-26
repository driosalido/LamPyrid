"""Bill MCP Tools.

This module provides MCP tools for Firefly III bills -- recurring payments the
user expects, shown as subscriptions in the web interface.
"""

from typing import List

from fastmcp import FastMCP

from ..clients.firefly import FireflyClient
from ..models.lampyrid_models import Bill, CreateBillRequest, GetBillRequest, ListBillsRequest
from ..services.bills import BillService
from ._annotations import mutating_annotations, readonly_annotations


def create_bills_server(client: FireflyClient) -> FastMCP:
    """Create a standalone FastMCP server for bill tools.

    Args:
        client: The FireflyClient instance for API interactions

    Returns:
        FastMCP server instance with bill tools registered

    """
    bill_service = BillService(client)

    bills_mcp = FastMCP('bills')

    @bills_mcp.tool(
        tags={'bills'},
        annotations=readonly_annotations('List Bills'),
    )
    async def list_bills(req: ListBillsRequest) -> List[Bill]:
        """List recurring payments and, for a period, which are paid and which are not.

        A bill -- a subscription in the interface -- is a payment the user expects:
        rent, a mortgage, insurance, utilities. It creates no transactions of its
        own; real transactions are matched against it. That is what makes "what is
        still unpaid this month" answerable.

        Each bill reports the dates a payment is expected in the period, the
        payments actually matched with their amounts, and how overdue or upcoming
        the next one is.

        The period is required: Firefly III computes those dates only for a
        requested range, and answers with empty lists when none is given.
        """
        return await bill_service.list_bills(req)

    @bills_mcp.tool(
        tags={'bills'},
        annotations=readonly_annotations('Get Bill'),
    )
    async def get_bill(req: GetBillRequest) -> Bill:
        """Get a single recurring payment and its status over a period."""
        return await bill_service.get_bill(req)

    @bills_mcp.tool(
        tags={'bills', 'create'},
        annotations=mutating_annotations('Create Bill'),
    )
    async def create_bill(req: CreateBillRequest) -> Bill:
        """Create a recurring payment so future transactions are matched against it.

        Give an amount range rather than an exact figure: a utility bill is never
        the same twice, and a range that is too narrow stops matching. Existing
        transactions are linked by Firefly III's own matching, or explicitly with a
        rule using the link_to_bill action.

        The bill returned here reports no expected or paid dates and says 'Not
        expected this period': those are computed for a requested period, and
        creating one requests none. Call list_bills or get_bill with a date range
        to see the schedule.
        """
        return await bill_service.create_bill(req)

    return bills_mcp
