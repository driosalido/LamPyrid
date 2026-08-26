"""Unit tests for PiggyBankService."""

from unittest.mock import AsyncMock

import pytest

from lampyrid.models.firefly_models import (
    Meta,
    ObjectLink,
    PageLink,
    Pagination,
    PiggyBankAccountRead,
    PiggyBankArray,
    PiggyBankProperties,
    PiggyBankRead,
    PiggyBankSingle,
)
from lampyrid.models.lampyrid_models import GetPiggyBankRequest
from lampyrid.services.piggy_banks import PiggyBankService


def _make_piggy_read(piggy_id: str, name: str, **overrides) -> PiggyBankRead:
    attrs = {
        'name': name,
        'target_amount': '3000',
        'current_amount': '250.00',
        'percentage': 8,
        'left_to_save': '2750',
        'save_per_month': '550.00',
        'currency_code': 'EUR',
        'active': True,
        'accounts': [PiggyBankAccountRead(name='Test Checking', current_amount='250.00')],
    }
    attrs.update(overrides)
    return PiggyBankRead(
        type='piggy_banks',
        id=piggy_id,
        attributes=PiggyBankProperties(**attrs),
        links=ObjectLink(),
    )


def _piggy_array(*reads, total_pages: int = 1, current_page: int = 1) -> PiggyBankArray:
    return PiggyBankArray(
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


class TestPiggyBankService:
    """A piggy bank earmarks part of an account balance for a goal."""

    @pytest.fixture
    def mock_client(self):
        """Create a mock FireflyClient."""
        return AsyncMock()

    @pytest.fixture
    def service(self, mock_client):
        """Create a PiggyBankService with mocked client."""
        return PiggyBankService(mock_client)

    @pytest.mark.asyncio
    async def test_list_piggy_banks_exposes_the_progress_firefly_computes(
        self, service, mock_client
    ):
        """Firefly III computes percentage, left_to_save and save_per_month; keep them.

        Recomputing them client-side is where a reporting tool starts disagreeing
        with the interface the user is looking at.
        """
        mock_client.get_piggy_banks.return_value = _piggy_array(
            _make_piggy_read('1', 'University fund')
        )

        piggies = await service.list_piggy_banks()

        assert len(piggies) == 1
        p = piggies[0]
        assert p.id == '1'
        assert p.name == 'University fund'
        assert p.target_amount == 3000.0
        assert p.current_amount == 250.0
        assert p.percentage == 8
        assert p.left_to_save == 2750.0
        assert p.save_per_month == 550.0
        assert p.accounts == ['Test Checking']

    @pytest.mark.asyncio
    async def test_list_piggy_banks_follows_pagination(self, service, mock_client):
        """More piggy banks than fit on one page must all be returned."""
        mock_client.get_piggy_banks.side_effect = [
            _piggy_array(_make_piggy_read('1', 'Safety net'), total_pages=2, current_page=1),
            _piggy_array(_make_piggy_read('2', 'University fund'), total_pages=2, current_page=2),
        ]

        piggies = await service.list_piggy_banks()

        assert [p.name for p in piggies] == ['Safety net', 'University fund']

    @pytest.mark.asyncio
    async def test_get_piggy_bank(self, service, mock_client):
        """A single piggy bank is fetched by ID."""
        mock_client.get_piggy_bank.return_value = PiggyBankSingle(
            data=_make_piggy_read('4', 'Safety net')
        )

        piggy = await service.get_piggy_bank(GetPiggyBankRequest(piggy_bank_id='4'))

        assert piggy.id == '4'
        assert piggy.name == 'Safety net'
        mock_client.get_piggy_bank.assert_awaited_once_with('4')
