"""
Security Scoring Service

Calculates the security score for a tenant based on various security checks.
The score is a weighted average of different security categories.
"""

import logging
from datetime import datetime
from typing import Optional
from uuid import UUID

from ...config import get_config
from ...models import SecurityCheck, SecurityCheckType, SecurityScore
from ..database import SecurityCheckService, SecurityScoreService

logger = logging.getLogger(__name__)


class SecurityScorer:
    """Service for calculating security scores"""

    def __init__(self):
        self.config = get_config()
        self.weights = self.config.scoring_weights

    def calculate_tenant_score(self, tenant_id: UUID) -> SecurityScore:
        """
        Calculate the overall security score for a tenant

        The score is based on:
        - MFA adoption rate (25%)
        - Device security (25%): BitLocker, Antivirus, Firewall, Updates
        - Data protection (20%): External sharing, GDPR compliance
        - Backup status (15%): Backup working and tested
        - Compliance (15%): Password policies, audit logs
        """
        # Get recent security checks
        checks = SecurityCheckService.get_recent_checks(tenant_id, limit=1000)

        # Calculate each category score
        mfa_score = self._calculate_mfa_score(checks)
        device_security_score = self._calculate_device_security_score(checks)
        data_protection_score = self._calculate_data_protection_score(checks)
        backup_score = self._calculate_backup_score(checks)
        compliance_score = self._calculate_compliance_score(checks)

        # Calculate weighted overall score
        overall_score = int(
            mfa_score * self.weights["mfa"]
            + device_security_score * self.weights["device_security"]
            + data_protection_score * self.weights["data_protection"]
            + backup_score * self.weights["backup"]
            + compliance_score * self.weights["compliance"]
        )

        # Save the score to database
        score = SecurityScoreService.create_score(
            tenant_id=tenant_id,
            overall_score=overall_score,
            mfa_score=mfa_score,
            device_security_score=device_security_score,
            data_protection_score=data_protection_score,
            backup_score=backup_score,
            compliance_score=compliance_score
        )

        logger.info(f"Calculated security score for tenant {tenant_id}: {overall_score}/100")
        return score

    def _calculate_mfa_score(self, checks: list[SecurityCheck]) -> int:
        """
        Calculate MFA adoption score

        100 = All users have MFA enabled
        0 = No users have MFA
        """
        mfa_checks = [c for c in checks if c.check_type == SecurityCheckType.mfa_enabled]

        if not mfa_checks:
            return 0  # No data available

        # Get the most recent check
        latest_check = max(mfa_checks, key=lambda c: c.checked_at)

        # Extract MFA percentage from check details
        mfa_percentage = latest_check.details.get("mfa_percentage", 0)

        return int(mfa_percentage)

    def _calculate_device_security_score(self, checks: list[SecurityCheck]) -> int:
        """
        Calculate device security score

        Based on:
        - BitLocker enabled (40%)
        - Antivirus active and updated (30%)
        - Firewall enabled (15%)
        - Windows Update current (15%)
        """
        device_checks = [
            c for c in checks
            if c.check_type in [
                SecurityCheckType.bitlocker_enabled,
                SecurityCheckType.antivirus_active,
                SecurityCheckType.firewall_enabled,
                SecurityCheckType.windows_update
            ]
        ]

        if not device_checks:
            return 0

        # Group by device and check type
        device_scores = {}

        for check in device_checks:
            device_id = check.device_id
            if device_id not in device_scores:
                device_scores[device_id] = {
                    "bitlocker": None,
                    "antivirus": None,
                    "firewall": None,
                    "updates": None
                }

            if check.check_type == SecurityCheckType.bitlocker_enabled:
                device_scores[device_id]["bitlocker"] = check.status
            elif check.check_type == SecurityCheckType.antivirus_active:
                device_scores[device_id]["antivirus"] = check.status
            elif check.check_type == SecurityCheckType.firewall_enabled:
                device_scores[device_id]["firewall"] = check.status
            elif check.check_type == SecurityCheckType.windows_update:
                device_scores[device_id]["updates"] = check.status

        # Calculate average device score
        total_score = 0
        device_count = len(device_scores)

        for device_id, scores in device_scores.items():
            device_score = 0

            if scores["bitlocker"] is True:
                device_score += 40
            if scores["antivirus"] is True:
                device_score += 30
            if scores["firewall"] is True:
                device_score += 15
            if scores["updates"] is True:
                device_score += 15

            total_score += device_score

        return int(total_score / device_count) if device_count > 0 else 0

    def _calculate_data_protection_score(self, checks: list[SecurityCheck]) -> int:
        """
        Calculate data protection score

        Based on:
        - External sharing restricted (60%)
        - No sensitive data in public folders (40%)
        """
        sharing_checks = [c for c in checks if c.check_type == SecurityCheckType.external_sharing]

        score = 0

        # Check external sharing
        if sharing_checks:
            latest_sharing = max(sharing_checks, key=lambda c: c.checked_at)
            if latest_sharing.status:  # True = restricted (good)
                score += 60

        # GDPR compliance (no sensitive data in public)
        # This would be checked by GDPR scanner
        # For now, assume 40 points if no critical GDPR violations
        score += 40

        return score

    def _calculate_backup_score(self, checks: list[SecurityCheck]) -> int:
        """
        Calculate backup score

        100 = Backups working and verified
        0 = No backups or failing
        """
        backup_checks = [c for c in checks if c.check_type == SecurityCheckType.backup_status]

        if not backup_checks:
            return 0

        # Get the most recent backup check
        latest_backup = max(backup_checks, key=lambda c: c.checked_at)

        # Check if backup test was successful
        if latest_backup.status and latest_backup.details.get("test_restore_success"):
            return 100
        elif latest_backup.status:
            return 70  # Backup exists but not tested
        else:
            return 0  # No backup or failed

    def _calculate_compliance_score(self, checks: list[SecurityCheck]) -> int:
        """
        Calculate compliance score

        Based on:
        - Strong password policy (60%)
        - Audit logging enabled (40%)
        """
        password_checks = [c for c in checks if c.check_type == SecurityCheckType.password_policy]

        score = 0

        # Password policy
        if password_checks:
            latest_password = max(password_checks, key=lambda c: c.checked_at)
            if latest_password.status:
                score += 60

        # Audit logging (assume enabled for now)
        score += 40

        return score

    def get_recommendations(self, tenant_id: UUID) -> list[dict]:
        """
        Get actionable recommendations to improve security score

        Returns a prioritized list of actions the tenant should take
        """
        checks = SecurityCheckService.get_recent_checks(tenant_id, limit=1000)
        recommendations = []

        # Check MFA
        mfa_checks = [c for c in checks if c.check_type == SecurityCheckType.mfa_enabled]
        if mfa_checks:
            latest_mfa = max(mfa_checks, key=lambda c: c.checked_at)
            mfa_percentage = latest_mfa.details.get("mfa_percentage", 0)

            if mfa_percentage < 100:
                users_without_mfa = latest_mfa.details.get("users_without_mfa", [])
                recommendations.append({
                    "priority": "critical",
                    "category": "mfa",
                    "title": "Activer la double authentification (MFA)",
                    "description": f"{len(users_without_mfa)} utilisateur(s) n'ont pas activé la double authentification",
                    "impact": f"+{int((100 - mfa_percentage) * 0.25)} points",
                    "action": "enable_mfa",
                    "details": {"users": users_without_mfa}
                })

        # Check BitLocker
        bitlocker_checks = [c for c in checks if c.check_type == SecurityCheckType.bitlocker_enabled]
        devices_without_bitlocker = [c for c in bitlocker_checks if not c.status]

        if devices_without_bitlocker:
            recommendations.append({
                "priority": "high",
                "category": "device_security",
                "title": "Chiffrer les disques durs",
                "description": f"{len(devices_without_bitlocker)} ordinateur(s) n'ont pas le chiffrement activé",
                "impact": "+10 points",
                "action": "enable_bitlocker",
                "details": {"device_count": len(devices_without_bitlocker)}
            })

        # Check Antivirus
        av_checks = [c for c in checks if c.check_type == SecurityCheckType.antivirus_active]
        devices_without_av = [c for c in av_checks if not c.status]

        if devices_without_av:
            recommendations.append({
                "priority": "critical",
                "category": "device_security",
                "title": "Activer l'antivirus",
                "description": f"{len(devices_without_av)} ordinateur(s) sans antivirus actif",
                "impact": "+7 points",
                "action": "enable_antivirus",
                "details": {"device_count": len(devices_without_av)}
            })

        # Check Backups
        backup_checks = [c for c in checks if c.check_type == SecurityCheckType.backup_status]
        if not backup_checks or not any(c.status for c in backup_checks):
            recommendations.append({
                "priority": "critical",
                "category": "backup",
                "title": "Configurer les sauvegardes",
                "description": "Aucune sauvegarde active détectée",
                "impact": "+15 points",
                "action": "configure_backup",
                "details": {}
            })

        # Sort by priority
        priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        recommendations.sort(key=lambda r: priority_order.get(r["priority"], 99))

        return recommendations


# Global instance
_scorer: Optional[SecurityScorer] = None


def get_security_scorer() -> SecurityScorer:
    """Get the global SecurityScorer instance"""
    global _scorer
    if _scorer is None:
        _scorer = SecurityScorer()
    return _scorer
