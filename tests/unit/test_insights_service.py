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
