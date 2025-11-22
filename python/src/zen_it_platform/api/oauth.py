"""
OAuth API Routes

Endpoints for Microsoft 365 and Google Workspace OAuth flow.
"""

import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import RedirectResponse

from ..services.cloud_connectors import get_microsoft_connector
from ..services.database import get_db_client

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/oauth", tags=["oauth"])


@router.get("/microsoft/authorize")
async def microsoft_authorize(tenant_id: UUID):
    """
    Initiate Microsoft 365 OAuth flow

    Redirects the user to Microsoft login page
    """
    try:
        connector = get_microsoft_connector()
        auth_data = connector.get_authorization_url()

        # Store tenant_id in state parameter (in production, use signed JWT)
        state = f"{tenant_id}"

        # Store state in database for validation
        client = get_db_client()
        client.table("zen_it_oauth_states").insert({
            "state": state,
            "tenant_id": str(tenant_id),
            "provider": "microsoft365"
        }).execute()

        # Redirect to Microsoft login
        return RedirectResponse(
            url=f"{auth_data['auth_url']}&state={state}",
            status_code=status.HTTP_302_FOUND
        )

    except Exception as e:
        logger.error(f"Failed to initiate Microsoft OAuth: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to initiate OAuth: {str(e)}"
        )


@router.get("/microsoft/callback")
async def microsoft_callback(
    code: str = Query(...),
    state: str = Query(...)
):
    """
    Microsoft OAuth callback endpoint

    Receives the authorization code and exchanges it for access token
    """
    try:
        # Validate state
        client = get_db_client()
        state_record = client.table("zen_it_oauth_states").select("*").eq("state", state).execute()

        if not state_record.data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid state parameter"
            )

        tenant_id = UUID(state_record.data[0]["tenant_id"])

        # Exchange code for token
        connector = get_microsoft_connector()
        token_data = connector.exchange_code_for_token(code)

        # Store tokens in database (encrypted in production!)
        client.table("zen_it_oauth_tokens").upsert({
            "tenant_id": str(tenant_id),
            "provider": "microsoft365",
            "access_token": token_data["access_token"],
            "refresh_token": token_data.get("refresh_token"),
            "expires_at": token_data.get("expires_in")  # Should be calculated
        }).execute()

        # Clean up state
        client.table("zen_it_oauth_states").delete().eq("state", state).execute()

        logger.info(f"Microsoft OAuth completed for tenant {tenant_id}")

        # Redirect to success page (frontend)
        return RedirectResponse(
            url=f"/zen-it/oauth/success?provider=microsoft365",
            status_code=status.HTTP_302_FOUND
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"OAuth callback failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"OAuth callback failed: {str(e)}"
        )


@router.post("/microsoft/audit/{tenant_id}")
async def run_microsoft_audit(tenant_id: UUID):
    """
    Run a full Microsoft 365 security audit

    This endpoint triggers the audit using stored OAuth tokens
    """
    try:
        # Get stored access token
        client = get_db_client()
        token_record = (
            client.table("zen_it_oauth_tokens")
            .select("*")
            .eq("tenant_id", str(tenant_id))
            .eq("provider", "microsoft365")
            .execute()
        )

        if not token_record.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No Microsoft 365 connection found for this tenant. Please authorize first."
            )

        access_token = token_record.data[0]["access_token"]

        # Run full audit
        connector = get_microsoft_connector()
        results = await connector.perform_full_audit(tenant_id, access_token)

        logger.info(f"Completed Microsoft 365 audit for tenant {tenant_id}")

        return {
            "status": "completed",
            "tenant_id": str(tenant_id),
            "results": results
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to run Microsoft audit: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to run audit: {str(e)}"
        )


@router.delete("/disconnect/{tenant_id}")
async def disconnect_cloud_provider(tenant_id: UUID, provider: str):
    """
    Disconnect a cloud provider

    Removes stored OAuth tokens
    """
    try:
        client = get_db_client()
        client.table("zen_it_oauth_tokens").delete().eq("tenant_id", str(tenant_id)).eq("provider", provider).execute()

        logger.info(f"Disconnected {provider} for tenant {tenant_id}")

        return {"status": "disconnected", "provider": provider}

    except Exception as e:
        logger.error(f"Failed to disconnect provider: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to disconnect: {str(e)}"
        )
