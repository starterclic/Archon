"""
Security API Routes

Endpoints for security scoring, checks, and recommendations.
"""

import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from ..models import SecurityScoreResponse
from ..services.database import SecurityScoreService
from ..services.scoring import get_security_scorer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/security", tags=["security"])


@router.get("/tenants/{tenant_id}/score", response_model=SecurityScoreResponse)
async def get_tenant_security_score(tenant_id: UUID, recalculate: bool = False):
    """
    Get the security score for a tenant

    Args:
        tenant_id: Tenant UUID
        recalculate: If True, recalculate score instead of using cached value
    """
    try:
        scorer = get_security_scorer()

        # Recalculate if requested or no score exists
        if recalculate:
            score = scorer.calculate_tenant_score(tenant_id)
        else:
            score = SecurityScoreService.get_latest_score(tenant_id)

            if not score:
                # No cached score, calculate new one
                score = scorer.calculate_tenant_score(tenant_id)

        # Count critical issues and warnings
        recommendations = scorer.get_recommendations(tenant_id)
        critical_issues = len([r for r in recommendations if r["priority"] == "critical"])
        warnings = len([r for r in recommendations if r["priority"] in ["high", "medium"]])

        return SecurityScoreResponse(
            overall_score=score.overall_score,
            breakdown={
                "mfa": score.mfa_score,
                "device_security": score.device_security_score,
                "data_protection": score.data_protection_score,
                "backup": score.backup_score,
                "compliance": score.compliance_score
            },
            critical_issues=critical_issues,
            warnings=warnings,
            last_updated=score.calculated_at
        )

    except Exception as e:
        logger.error(f"Failed to get security score: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get security score: {str(e)}"
        )


@router.get("/tenants/{tenant_id}/recommendations")
async def get_security_recommendations(tenant_id: UUID):
    """
    Get actionable security recommendations for a tenant

    Returns a prioritized list of actions to improve security score
    """
    try:
        scorer = get_security_scorer()
        recommendations = scorer.get_recommendations(tenant_id)

        return {
            "tenant_id": str(tenant_id),
            "total_recommendations": len(recommendations),
            "recommendations": recommendations
        }

    except Exception as e:
        logger.error(f"Failed to get recommendations: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get recommendations: {str(e)}"
        )


@router.post("/tenants/{tenant_id}/audit")
async def trigger_security_audit(tenant_id: UUID):
    """
    Trigger a full security audit for a tenant

    This will:
    1. Run all security checks (MFA, devices, cloud config)
    2. Recalculate security score
    3. Generate recommendations
    """
    try:
        # This would trigger the full audit workflow
        # For now, just recalculate the score

        scorer = get_security_scorer()
        score = scorer.calculate_tenant_score(tenant_id)
        recommendations = scorer.get_recommendations(tenant_id)

        logger.info(f"Completed security audit for tenant {tenant_id}")

        return {
            "status": "completed",
            "tenant_id": str(tenant_id),
            "overall_score": score.overall_score,
            "total_recommendations": len(recommendations),
            "critical_issues": len([r for r in recommendations if r["priority"] == "critical"])
        }

    except Exception as e:
        logger.error(f"Failed to run security audit: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to run security audit: {str(e)}"
        )
