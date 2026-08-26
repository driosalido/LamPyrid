"""MCP Tools for LamPyrid.

This module coordinates the composition of all MCP tool servers organized by domain.
Uses FastMCP's native mount() for static server composition.
"""

from typing import Iterable, Optional

from fastmcp import FastMCP

from ..clients.firefly import FireflyClient
from ..config import ALL_TOOL_MODULES
from .accounts import create_accounts_server
from .bills import create_bills_server
from .budgets import create_budgets_server
from .categories import create_categories_server
from .insights import create_insights_server
from .piggy_banks import create_piggy_banks_server
from .rules import create_rules_server
from .tags import create_tags_server
from .transactions import create_transactions_server

# Re-exported so callers can validate a selection without reaching into config.
__all__ = ['ALL_TOOL_MODULES', 'compose_all_servers']

_MODULE_FACTORIES = {
    'accounts': create_accounts_server,
    'transactions': create_transactions_server,
    'bills': create_bills_server,
    'budgets': create_budgets_server,
    'categories': create_categories_server,
    'tags': create_tags_server,
    'insights': create_insights_server,
    'piggy_banks': create_piggy_banks_server,
    'rules': create_rules_server,
}


def compose_all_servers(
    mcp: FastMCP,
    client: FireflyClient,
    modules: Optional[Iterable[str]] = None,
) -> None:
    """Compose domain-specific MCP servers into the main server.

    Every tool schema travels with each request, and a client picks worse the
    more near-identical tools it is offered, so a deployment that only reports
    on spending has no reason to mount transaction writes.

    Args:
            mcp: The main FastMCP server instance
            client: The FireflyClient instance for API interactions
            modules: Domain names to mount, from ALL_TOOL_MODULES. None mounts all.

    Raises:
            ValueError: If a requested module name is not a known domain.

    """
    selected = ALL_TOOL_MODULES if modules is None else tuple(modules)

    unknown = [name for name in selected if name not in _MODULE_FACTORIES]
    if unknown:
        raise ValueError(
            f'Unknown tool module(s): {", ".join(sorted(unknown))}. '
            f'Available: {", ".join(ALL_TOOL_MODULES)}'
        )

    # Mount in a stable order regardless of how the selection was written
    for name in ALL_TOOL_MODULES:
        if name in selected:
            mcp.mount(_MODULE_FACTORIES[name](client))
