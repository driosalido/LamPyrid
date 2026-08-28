"""Unit tests for InsightService."""

from datetime import date
from unittest.mock import AsyncMock

import pytest

from lampyrid.models.firefly_models import InsightGroup, InsightTotal
from lampyrid.models.lampyrid_models import (
    GetExpenseInsightRequest,
    GetIncomeInsightRequest,
)
from lampyrid.services.insights import InsightService


def _group(name: str, amount: float, entry_id: str = '9') -> InsightGroup:
    """One grouped insight entry, shaped as Firefly III returns it."""
    return InsightGroup.model_validate(
        [
            {
                'id': entry_id,
                'name': name,
                'difference': f'-{amount}',
                'difference_float': -amount,
                'currency_code': 'EUR',
            }
        ]
    )


def _total(amount: float) -> InsightTotal:
    """One ungrouped insight total, shaped as Firefly III returns it."""
    return InsightTotal.model_validate(
        [
            {
                'difference': f'-{amount}',
                'difference_float': -amount,
                'currency_code': 'EUR',
            }
        ]
    )


def _total_multi(*pairs: tuple[float, str]) -> InsightTotal:
    """Build an ungrouped total split per currency, as Firefly III returns it.

    /insight/{kind}/no-category answers one row per currency, unconverted --
    unlike /total and /category, which Firefly III converts to the primary
    currency first.
    """
    return InsightTotal.model_validate(
        [
            {
                'difference': f'-{amount}',
                'difference_float': -amount,
                'currency_code': code,
            }
            for amount, code in pairs
        ]
    )


@pytest.mark.unit
class TestInsightServiceByCategory:
    """Category grouping is what the classification work is verified against."""

    @pytest.mark.asyncio
    async def test_expense_insight_groups_by_category(self):
        """Expenses can be grouped by category, not only by account or budget."""
        client = AsyncMock()
        client.get_expense_by_category.return_value = _group('Alimentación', 3009.14)

        result = await InsightService(client).get_expense_insight(
            GetExpenseInsightRequest(
                start_date=date(2026, 5, 28),
                end_date=date(2026, 8, 27),
                group_by='category',
            )
        )

        client.get_expense_by_category.assert_awaited_once()
        assert [(e.name, e.amount) for e in result.entries] == [('Alimentación', 3009.14)]

    @pytest.mark.asyncio
    async def test_expense_insight_reports_what_has_no_category(self):
        """The uncategorised expense total is a first-class question."""
        client = AsyncMock()
        client.get_expense_no_category.return_value = _total(5032.21)

        result = await InsightService(client).get_expense_insight(
            GetExpenseInsightRequest(
                start_date=date(2026, 5, 28),
                end_date=date(2026, 8, 27),
                group_by='no_category',
            )
        )

        client.get_expense_no_category.assert_awaited_once()
        assert result.total_expenses == 5032.21

    @pytest.mark.asyncio
    async def test_income_insight_groups_by_category(self):
        """Income can be grouped by category too."""
        client = AsyncMock()
        client.get_income_by_category.return_value = _group('Facturación', 26400.0)

        result = await InsightService(client).get_income_insight(
            GetIncomeInsightRequest(
                start_date=date(2026, 5, 28),
                end_date=date(2026, 8, 27),
                group_by='category',
            )
        )

        client.get_income_by_category.assert_awaited_once()
        assert [(e.name, e.amount) for e in result.entries] == [('Facturación', 26400.0)]

    @pytest.mark.asyncio
    async def test_income_insight_reports_what_has_no_category(self):
        """And the uncategorised income total."""
        client = AsyncMock()
        client.get_income_no_category.return_value = _total(20545.33)

        result = await InsightService(client).get_income_insight(
            GetIncomeInsightRequest(
                start_date=date(2026, 5, 28),
                end_date=date(2026, 8, 27),
                group_by='no_category',
            )
        )

        client.get_income_no_category.assert_awaited_once()
        assert result.total_income == 20545.33


@pytest.mark.unit
class TestInsightServiceMultipleCurrencies:
    """Amounts in different currencies must never be added together."""

    @pytest.mark.asyncio
    async def test_no_single_total_when_currencies_differ(self):
        """A scalar total across currencies would be a number that means nothing.

        Adding 0.91 USD to 250 EUR and labelling the result with whichever
        currency happened to come first produces a plausible-looking figure that
        is simply wrong, so no scalar is offered at all.
        """
        client = AsyncMock()
        client.get_income_no_category.return_value = _total_multi((0.91, 'USD'), (250.0, 'EUR'))
        service = InsightService(client)

        result = await service.get_income_insight(
            GetIncomeInsightRequest(
                start_date=date(2026, 5, 1),
                end_date=date(2026, 8, 31),
                group_by='no_category',
            )
        )

        assert result.total_income is None
        assert result.currency_code is None
        assert {(t.currency_code, t.amount) for t in result.totals_by_currency} == {
            ('USD', 0.91),
            ('EUR', 250.0),
        }

    @pytest.mark.asyncio
    async def test_single_currency_still_reports_a_total(self):
        """The common case is unchanged: one currency, one total."""
        client = AsyncMock()
        client.get_income_no_category.return_value = _total_multi((250.0, 'EUR'))
        service = InsightService(client)

        result = await service.get_income_insight(
            GetIncomeInsightRequest(
                start_date=date(2026, 5, 1),
                end_date=date(2026, 8, 31),
                group_by='no_category',
            )
        )

        assert result.total_income == 250.0
        assert result.currency_code == 'EUR'
        assert [(t.currency_code, t.amount) for t in result.totals_by_currency] == [('EUR', 250.0)]

    @pytest.mark.asyncio
    async def test_expense_totals_are_summed_per_currency(self):
        """Several entries in the same currency still add up, per currency."""
        client = AsyncMock()
        client.get_expense_no_category.return_value = _total_multi(
            (10.0, 'EUR'), (5.0, 'EUR'), (7.0, 'USD')
        )
        service = InsightService(client)

        result = await service.get_expense_insight(
            GetExpenseInsightRequest(
                start_date=date(2026, 5, 1),
                end_date=date(2026, 8, 31),
                group_by='no_category',
            )
        )

        assert result.total_expenses is None
        assert {(t.currency_code, t.amount) for t in result.totals_by_currency} == {
            ('EUR', 15.0),
            ('USD', 7.0),
        }
