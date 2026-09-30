"""Main entry point for the LamPyrid MCP server."""

import logging

from .config import settings
from .server import mcp


def main() -> None:
    """Initialize and run the MCP server based on configuration settings."""
    # Support both stdio (for local development) and http (for containerized deployment)
    # Configuration is managed through settings (from .env or environment variables)
    if settings.mcp_transport in ('http', 'sse') and not (
        settings.is_auth_enabled or settings.mcp_bearer_token
    ):
        logging.getLogger(__name__).warning(
            'Serving over %s WITHOUT authentication: anyone who can reach port %s can read '
            'and change Firefly III. Set MCP_BEARER_TOKEN or Google OAuth.',
            settings.mcp_transport,
            settings.mcp_port,
        )
    if settings.mcp_transport == 'http':
        # HTTP mode for containerized deployment
        mcp.run(transport='streamable-http', host=settings.mcp_host, port=settings.mcp_port)
    elif settings.mcp_transport == 'sse':
        # SSE mode for real-time updates
        mcp.run(transport='sse', host=settings.mcp_host, port=settings.mcp_port)
    else:
        # Default stdio mode for local development
        mcp.run(transport='stdio')


if __name__ == '__main__':
    main()
