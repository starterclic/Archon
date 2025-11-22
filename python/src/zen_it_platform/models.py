"""
Zen-IT Platform Data Models

Core data models for the Zen-IT security platform.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


class TenantStatus(str, Enum):
    """Status of a tenant account"""
    active = "active"
    suspended = "suspended"
    trial = "trial"
    cancelled = "cancelled"


class CloudProvider(str, Enum):
    """Supported cloud providers"""
    microsoft365 = "microsoft365"
    google_workspace = "google_workspace"


class DeviceStatus(str, Enum):
    """Status of a monitored device"""
    online = "online"
    offline = "offline"
    warning = "warning"
    critical = "critical"


class SecurityCheckType(str, Enum):
    """Types of security checks"""
    mfa_enabled = "mfa_enabled"
    bitlocker_enabled = "bitlocker_enabled"
    antivirus_active = "antivirus_active"
    firewall_enabled = "firewall_enabled"
    windows_update = "windows_update"
    external_sharing = "external_sharing"
    password_policy = "password_policy"
    backup_status = "backup_status"


class RemediationAction(str, Enum):
    """Types of remediation actions"""
    enable_mfa = "enable_mfa"
    enable_bitlocker = "enable_bitlocker"
    update_windows = "update_windows"
    restrict_sharing = "restrict_sharing"
    backup_verification = "backup_verification"


class RemediationStatus(str, Enum):
    """Status of a remediation action"""
    pending = "pending"
    in_progress = "in_progress"
    completed = "completed"
    failed = "failed"
    user_action_required = "user_action_required"


# Database Models (match Supabase schema)


class Tenant(BaseModel):
    """Represents a TPE client tenant"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_name: str
    contact_email: str
    cloud_provider: CloudProvider
    status: TenantStatus = TenantStatus.trial
    user_count: int = 0
    created_at: datetime
    updated_at: datetime
    subscription_expires_at: Optional[datetime] = None


class Device(BaseModel):
    """Represents a monitored endpoint device"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    hostname: str
    os_version: str
    device_token: str  # For authentication
    status: DeviceStatus = DeviceStatus.offline
    last_seen: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class SecurityScore(BaseModel):
    """Represents the security score for a tenant"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    overall_score: int = Field(ge=0, le=100)  # Score from 0 to 100
    mfa_score: int = Field(ge=0, le=100)
    device_security_score: int = Field(ge=0, le=100)
    data_protection_score: int = Field(ge=0, le=100)
    backup_score: int = Field(ge=0, le=100)
    compliance_score: int = Field(ge=0, le=100)
    calculated_at: datetime
    created_at: datetime


class SecurityCheck(BaseModel):
    """Represents a security check result"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    device_id: Optional[UUID] = None  # None for cloud checks
    check_type: SecurityCheckType
    status: bool  # True = passed, False = failed
    details: dict[str, Any] = Field(default_factory=dict)
    checked_at: datetime
    created_at: datetime


class Remediation(BaseModel):
    """Represents a remediation action"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    device_id: Optional[UUID] = None
    check_id: UUID  # Related security check
    action_type: RemediationAction
    status: RemediationStatus = RemediationStatus.pending
    description: str
    user_friendly_message: str  # Human-readable instruction
    automated: bool = False  # Can be done automatically vs requires user action
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None


class GDPRScanResult(BaseModel):
    """Represents a GDPR scan finding"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    file_path: str
    file_type: str  # passport, id_card, credit_card, health_data, etc.
    risk_level: str = Field(pattern="^(low|medium|high|critical)$")
    is_public: bool  # Is the file publicly accessible?
    detected_data_types: list[str] = Field(default_factory=list)  # e.g., ["passport", "ssn"]
    recommendation: str
    status: str = Field(pattern="^(pending|resolved|ignored)$", default="pending")
    scanned_at: datetime
    created_at: datetime


# Request/Response Models


class CreateTenantRequest(BaseModel):
    """Request model for creating a new tenant"""
    company_name: str
    contact_email: str
    cloud_provider: CloudProvider


class DeviceHeartbeatRequest(BaseModel):
    """Request model for device heartbeat"""
    hostname: str
    os_version: str
    antivirus_status: str
    bitlocker_enabled: bool
    firewall_enabled: bool
    last_update_date: Optional[str] = None
    additional_data: dict[str, Any] = Field(default_factory=dict)


class SecurityScoreResponse(BaseModel):
    """Response model for security score"""
    overall_score: int
    breakdown: dict[str, int]  # Category scores
    critical_issues: int
    warnings: int
    last_updated: datetime


class RemediationResponse(BaseModel):
    """Response model for remediation actions"""
    id: UUID
    action_type: RemediationAction
    status: RemediationStatus
    description: str
    user_friendly_message: str
    automated: bool
    created_at: datetime


class CloudConfigCheck(BaseModel):
    """Response model for cloud configuration check"""
    provider: CloudProvider
    mfa_enabled_users: int
    total_users: int
    mfa_percentage: float
    external_sharing_enabled: bool
    risky_configurations: list[dict[str, Any]]
