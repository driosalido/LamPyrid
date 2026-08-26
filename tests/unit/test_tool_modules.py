"""Tests for selecting which tool modules are mounted."""

from unittest.mock import MagicMock

import pytest
from fastmcp import FastMCP

from lampyrid.tools import ALL_TOOL_MODULES, compose_all_servers


async def _tool_names(server: FastMCP) -> set[str]:
    return {tool.name for tool in await server.list_tools()}


class TestToolModuleSelection:
    """A deployment should be able to mount only the domains it needs."""

    @pytest.mark.asyncio
    async def test_mounts_every_module_by_default(self):
        """With no selection configured, every domain is mounted."""
        server = FastMCP('test')
        compose_all_servers(server, MagicMock())

        names = await _tool_names(server)
        assert 'get_financial_summary' in names
        assert 'delete_transaction' in names
        assert 'list_budgets' in names

    @pytest.mark.asyncio
    async def test_mounts_only_the_selected_modules(self):
        """A selection keeps its modules and drops the rest."""
        server = FastMCP('test')
        compose_all_servers(server, MagicMock(), modules=['insights', 'rules'])

        names = await _tool_names(server)
        assert 'get_financial_summary' in names
        assert 'test_rule' in names
        assert 'delete_transaction' not in names
        assert 'list_budgets' not in names

    @pytest.mark.asyncio
    async def test_rejects_an_unknown_module(self):
        """An unknown module name is a configuration error, not a silent no-op."""
        server = FastMCP('test')
        with pytest.raises(ValueError, match='Unknown tool module'):
            compose_all_servers(server, MagicMock(), modules=['insights', 'nope'])

    def test_exposes_the_available_module_names(self):
        """The catalogue of module names is public, for config validation and docs."""
        assert ALL_TOOL_MODULES == (
            'accounts',
            'transactions',
            'bills',
            'budgets',
            'categories',
            'tags',
            'insights',
            'piggy_banks',
            'rules',
        )
