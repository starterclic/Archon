"""
Devices API Routes

Endpoints for device management and heartbeat.
"""

import logging
import secrets
from uuid import UUID

from fastapi import APIRouter, HTTPException, Header, status

from ..models import Device, DeviceHeartbeatRequest
from ..services.database import DeviceService, SecurityCheckService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/devices", tags=["devices"])


@router.post("/register", response_model=Device, status_code=status.HTTP_201_CREATED)
async def register_device(
    tenant_id: UUID,
    hostname: str,
    os_version: str
):
    """
    Register a new device for monitoring

    This endpoint is called when the agent is first installed on a device.
    It returns a device_token that the agent should use for authentication.
    """
    try:
        # Generate a secure device token
        device_token = secrets.token_urlsafe(32)

        device = DeviceService.register_device(
            tenant_id=tenant_id,
            hostname=hostname,
            os_version=os_version,
            device_token=device_token
        )

        logger.info(f"Registered new device: {hostname} for tenant {tenant_id}")
        return device

    except Exception as e:
        logger.error(f"Failed to register device: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to register device: {str(e)}"
        )


@router.post("/heartbeat", status_code=status.HTTP_200_OK)
async def device_heartbeat(
    heartbeat: DeviceHeartbeatRequest,
    x_device_token: str = Header(...)
):
    """
    Receive heartbeat from device agent

    The agent sends regular heartbeats with security status information.
    This endpoint validates the device token and updates the device status.
    """
    try:
        # Authenticate device by token
        device = DeviceService.get_device_by_token(x_device_token)

        if not device:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid device token"
            )

        # Update device heartbeat
        DeviceService.update_device_heartbeat(device.id)

        # Create security checks based on heartbeat data
        from ..models import SecurityCheckType

        # Antivirus check
        SecurityCheckService.create_check(
            tenant_id=device.tenant_id,
            device_id=device.id,
            check_type=SecurityCheckType.antivirus_active,
            status=heartbeat.antivirus_status.lower() == "active",
            details={"antivirus_status": heartbeat.antivirus_status}
        )

        # BitLocker check
        SecurityCheckService.create_check(
            tenant_id=device.tenant_id,
            device_id=device.id,
            check_type=SecurityCheckType.bitlocker_enabled,
            status=heartbeat.bitlocker_enabled,
            details={"bitlocker_enabled": heartbeat.bitlocker_enabled}
        )

        # Firewall check
        SecurityCheckService.create_check(
            tenant_id=device.tenant_id,
            device_id=device.id,
            check_type=SecurityCheckType.firewall_enabled,
            status=heartbeat.firewall_enabled,
            details={"firewall_enabled": heartbeat.firewall_enabled}
        )

        # Windows Update check
        if heartbeat.last_update_date:
            from datetime import datetime, timedelta

            try:
                last_update = datetime.fromisoformat(heartbeat.last_update_date)
                is_current = (datetime.now() - last_update) < timedelta(days=30)

                SecurityCheckService.create_check(
                    tenant_id=device.tenant_id,
                    device_id=device.id,
                    check_type=SecurityCheckType.windows_update,
                    status=is_current,
                    details={"last_update_date": heartbeat.last_update_date}
                )

            except ValueError:
                logger.warning(f"Invalid date format: {heartbeat.last_update_date}")

        logger.info(f"Received heartbeat from device {device.hostname} ({device.id})")

        return {"status": "ok", "message": "Heartbeat received"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to process heartbeat: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process heartbeat: {str(e)}"
        )


@router.get("", response_model=list[Device])
async def list_devices(tenant_id: UUID):
    """List all devices for a tenant"""
    try:
        devices = DeviceService.get_devices_by_tenant(tenant_id)
        return devices

    except Exception as e:
        logger.error(f"Failed to list devices: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list devices: {str(e)}"
        )


@router.get("/{device_id}", response_model=Device)
async def get_device(device_id: UUID):
    """Get a specific device"""
    try:
        device = DeviceService.get_device(device_id)

        if not device:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Device {device_id} not found"
            )

        return device

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get device: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get device: {str(e)}"
        )
