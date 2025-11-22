"""
Tenants API Routes

Endpoints for managing TPE client tenants.
"""

import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from ..models import CreateTenantRequest, Tenant, TenantStatus
from ..services.database import TenantService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tenants", tags=["tenants"])


@router.post("", response_model=Tenant, status_code=status.HTTP_201_CREATED)
async def create_tenant(request: CreateTenantRequest):
    """Create a new TPE tenant"""
    try:
        tenant = TenantService.create_tenant(
            company_name=request.company_name,
            contact_email=request.contact_email,
            cloud_provider=request.cloud_provider.value
        )
        logger.info(f"Created new tenant: {tenant.company_name} ({tenant.id})")
        return tenant

    except Exception as e:
        logger.error(f"Failed to create tenant: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create tenant: {str(e)}"
        )


@router.get("", response_model=list[Tenant])
async def list_tenants(limit: int = 100, offset: int = 0):
    """List all tenants"""
    try:
        tenants = TenantService.list_tenants(limit=limit, offset=offset)
        return tenants

    except Exception as e:
        logger.error(f"Failed to list tenants: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list tenants: {str(e)}"
        )


@router.get("/{tenant_id}", response_model=Tenant)
async def get_tenant(tenant_id: UUID):
    """Get a specific tenant"""
    try:
        tenant = TenantService.get_tenant(tenant_id)

        if not tenant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Tenant {tenant_id} not found"
            )

        return tenant

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get tenant {tenant_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get tenant: {str(e)}"
        )


@router.put("/{tenant_id}/status", response_model=Tenant)
async def update_tenant_status(tenant_id: UUID, status: TenantStatus):
    """Update tenant status (e.g., from trial to active)"""
    try:
        tenant = TenantService.update_tenant_status(tenant_id, status.value)
        logger.info(f"Updated tenant {tenant_id} status to {status}")
        return tenant

    except Exception as e:
        logger.error(f"Failed to update tenant status: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update tenant status: {str(e)}"
        )
