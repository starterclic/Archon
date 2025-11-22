"""
Database Service for Zen-IT Platform

Handles all database operations using Supabase.
"""

import logging
from typing import Optional
from uuid import UUID

from supabase import Client, create_client

from ..config import get_config
from ..models import (
    Device,
    GDPRScanResult,
    Remediation,
    SecurityCheck,
    SecurityScore,
    Tenant,
)

logger = logging.getLogger(__name__)

# Global Supabase client
_supabase_client: Optional[Client] = None


async def initialize_database():
    """Initialize the database connection"""
    global _supabase_client

    config = get_config()

    try:
        _supabase_client = create_client(
            config.supabase_url,
            config.supabase_service_key
        )
        logger.info("✅ Supabase client initialized")

        # Test connection
        _supabase_client.table("zen_it_tenants").select("id").limit(1).execute()
        logger.info("✅ Database connection verified")

    except Exception as e:
        logger.error(f"❌ Failed to initialize database: {e}")
        raise


def get_db_client() -> Client:
    """Get the Supabase client instance"""
    if _supabase_client is None:
        raise RuntimeError("Database not initialized. Call initialize_database() first")
    return _supabase_client


class TenantService:
    """Service for managing tenants"""

    @staticmethod
    def create_tenant(company_name: str, contact_email: str, cloud_provider: str) -> Tenant:
        """Create a new tenant"""
        client = get_db_client()

        data = {
            "company_name": company_name,
            "contact_email": contact_email,
            "cloud_provider": cloud_provider,
            "status": "trial",
            "user_count": 0
        }

        response = client.table("zen_it_tenants").insert(data).execute()
        return Tenant(**response.data[0])

    @staticmethod
    def get_tenant(tenant_id: UUID) -> Optional[Tenant]:
        """Get a tenant by ID"""
        client = get_db_client()

        response = client.table("zen_it_tenants").select("*").eq("id", str(tenant_id)).execute()

        if not response.data:
            return None

        return Tenant(**response.data[0])

    @staticmethod
    def list_tenants(limit: int = 100, offset: int = 0) -> list[Tenant]:
        """List all tenants"""
        client = get_db_client()

        response = (
            client.table("zen_it_tenants")
            .select("*")
            .range(offset, offset + limit - 1)
            .execute()
        )

        return [Tenant(**tenant) for tenant in response.data]

    @staticmethod
    def update_tenant_status(tenant_id: UUID, status: str) -> Tenant:
        """Update tenant status"""
        client = get_db_client()

        response = (
            client.table("zen_it_tenants")
            .update({"status": status})
            .eq("id", str(tenant_id))
            .execute()
        )

        return Tenant(**response.data[0])


class DeviceService:
    """Service for managing devices"""

    @staticmethod
    def register_device(tenant_id: UUID, hostname: str, os_version: str, device_token: str) -> Device:
        """Register a new device"""
        client = get_db_client()

        data = {
            "tenant_id": str(tenant_id),
            "hostname": hostname,
            "os_version": os_version,
            "device_token": device_token,
            "status": "online"
        }

        response = client.table("zen_it_devices").insert(data).execute()
        return Device(**response.data[0])

    @staticmethod
    def update_device_heartbeat(device_id: UUID, status: str = "online") -> Device:
        """Update device heartbeat"""
        from datetime import datetime

        client = get_db_client()

        response = (
            client.table("zen_it_devices")
            .update({
                "status": status,
                "last_seen": datetime.now().isoformat()
            })
            .eq("id", str(device_id))
            .execute()
        )

        return Device(**response.data[0])

    @staticmethod
    def get_device(device_id: UUID) -> Optional[Device]:
        """Get a device by ID"""
        client = get_db_client()

        response = client.table("zen_it_devices").select("*").eq("id", str(device_id)).execute()

        if not response.data:
            return None

        return Device(**response.data[0])

    @staticmethod
    def get_devices_by_tenant(tenant_id: UUID) -> list[Device]:
        """Get all devices for a tenant"""
        client = get_db_client()

        response = (
            client.table("zen_it_devices")
            .select("*")
            .eq("tenant_id", str(tenant_id))
            .execute()
        )

        return [Device(**device) for device in response.data]

    @staticmethod
    def get_device_by_token(device_token: str) -> Optional[Device]:
        """Get a device by its token"""
        client = get_db_client()

        response = (
            client.table("zen_it_devices")
            .select("*")
            .eq("device_token", device_token)
            .execute()
        )

        if not response.data:
            return None

        return Device(**response.data[0])


class SecurityCheckService:
    """Service for managing security checks"""

    @staticmethod
    def create_check(
        tenant_id: UUID,
        check_type: str,
        status: bool,
        details: dict,
        device_id: Optional[UUID] = None
    ) -> SecurityCheck:
        """Create a new security check"""
        from datetime import datetime

        client = get_db_client()

        data = {
            "tenant_id": str(tenant_id),
            "device_id": str(device_id) if device_id else None,
            "check_type": check_type,
            "status": status,
            "details": details,
            "checked_at": datetime.now().isoformat()
        }

        response = client.table("zen_it_security_checks").insert(data).execute()
        return SecurityCheck(**response.data[0])

    @staticmethod
    def get_recent_checks(tenant_id: UUID, limit: int = 100) -> list[SecurityCheck]:
        """Get recent security checks for a tenant"""
        client = get_db_client()

        response = (
            client.table("zen_it_security_checks")
            .select("*")
            .eq("tenant_id", str(tenant_id))
            .order("checked_at", desc=True)
            .limit(limit)
            .execute()
        )

        return [SecurityCheck(**check) for check in response.data]


class SecurityScoreService:
    """Service for managing security scores"""

    @staticmethod
    def create_score(
        tenant_id: UUID,
        overall_score: int,
        mfa_score: int,
        device_security_score: int,
        data_protection_score: int,
        backup_score: int,
        compliance_score: int
    ) -> SecurityScore:
        """Create a new security score"""
        from datetime import datetime

        client = get_db_client()

        data = {
            "tenant_id": str(tenant_id),
            "overall_score": overall_score,
            "mfa_score": mfa_score,
            "device_security_score": device_security_score,
            "data_protection_score": data_protection_score,
            "backup_score": backup_score,
            "compliance_score": compliance_score,
            "calculated_at": datetime.now().isoformat()
        }

        response = client.table("zen_it_security_scores").insert(data).execute()
        return SecurityScore(**response.data[0])

    @staticmethod
    def get_latest_score(tenant_id: UUID) -> Optional[SecurityScore]:
        """Get the latest security score for a tenant"""
        client = get_db_client()

        response = (
            client.table("zen_it_security_scores")
            .select("*")
            .eq("tenant_id", str(tenant_id))
            .order("calculated_at", desc=True)
            .limit(1)
            .execute()
        )

        if not response.data:
            return None

        return SecurityScore(**response.data[0])
