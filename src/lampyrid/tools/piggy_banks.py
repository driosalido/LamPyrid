"""Piggy Bank MCP Tools.

This module provides MCP tools for reading Firefly III piggy banks -- savings
goals that earmark part of an asset account's balance.
"""

from typing import List

from fastmcp import FastMCP

from ..clients.firefly import FireflyClient
from ..models.lampyrid_models import GetPiggyBankRequest, PiggyBank
from ..services.piggy_banks import PiggyBankService
from ._annotations import readonly_annotations


def create_piggy_banks_server(client: FireflyClient) -> FastMCP:
    """Create a standalone FastMCP server for piggy bank tools.

    Args:
        client: The FireflyClient instance for API interactions

    Returns:
        FastMCP server instance with piggy bank tools registered

    """
    piggy_service = PiggyBankService(client)

    piggy_banks_mcp = FastMCP('piggy_banks')

    @piggy_banks_mcp.tool(
        tags={'piggy_banks'},
        annotations=readonly_annotations('List Piggy Banks'),
    )
    async def list_piggy_banks() -> List[PiggyBank]:
        """List savings goals and how far along each one is.

        A piggy bank earmarks part of an asset account's balance for a goal. The
        money never moves: the balance stays in the account, and the piggy bank
        records how much of it is already spoken for. Use this to answer how much
        of an account is uncommitted.

        Each goal reports the progress Firefly III computes, including
        save_per_month -- what to set aside monthly to reach the target on time.
        """
        return await piggy_service.list_piggy_banks()

    @piggy_banks_mcp.tool(
        tags={'piggy_banks'},
        annotations=readonly_annotations('Get Piggy Bank'),
    )
    async def get_piggy_bank(req: GetPiggyBankRequest) -> PiggyBank:
        """Get a single savings goal and its progress by ID."""
        return await piggy_service.get_piggy_bank(req)

    return piggy_banks_mcp
