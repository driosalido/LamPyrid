"""Configuration settings for the LamPyrid application."""

from pathlib import Path
from typing import List, Literal, Optional, Self

from pydantic import Field, HttpUrl, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ALL_TOOL_MODULES = (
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


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        extra='ignore',
        case_sensitive=False,  # Allow FIREFLY_BASE_URL or firefly_base_url
    )

    # Firefly III Configuration (Required)
    firefly_base_url: HttpUrl = Field(
        description='Firefly III instance URL (e.g., https://firefly.example.com)'
    )
    firefly_token: str = Field(
        min_length=1,
        description='Personal access token for Firefly III API authentication',
    )

    # Logging Configuration (Optional)
    logging_level: Literal['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'] = Field(
        default='INFO',
        description='Logging level: DEBUG, INFO, WARNING, ERROR, CRITICAL',
    )

    # Tool Selection (Optional)
    tool_modules: Optional[List[str]] = Field(
        default=None,
        description=(
            'Comma-separated tool domains to expose (accounts, transactions, bills, budgets, '
            'categories, tags, insights, piggy_banks, rules). Unset exposes all of them. '
            'Every tool '
            'schema travels with each request, so a deployment that only reports on '
            'spending has no reason to expose transaction writes.'
        ),
    )

    # MCP Server Configuration (Optional - for transport settings)
    mcp_transport: str = Field(
        default='stdio',
        description='MCP transport mode: stdio (default), http, or sse',
    )
    mcp_host: str = Field(
        default='0.0.0.0',
        description='Host to bind the MCP server to (for http/sse transports)',
    )
    mcp_port: int = Field(
        default=3000,
        ge=1,
        le=65535,
        description='Port to bind the MCP server to (for http/sse transports)',
    )

    # Static Bearer Token (Optional - machine-to-machine auth for http/sse transports)
    mcp_bearer_token: Optional[str] = Field(
        default=None,
        min_length=1,
        description=(
            'Shared secret that HTTP clients must send as "Authorization: Bearer <token>". '
            'Meant for a gateway or another service calling LamPyrid; use Google OAuth '
            'for interactive clients. Generate with: '
            'python -c "import secrets; print(secrets.token_urlsafe(32))"'
        ),
    )

    # Google OAuth Configuration (Optional - all three required together for remote auth)
    google_client_id: Optional[str] = Field(
        default=None, description='Google OAuth 2.0 client ID from Google Cloud Console'
    )
    google_client_secret: Optional[str] = Field(
        default=None, description='Google OAuth 2.0 client secret from Google Cloud Console'
    )
    server_base_url: Optional[HttpUrl] = Field(
        default=None,
        description="This server's base URL (e.g., http://localhost:8000 for development)",
    )

    # OAuth Token Storage Configuration (Optional - for persistent authentication)
    jwt_signing_key: Optional[str] = Field(
        default=None,
        description=(
            'JWT signing key for OAuth tokens. Generate with: '
            'python -c "import secrets; print(secrets.token_urlsafe(32))"'
        ),
    )
    oauth_storage_encryption_key: Optional[str] = Field(
        default=None,
        description=(
            'Fernet encryption key for OAuth token storage. '
            'Generate with: python -c "from cryptography.fernet import Fernet; '
            'print(Fernet.generate_key().decode())"'
        ),
    )
    oauth_storage_path: Path = Field(
        default=Path.home() / '.local' / 'share' / 'lampyrid' / 'oauth',
        description=(
            'Path for persistent OAuth token storage (default: ~/.local/share/lampyrid/oauth)'
        ),
    )

    @field_validator('tool_modules', mode='before')
    @classmethod
    def _split_tool_modules(cls, value: object) -> object:
        """Accept a comma-separated string, as environment variables must be."""
        if isinstance(value, str):
            value = [part.strip() for part in value.split(',') if part.strip()]
            if not value:
                return None
        return value

    @field_validator('tool_modules')
    @classmethod
    def _validate_tool_modules(cls, value: Optional[List[str]]) -> Optional[List[str]]:
        """Fail at startup on a typo rather than silently dropping a domain."""
        if value is None:
            return None
        unknown = [name for name in value if name not in ALL_TOOL_MODULES]
        if unknown:
            raise ValueError(
                f'Unknown tool module(s): {", ".join(sorted(unknown))}. '
                f'Available: {", ".join(ALL_TOOL_MODULES)}'
            )
        return value

    @model_validator(mode='after')
    def validate_google_oauth_settings(self) -> Self:
        """Ensure Google OAuth settings are all provided together or all absent."""
        oauth_fields = [self.google_client_id, self.google_client_secret, self.server_base_url]
        provided = [f for f in oauth_fields if f is not None]

        # If some but not all are provided, raise an error
        if 0 < len(provided) < 3:
            raise ValueError(
                'Google OAuth configuration is incomplete. '
                'All three fields must be provided together: '
                'GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and SERVER_BASE_URL. '
                f'Currently provided: {len(provided)}/3'
            )

        if self.mcp_bearer_token and provided:
            raise ValueError(
                'MCP_BEARER_TOKEN and Google OAuth are mutually exclusive: '
                'configure one authentication method, not both.'
            )

        return self

    @property
    def is_auth_enabled(self) -> bool:
        """Check if Google OAuth authentication is enabled."""
        return all([self.google_client_id, self.google_client_secret, self.server_base_url])

    @property
    def is_token_persistence_enabled(self) -> bool:
        """Check if OAuth token persistence is enabled."""
        return all([self.jwt_signing_key, self.oauth_storage_encryption_key])


def _init_settings() -> Settings:
    """Initialize settings with user-friendly error handling."""
    try:
        return Settings.model_validate({})
    except Exception as e:
        import sys

        from pydantic_core import ValidationError

        if isinstance(e, ValidationError):
            print(
                '\n❌ Configuration Error: Missing required environment variables\n',
                file=sys.stderr,
            )
            print('The following required settings are missing or invalid:\n', file=sys.stderr)

            for error in e.errors():
                field = str(error['loc'][0]) if error['loc'] else 'unknown'
                error_type = error['type']

                if error_type == 'missing':
                    print(f'  • {field.upper()}: This field is required', file=sys.stderr)
                else:
                    msg = error.get('msg', 'Invalid value')
                    print(f'  • {field.upper()}: {msg}', file=sys.stderr)

            print('\nPlease set these variables in your .env file or environment.', file=sys.stderr)
            print('Example .env file:\n', file=sys.stderr)
            print('  FIREFLY_BASE_URL=https://firefly.example.com', file=sys.stderr)
            print('  FIREFLY_TOKEN=your_token_here', file=sys.stderr)
            print('\nSee .env.example for a complete configuration template.', file=sys.stderr)
            sys.exit(1)
        else:
            # Re-raise unexpected errors
            raise


# Initialize settings - will fail gracefully with clear errors if required settings are missing
settings = _init_settings()
