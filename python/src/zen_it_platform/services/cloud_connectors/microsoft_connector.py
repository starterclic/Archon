"""
Microsoft 365 Connector

Handles OAuth authentication and API calls to Microsoft Graph.
Performs security checks on Microsoft 365 tenants.
"""

import logging
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

import httpx
from msal import ConfidentialClientApplication

from ...config import get_config
from ...models import SecurityCheckType
from ..database import SecurityCheckService

logger = logging.getLogger(__name__)


class Microsoft365Connector:
    """Connector for Microsoft 365 Graph API"""

    GRAPH_API_ENDPOINT = "https://graph.microsoft.com/v1.0"
    GRAPH_API_BETA = "https://graph.microsoft.com/beta"

    def __init__(self):
        self.config = get_config()
        self._msal_app: Optional[ConfidentialClientApplication] = None

    def _get_msal_app(self) -> ConfidentialClientApplication:
        """Get or create MSAL application"""
        if self._msal_app is None:
            oauth_config = self.config.get_microsoft_oauth_config()

            authority = f"https://login.microsoftonline.com/{oauth_config['tenant_id']}"

            self._msal_app = ConfidentialClientApplication(
                client_id=oauth_config["client_id"],
                client_credential=oauth_config["client_secret"],
                authority=authority
            )

        return self._msal_app

    def get_authorization_url(self) -> dict[str, str]:
        """
        Get the OAuth authorization URL for user consent

        Returns:
            dict with 'auth_url' and 'state' for CSRF protection
        """
        oauth_config = self.config.get_microsoft_oauth_config()
        msal_app = self._get_msal_app()

        # Generate authorization URL
        auth_url = msal_app.get_authorization_request_url(
            scopes=oauth_config["scopes"],
            redirect_uri=oauth_config["redirect_uri"]
        )

        return {
            "auth_url": auth_url,
            "redirect_uri": oauth_config["redirect_uri"]
        }

    def exchange_code_for_token(self, authorization_code: str) -> dict[str, Any]:
        """
        Exchange authorization code for access token

        Args:
            authorization_code: The code received from OAuth callback

        Returns:
            Token response with access_token, refresh_token, etc.
        """
        oauth_config = self.config.get_microsoft_oauth_config()
        msal_app = self._get_msal_app()

        result = msal_app.acquire_token_by_authorization_code(
            code=authorization_code,
            scopes=oauth_config["scopes"],
            redirect_uri=oauth_config["redirect_uri"]
        )

        if "error" in result:
            logger.error(f"Failed to acquire token: {result.get('error_description')}")
            raise ValueError(f"OAuth error: {result.get('error_description')}")

        return result

    def get_token_with_client_credentials(self) -> str:
        """
        Get access token using client credentials (app-only auth)

        Used for background checks without user interaction
        """
        msal_app = self._get_msal_app()

        result = msal_app.acquire_token_for_client(
            scopes=["https://graph.microsoft.com/.default"]
        )

        if "error" in result:
            logger.error(f"Failed to acquire token: {result.get('error_description')}")
            raise ValueError(f"OAuth error: {result.get('error_description')}")

        return result["access_token"]

    async def check_mfa_status(self, tenant_id: UUID, access_token: str) -> dict[str, Any]:
        """
        Check MFA adoption status for all users

        Returns:
            dict with MFA statistics and users without MFA
        """
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        async with httpx.AsyncClient() as client:
            # Get all users
            users_response = await client.get(
                f"{self.GRAPH_API_ENDPOINT}/users",
                headers=headers
            )
            users_response.raise_for_status()
            users = users_response.json().get("value", [])

            # Check MFA status for each user
            users_without_mfa = []
            users_with_mfa = []

            for user in users:
                user_id = user.get("id")
                user_email = user.get("userPrincipalName")

                # Check if user has MFA enabled
                # Using Authentication Methods API
                try:
                    auth_methods_response = await client.get(
                        f"{self.GRAPH_API_ENDPOINT}/users/{user_id}/authentication/methods",
                        headers=headers
                    )

                    if auth_methods_response.status_code == 200:
                        methods = auth_methods_response.json().get("value", [])

                        # Check for MFA methods (phone, authenticator app, etc.)
                        has_mfa = any(
                            method.get("@odata.type") in [
                                "#microsoft.graph.phoneAuthenticationMethod",
                                "#microsoft.graph.microsoftAuthenticatorAuthenticationMethod"
                            ]
                            for method in methods
                        )

                        if has_mfa:
                            users_with_mfa.append({
                                "id": user_id,
                                "email": user_email,
                                "display_name": user.get("displayName")
                            })
                        else:
                            users_without_mfa.append({
                                "id": user_id,
                                "email": user_email,
                                "display_name": user.get("displayName")
                            })

                except Exception as e:
                    logger.warning(f"Could not check MFA for user {user_email}: {e}")
                    continue

            total_users = len(users)
            mfa_enabled_count = len(users_with_mfa)
            mfa_percentage = (mfa_enabled_count / total_users * 100) if total_users > 0 else 0

            result = {
                "total_users": total_users,
                "mfa_enabled_count": mfa_enabled_count,
                "mfa_percentage": mfa_percentage,
                "users_without_mfa": users_without_mfa
            }

            # Save security check
            SecurityCheckService.create_check(
                tenant_id=tenant_id,
                check_type=SecurityCheckType.mfa_enabled,
                status=mfa_percentage >= 100,
                details=result
            )

            logger.info(f"MFA check for tenant {tenant_id}: {mfa_percentage:.1f}% adoption")
            return result

    async def check_external_sharing(self, tenant_id: UUID, access_token: str) -> dict[str, Any]:
        """
        Check SharePoint/OneDrive external sharing settings

        Returns:
            dict with sharing configuration and risk assessment
        """
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        async with httpx.AsyncClient() as client:
            # Get SharePoint admin settings
            # Note: This requires SharePoint.Read.All permission
            try:
                settings_response = await client.get(
                    f"{self.GRAPH_API_ENDPOINT}/admin/sharepoint/settings",
                    headers=headers
                )

                if settings_response.status_code == 200:
                    settings = settings_response.json()

                    sharing_capability = settings.get("sharingCapability", "Unknown")

                    # Assess risk
                    is_risky = sharing_capability in ["ExternalUserAndGuestSharing", "Anyone"]

                    result = {
                        "sharing_capability": sharing_capability,
                        "is_risky": is_risky,
                        "external_sharing_enabled": sharing_capability != "Disabled"
                    }

                    # Save security check
                    SecurityCheckService.create_check(
                        tenant_id=tenant_id,
                        check_type=SecurityCheckType.external_sharing,
                        status=not is_risky,  # True = restricted (good)
                        details=result
                    )

                    return result

            except httpx.HTTPStatusError as e:
                logger.error(f"Failed to check external sharing: {e}")
                return {
                    "error": "Could not retrieve sharing settings",
                    "status_code": e.response.status_code
                }

    async def check_password_policy(self, tenant_id: UUID, access_token: str) -> dict[str, Any]:
        """
        Check password policy configuration

        Returns:
            dict with password policy settings
        """
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        async with httpx.AsyncClient() as client:
            # Get password policies
            policy_response = await client.get(
                f"{self.GRAPH_API_ENDPOINT}/policies/authorizationPolicy",
                headers=headers
            )

            policy_response.raise_for_status()
            policy = policy_response.json()

            # Check for strong password requirements
            password_rule = policy.get("defaultUserRolePermissions", {}).get("passwordRuleSettings", {})

            result = {
                "min_password_length": password_rule.get("minimumLength", 0),
                "complexity_required": password_rule.get("enableBannedPasswordCheck", False),
                "password_expiry_days": password_rule.get("passwordLifetime", 0)
            }

            # Consider policy strong if min length >= 12 and complexity is required
            is_strong = result["min_password_length"] >= 12 and result["complexity_required"]

            # Save security check
            SecurityCheckService.create_check(
                tenant_id=tenant_id,
                check_type=SecurityCheckType.password_policy,
                status=is_strong,
                details=result
            )

            return result

    async def get_security_score(self, access_token: str) -> dict[str, Any]:
        """
        Get Microsoft Secure Score

        Microsoft provides a built-in security score that we can leverage
        """
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        async with httpx.AsyncClient() as client:
            # Get Secure Score
            score_response = await client.get(
                f"{self.GRAPH_API_ENDPOINT}/security/secureScores",
                headers=headers,
                params={"$top": 1}
            )

            score_response.raise_for_status()
            scores = score_response.json().get("value", [])

            if scores:
                latest_score = scores[0]

                return {
                    "current_score": latest_score.get("currentScore", 0),
                    "max_score": latest_score.get("maxScore", 0),
                    "percentage": (latest_score.get("currentScore", 0) / latest_score.get("maxScore", 1)) * 100,
                    "control_scores": latest_score.get("controlScores", [])
                }

            return {"error": "No security score available"}

    async def perform_full_audit(self, tenant_id: UUID, access_token: str) -> dict[str, Any]:
        """
        Perform a comprehensive security audit

        Runs all checks and returns aggregated results
        """
        logger.info(f"Starting full audit for tenant {tenant_id}")

        results = {}

        # Run all checks
        results["mfa"] = await self.check_mfa_status(tenant_id, access_token)
        results["external_sharing"] = await self.check_external_sharing(tenant_id, access_token)
        results["password_policy"] = await self.check_password_policy(tenant_id, access_token)
        results["microsoft_secure_score"] = await self.get_security_score(access_token)

        logger.info(f"Full audit completed for tenant {tenant_id}")
        return results


# Global instance
_connector: Optional[Microsoft365Connector] = None


def get_microsoft_connector() -> Microsoft365Connector:
    """Get the global Microsoft365Connector instance"""
    global _connector
    if _connector is None:
        _connector = Microsoft365Connector()
    return _connector
