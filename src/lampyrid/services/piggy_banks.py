"""Piggy Bank Service for LamPyrid.

This service handles piggy bank business logic and orchestrates operations
between the MCP tools and the Firefly III client.
"""

from typing import List

from ..clients.firefly import FireflyClient
from ..models.lampyrid_models import GetPiggyBankRequest, PiggyBank


class PiggyBankService:
    """Service for reading Firefly III piggy banks.

    A piggy bank earmarks part of an asset account's balance for a goal; the money
    itself never moves. Firefly III computes the progress figures (percentage,
    left_to_save, save_per_month), which are passed through rather than recomputed
    so that answers agree with what the web interface shows.
    """

    def __init__(self, client: FireflyClient) -> None:
        """Initialize the service with a Firefly III client.

        Args:
            client: The FireflyClient used for API interactions

        """
        self._client = client

    async def list_piggy_banks(self) -> List[PiggyBank]:
        """List all piggy banks, following pagination to return the full set.

        Returns:
            List of piggy banks with their progress towards each goal.

        """
        piggy_banks: List[PiggyBank] = []
        page = 1
        while True:
            piggy_array = await self._client.get_piggy_banks(page=page)
            piggy_banks.extend(PiggyBank.from_piggy_bank_read(read) for read in piggy_array.data)
            pagination = piggy_array.meta.pagination if piggy_array.meta else None
            total_pages = pagination.total_pages if pagination else None
            if not piggy_array.data or not total_pages or page >= total_pages:
                break
            page += 1
        return piggy_banks

    async def get_piggy_bank(self, req: GetPiggyBankRequest) -> PiggyBank:
        """Get a single piggy bank by ID.

        Args:
            req: Request containing the piggy bank ID

        Returns:
            The piggy bank and its progress towards the goal.

        """
        piggy_single = await self._client.get_piggy_bank(req.piggy_bank_id)
        return PiggyBank.from_piggy_bank_read(piggy_single.data)
