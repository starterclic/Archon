"""
Zen-IT Platform Configuration

Centralized configuration for the Zen-IT security platform.
"""

import os
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class ZenITConfig(BaseSettings):
    """Configuration for Zen-IT Platform"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # Service Configuration
    zen_it_port: int = 8054
    service_name: str = "zen-it-platform"
    environment: str = "production"

    # Database Configuration (Supabase)
    supabase_url: str
    supabase_service_key: str

    # Microsoft 365 OAuth Configuration
    microsoft_client_id: Optional[str] = None
    microsoft_client_secret: Optional[str] = None
    microsoft_tenant_id: Optional[str] = "common"  # Multi-tenant by default
    microsoft_redirect_uri: Optional[str] = None

    # Google Workspace OAuth Configuration
    google_client_id: Optional[str] = None
    google_client_secret: Optional[str] = None
    google_redirect_uri: Optional[str] = None

    # AI Configuration
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None

    # Security Configuration
    device_token_secret: str = "change-me-in-production"  # For signing device tokens
    session_secret: str = "change-me-in-production"

    # Scoring Configuration
    scoring_weights: dict[str, float] = {
        "mfa": 0.25,
        "device_security": 0.25,
        "data_protection": 0.20,
        "backup": 0.15,
        "compliance": 0.15
    }

    # Agent Configuration
    agent_heartbeat_interval: int = 300  # 5 minutes
    agent_offline_threshold: int = 900  # 15 minutes

    # GDPR Scanner Configuration
    gdpr_scan_enabled: bool = True
    gdpr_scan_interval: int = 86400  # 24 hours

    # Logging
    log_level: str = "INFO"
    logfire_token: Optional[str] = None

    # Service Discovery
    archon_server_url: str = "http://archon-server:8181"
    archon_mcp_url: str = "http://archon-mcp:8051"

    def get_microsoft_oauth_config(self) -> dict[str, str]:
        """Get Microsoft OAuth configuration"""
        if not self.microsoft_client_id or not self.microsoft_client_secret:
            raise ValueError("Microsoft OAuth not configured")

        return {
            "client_id": self.microsoft_client_id,
            "client_secret": self.microsoft_client_secret,
            "tenant_id": self.microsoft_tenant_id or "common",
            "redirect_uri": self.microsoft_redirect_uri or f"http://localhost:{self.zen_it_port}/api/oauth/microsoft/callback",
            "scopes": [
                "https://graph.microsoft.com/.default",
                "SecurityEvents.Read.All",
                "User.Read.All",
                "Device.Read.All",
                "Directory.Read.All"
            ]
        }

    def get_google_oauth_config(self) -> dict[str, str]:
        """Get Google OAuth configuration"""
        if not self.google_client_id or not self.google_client_secret:
            raise ValueError("Google OAuth not configured")

        return {
            "client_id": self.google_client_id,
            "client_secret": self.google_client_secret,
            "redirect_uri": self.google_redirect_uri or f"http://localhost:{self.zen_it_port}/api/oauth/google/callback",
            "scopes": [
                "https://www.googleapis.com/auth/admin.directory.user.readonly",
                "https://www.googleapis.com/auth/admin.directory.device.chromeos.readonly",
                "https://www.googleapis.com/auth/admin.reports.audit.readonly"
            ]
        }


# Global config instance
_config: Optional[ZenITConfig] = None


def get_config() -> ZenITConfig:
    """Get the global configuration instance"""
    global _config
    if _config is None:
        _config = ZenITConfig()
    return _config
