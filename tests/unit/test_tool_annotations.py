"""Unit tests for MCP tool annotations."""

from unittest.mock import MagicMock

import pytest
from fastmcp import FastMCP
from fastmcp.tools import Tool

from lampyrid.tools.accounts import create_accounts_server
from lampyrid.tools.bills import create_bills_server
from lampyrid.tools.budgets import create_budgets_server
from lampyrid.tools.insights import create_insights_server
from lampyrid.tools.piggy_banks import create_piggy_banks_server
from lampyrid.tools.rules import create_rules_server
from lampyrid.tools.transactions import create_transactions_server


async def _get_tools(server: FastMCP) -> dict[str, Tool]:
    """Return registered tools keyed by tool name."""
    tools = await server.list_tools()
    return {tool.name: tool for tool in tools}


def _assert_readonly_tool(tool: Tool, title: str) -> None:
    """Assert standard annotations for read-only tools."""
    annotations = tool.annotations

    assert annotations is not None
    assert annotations.title == title
    assert annotations.readOnlyHint is True
    assert annotations.idempotentHint is True
    assert annotations.openWorldHint is False


def _assert_mutating_tool(
    tool: Tool,
    title: str,
    *,
    destructive: bool = False,
    idempotent: bool = False,
) -> None:
    """Assert standard annotations for mutating tools."""
    annotations = tool.annotations

    assert annotations is not None
    assert annotations.title == title
    assert annotations.readOnlyHint is False
    assert annotations.destructiveHint is destructive
    assert annotations.idempotentHint is idempotent
    assert annotations.openWorldHint is False


class TestToolAnnotations:
    """Test MCP annotations exposed by tool servers."""

    @pytest.mark.asyncio
    async def test_accounts_tools_have_readonly_annotations(self):
        """Account tools should be marked as read-only."""
        server = create_accounts_server(MagicMock())
        tools = await _get_tools(server)

        _assert_readonly_tool(tools['list_accounts'], 'List Accounts')
        _assert_readonly_tool(tools['get_account'], 'Get Account')
        _assert_readonly_tool(tools['search_accounts'], 'Search Accounts')

    @pytest.mark.asyncio
    async def test_budget_tools_have_expected_annotations(self):
        """Budget tools should distinguish read-only and mutating operations."""
        server = create_budgets_server(MagicMock())
        tools = await _get_tools(server)

        _assert_readonly_tool(tools['list_budgets'], 'List Budgets')
        _assert_readonly_tool(tools['get_budget'], 'Get Budget')
        _assert_readonly_tool(tools['get_budget_spending'], 'Get Budget Spending')
        _assert_readonly_tool(tools['get_budget_summary'], 'Get Budget Summary')
        _assert_readonly_tool(tools['get_available_budget'], 'Get Available Budget')
        _assert_readonly_tool(tools['list_budget_limits'], 'List Budget Limits')
        _assert_mutating_tool(tools['create_budget'], 'Create Budget')
        _assert_mutating_tool(tools['set_budget_limit'], 'Set Budget Limit', idempotent=True)
        _assert_mutating_tool(tools['delete_budget_limit'], 'Delete Budget Limit', destructive=True)

    @pytest.mark.asyncio
    async def test_bill_tools_have_expected_annotations(self):
        """Bill tools separate reporting on subscriptions from defining one."""
        server = create_bills_server(MagicMock())
        tools = await _get_tools(server)

        _assert_readonly_tool(tools['list_bills'], 'List Bills')
        _assert_readonly_tool(tools['get_bill'], 'Get Bill')
        _assert_mutating_tool(tools['create_bill'], 'Create Bill')

    @pytest.mark.asyncio
    async def test_piggy_bank_tools_have_readonly_annotations(self):
        """Piggy bank tools only read; Firefly III's write shape is version-dependent."""
        server = create_piggy_banks_server(MagicMock())
        tools = await _get_tools(server)

        assert set(tools) == {'list_piggy_banks', 'get_piggy_bank'}
        _assert_readonly_tool(tools['list_piggy_banks'], 'List Piggy Banks')
        _assert_readonly_tool(tools['get_piggy_bank'], 'Get Piggy Bank')

    @pytest.mark.asyncio
    async def test_rules_tools_have_expected_annotations(self):
        """Rule tools should distinguish previewing a rule from applying one.

        test_rule changes nothing, so a client filtering on readOnlyHint must be
        able to offer it; execute_rule can overwrite fields on many transactions
        at once -- and delete_transaction is itself a valid rule action -- so it
        is marked destructive.
        """
        server = create_rules_server(MagicMock())
        tools = await _get_tools(server)

        _assert_readonly_tool(tools['search_rules'], 'Search Rules')
        _assert_readonly_tool(tools['get_rule'], 'Get Rule')
        _assert_readonly_tool(tools['test_rule'], 'Test Rule')

        _assert_mutating_tool(tools['create_rule'], 'Create Rule')
        _assert_mutating_tool(tools['update_rule'], 'Update Rule')
        _assert_mutating_tool(tools['execute_rule'], 'Execute Rule', destructive=True)

    @pytest.mark.asyncio
    async def test_insight_tools_have_readonly_annotations(self):
        """Insight tools should be marked as read-only."""
        server = create_insights_server(MagicMock())
        tools = await _get_tools(server)

        _assert_readonly_tool(tools['get_expense_insight'], 'Get Expense Insight')
        _assert_readonly_tool(tools['get_income_insight'], 'Get Income Insight')
        _assert_readonly_tool(tools['get_transfer_insight'], 'Get Transfer Insight')
        _assert_readonly_tool(tools['get_financial_summary'], 'Get Financial Summary')

    @pytest.mark.asyncio
    async def test_transaction_tools_have_expected_annotations(self):
        """Transaction tools should distinguish query, mutating, and destructive operations."""
        server = create_transactions_server(MagicMock())
        tools = await _get_tools(server)

        _assert_mutating_tool(tools['create_withdrawal'], 'Create Withdrawal')
        _assert_mutating_tool(tools['create_deposit'], 'Create Deposit')
        _assert_mutating_tool(tools['create_transfer'], 'Create Transfer')
        _assert_mutating_tool(tools['create_bulk_transactions'], 'Create Bulk Transactions')

        _assert_readonly_tool(tools['get_transaction'], 'Get Transaction')
        _assert_readonly_tool(tools['get_transactions'], 'Get Transactions')
        _assert_readonly_tool(tools['search_transactions'], 'Search Transactions')

        _assert_mutating_tool(
            tools['delete_transaction'],
            'Delete Transaction',
            destructive=True,
        )
        _assert_mutating_tool(tools['update_transaction'], 'Update Transaction')
        _assert_mutating_tool(tools['bulk_update_transactions'], 'Bulk Update Transactions')
