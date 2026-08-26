"""Unit tests for BillService."""

from datetime import date, datetime, timezone
from unittest.mock import AsyncMock

import pytest

from lampyrid.models.firefly_models import (
    BillArray,
    BillProperties,
    BillRead,
    BillRepeatFrequency,
    BillSingle,
    Meta,
    ObjectLink,
    PageLink,
    Pagination,
    PaidDate,
)
from lampyrid.models.lampyrid_models import GetBillRequest, ListBillsRequest
from lampyrid.services.bills import BillService


def _make_bill_read(bill_id: str, name: str, **overrides) -> BillRead:
    attrs = {
        'name': name,
        'amount_min': '640',
        'amount_max': '660',
        'amount_avg': '650.00',
        'date': datetime(2026, 1, 5, tzinfo=timezone.utc),
        'repeat_freq': BillRepeatFrequency.monthly,
        'currency_code': 'EUR',
        'active': True,
        'next_expected_match_diff': 'Expected 3 weeks ago',
        'paid_dates': [],
        'pay_dates': [],
    }
    attrs.update(overrides)
    return BillRead(
        type='bills',
        id=bill_id,
        attributes=BillProperties(**attrs),
        links=ObjectLink(),
    )


def _bill_array(*reads, total_pages: int = 1, current_page: int = 1) -> BillArray:
    return BillArray(
        data=list(reads),
        meta=Meta(
            pagination=Pagination(
                total=len(reads),
                count=len(reads),
                per_page=50,
                current_page=current_page,
                total_pages=total_pages,
            )
        ),
        links=PageLink(
            self='http://example.com',
            first='http://example.com',
            last='http://example.com',
        ),
    )


class TestBillService:
    """A bill is a recurring payment you expect, matched against real transactions."""

    @pytest.fixture
    def mock_client(self):
        """Create a mock FireflyClient."""
        return AsyncMock()

    @pytest.fixture
    def service(self, mock_client):
        """Create a BillService with mocked client."""
        return BillService(mock_client)

    @pytest.mark.asyncio
    async def test_list_bills_always_sends_the_date_range(self, service, mock_client):
        """Firefly III only computes due and paid dates inside a requested range.

        Called without one it answers HTTP 200 with empty paid_dates, empty
        pay_dates and "Not expected this period" for every bill, so the range
        must always reach the API.
        """
        mock_client.get_bills.return_value = _bill_array(_make_bill_read('1', 'Mortgage'))

        req = ListBillsRequest(start_date=date(2026, 8, 1), end_date=date(2026, 8, 31))
        await service.list_bills(req)

        mock_client.get_bills.assert_awaited_once_with(
            page=1, start_date=date(2026, 8, 1), end_date=date(2026, 8, 31)
        )

    @pytest.mark.asyncio
    async def test_list_bills_reports_what_is_due_and_what_is_paid(self, service, mock_client):
        """The point of a bill is which payments landed and which are still pending."""
        mock_client.get_bills.return_value = _bill_array(
            _make_bill_read(
                '1',
                'Mortgage',
                paid_dates=[
                    PaidDate(
                        date=datetime(2026, 8, 5, tzinfo=timezone.utc),
                        amount='648.20',
                        transaction_group_id='512',
                    )
                ],
                pay_dates=[datetime(2026, 8, 5, tzinfo=timezone.utc)],
            )
        )

        req = ListBillsRequest(start_date=date(2026, 8, 1), end_date=date(2026, 8, 31))
        bills = await service.list_bills(req)

        assert len(bills) == 1
        bill = bills[0]
        assert bill.id == '1'
        assert bill.name == 'Mortgage'
        assert bill.amount_min == 640.0
        assert bill.amount_max == 660.0
        assert bill.amount_avg == 650.0
        assert bill.repeat_freq == 'monthly'
        assert len(bill.paid) == 1
        assert bill.paid[0].paid_on == date(2026, 8, 5)
        assert bill.paid[0].amount == 648.20
        assert bill.paid[0].transaction_group_id == '512'
        assert bill.expected_dates == [date(2026, 8, 5)]
        assert bill.next_expected_match_diff == 'Expected 3 weeks ago'

    @pytest.mark.asyncio
    async def test_list_bills_follows_pagination(self, service, mock_client):
        """More bills than fit on one page must all be returned."""
        mock_client.get_bills.side_effect = [
            _bill_array(_make_bill_read('1', 'Mortgage'), total_pages=2, current_page=1),
            _bill_array(_make_bill_read('2', 'Insurance'), total_pages=2, current_page=2),
        ]

        req = ListBillsRequest(start_date=date(2026, 8, 1), end_date=date(2026, 8, 31))
        bills = await service.list_bills(req)

        assert [b.name for b in bills] == ['Mortgage', 'Insurance']

    @pytest.mark.asyncio
    async def test_get_bill_sends_the_date_range(self, service, mock_client):
        """A single bill needs the range for the same reason the listing does."""
        mock_client.get_bill.return_value = BillSingle(data=_make_bill_read('4', 'Insurance'))

        req = GetBillRequest(bill_id='4', start_date=date(2026, 8, 1), end_date=date(2026, 8, 31))
        bill = await service.get_bill(req)

        assert bill.id == '4'
        mock_client.get_bill.assert_awaited_once_with(
            '4', start_date=date(2026, 8, 1), end_date=date(2026, 8, 31)
        )
