"""Bill Service for LamPyrid.

This service handles bill business logic and orchestrates operations between
the MCP tools and the Firefly III client.
"""

from datetime import datetime, time, timezone
from typing import List

from ..clients.firefly import FireflyClient
from ..models.firefly_models import BillRepeatFrequency, BillStore
from ..models.lampyrid_models import (
    Bill,
    CreateBillRequest,
    GetBillRequest,
    ListBillsRequest,
)


class BillService:
    """Service for reading Firefly III bills, shown as subscriptions in the interface.

    A bill is a recurring payment the user expects; real transactions are matched
    against it. Firefly III only computes the expected and paid dates for a
    requested period, so every call carries a date range: without one the API
    answers HTTP 200 with empty lists and 'Not expected this period' for every
    bill, which reads as "nothing is due" rather than as a missing argument.
    """

    def __init__(self, client: FireflyClient) -> None:
        """Initialize the service with a Firefly III client.

        Args:
            client: The FireflyClient used for API interactions

        """
        self._client = client

    async def list_bills(self, req: ListBillsRequest) -> List[Bill]:
        """List bills with their expected and paid dates over a period.

        Args:
            req: Request containing the period to report on

        Returns:
            List of bills, each with the payments expected and matched in the period.

        """
        bills: List[Bill] = []
        page = 1
        while True:
            bill_array = await self._client.get_bills(
                page=page, start_date=req.start_date, end_date=req.end_date
            )
            bills.extend(Bill.from_bill_read(read) for read in bill_array.data)
            pagination = bill_array.meta.pagination if bill_array.meta else None
            total_pages = pagination.total_pages if pagination else None
            if not bill_array.data or not total_pages or page >= total_pages:
                break
            page += 1
        return bills

    async def get_bill(self, req: GetBillRequest) -> Bill:
        """Get a single bill with its expected and paid dates over a period.

        Args:
            req: Request containing the bill ID and the period to report on

        Returns:
            The bill, with the payments expected and matched in the period.

        """
        bill_single = await self._client.get_bill(
            req.bill_id, start_date=req.start_date, end_date=req.end_date
        )
        return Bill.from_bill_read(bill_single.data)

    async def create_bill(self, req: CreateBillRequest) -> Bill:
        """Create a bill so future payments can be matched against it.

        Args:
            req: Request describing the recurring payment

        Returns:
            The created bill.

        """
        bill_store = BillStore(
            name=req.name,
            amount_min=str(req.amount_min),
            amount_max=str(req.amount_max),
            date=datetime.combine(req.date, time.min, tzinfo=timezone.utc),
            repeat_freq=BillRepeatFrequency(req.repeat_freq),
            skip=req.skip,
            currency_code=req.currency_code,
            end_date=(
                datetime.combine(req.end_date, time.min, tzinfo=timezone.utc)
                if req.end_date
                else None
            ),
            active=req.active,
            notes=req.notes,
        )
        bill_single = await self._client.create_bill(bill_store)
        return Bill.from_bill_read(bill_single.data)
