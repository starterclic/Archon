"""
GDPR Scanner - Sensitive Data Detector

Uses AI (Vision + NLP) to detect sensitive personal data in files.
Detects: passports, ID cards, credit cards, health data, SSN, etc.
"""

import base64
import logging
import mimetypes
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional
from uuid import UUID

import httpx
from anthropic import Anthropic
from openai import OpenAI

from ...config import get_config
from ...models import GDPRScanResult
from ..database import get_db_client

logger = logging.getLogger(__name__)


@dataclass
class SensitiveDataDetection:
    """Result of a sensitive data detection"""
    file_path: str
    data_types: list[str]  # e.g., ["passport", "credit_card"]
    risk_level: str  # low, medium, high, critical
    is_public: bool
    confidence: float
    details: dict[str, Any]


class GDPRDetector:
    """Service for detecting GDPR-sensitive data"""

    # Regex patterns for quick text-based detection
    PATTERNS = {
        "credit_card": r'\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13}|6(?:011|5[0-9]{2})[0-9]{12})\b',
        "ssn": r'\b\d{3}-\d{2}-\d{4}\b',
        "email": r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        "phone_fr": r'\b(?:0[1-9](?:[\s.-]?\d{2}){4})\b',
        "iban": r'\b[A-Z]{2}\d{2}[A-Z0-9]{1,30}\b'
    }

    # File types that can contain PII
    SCANNABLE_EXTENSIONS = {
        ".pdf", ".jpg", ".jpeg", ".png", ".docx", ".xlsx",
        ".txt", ".csv", ".json", ".xml"
    }

    def __init__(self):
        self.config = get_config()
        self.openai_client = None
        self.anthropic_client = None

        # Initialize AI clients if keys are available
        if self.config.openai_api_key:
            self.openai_client = OpenAI(api_key=self.config.openai_api_key)

        if self.config.anthropic_api_key:
            self.anthropic_client = Anthropic(api_key=self.config.anthropic_api_key)

    async def scan_file(self, file_path: str, file_content: bytes, is_public: bool = False) -> Optional[SensitiveDataDetection]:
        """
        Scan a single file for sensitive data

        Args:
            file_path: Path to the file
            file_content: File content as bytes
            is_public: Whether the file is publicly accessible

        Returns:
            SensitiveDataDetection if sensitive data found, None otherwise
        """
        file_ext = Path(file_path).suffix.lower()

        # Skip unscannable files
        if file_ext not in self.SCANNABLE_EXTENSIONS:
            return None

        # Detect MIME type
        mime_type, _ = mimetypes.guess_type(file_path)

        detected_types = []
        confidence = 0.0
        details = {}

        # For images, use Vision AI
        if mime_type and mime_type.startswith("image/"):
            result = await self._scan_image_with_ai(file_content, mime_type)
            if result:
                detected_types = result["data_types"]
                confidence = result["confidence"]
                details = result["details"]

        # For text files, use regex + NLP
        elif file_ext in [".txt", ".csv", ".json", ".xml"]:
            result = self._scan_text_with_regex(file_content.decode("utf-8", errors="ignore"))
            if result:
                detected_types = result["data_types"]
                confidence = result["confidence"]
                details = result["details"]

        # For PDFs and Office docs, extract text then scan
        elif file_ext in [".pdf", ".docx", ".xlsx"]:
            text = await self._extract_text_from_document(file_content, file_ext)
            if text:
                result = self._scan_text_with_regex(text)
                if result:
                    detected_types = result["data_types"]
                    confidence = result["confidence"]
                    details = result["details"]

        # If sensitive data detected
        if detected_types:
            # Determine risk level
            risk_level = self._assess_risk_level(detected_types, is_public)

            return SensitiveDataDetection(
                file_path=file_path,
                data_types=detected_types,
                risk_level=risk_level,
                is_public=is_public,
                confidence=confidence,
                details=details
            )

        return None

    async def _scan_image_with_ai(self, image_content: bytes, mime_type: str) -> Optional[dict]:
        """
        Scan an image using Vision AI to detect sensitive documents

        Uses Claude Sonnet 4 or GPT-4o Vision
        """
        if not self.anthropic_client and not self.openai_client:
            logger.warning("No AI client available for image scanning")
            return None

        # Convert image to base64
        image_base64 = base64.b64encode(image_content).decode("utf-8")

        prompt = """Analyze this image and detect if it contains any of the following sensitive personal data:

1. Passport
2. National ID card (carte d'identité)
3. Driver's license
4. Credit/debit card
5. Health insurance card (carte vitale)
6. Social security number
7. Bank account information (RIB, IBAN)
8. Medical records

Respond in JSON format:
{
  "contains_sensitive_data": true/false,
  "data_types": ["passport", "credit_card", ...],
  "confidence": 0.0-1.0,
  "details": "Brief description of what you see"
}

Be precise. Only flag data if you're confident it's real personal data."""

        try:
            # Try Claude first (better vision)
            if self.anthropic_client:
                response = self.anthropic_client.messages.create(
                    model="claude-sonnet-4-20250514",
                    max_tokens=1024,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "image",
                                    "source": {
                                        "type": "base64",
                                        "media_type": mime_type,
                                        "data": image_base64
                                    }
                                },
                                {
                                    "type": "text",
                                    "text": prompt
                                }
                            ]
                        }
                    ]
                )

                # Parse response
                import json
                result = json.loads(response.content[0].text)

                if result.get("contains_sensitive_data"):
                    return {
                        "data_types": result.get("data_types", []),
                        "confidence": result.get("confidence", 0.9),
                        "details": {"description": result.get("details", "")}
                    }

            # Fallback to OpenAI
            elif self.openai_client:
                response = self.openai_client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": prompt
                                },
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:{mime_type};base64,{image_base64}"
                                    }
                                }
                            ]
                        }
                    ],
                    max_tokens=1024
                )

                import json
                result = json.loads(response.choices[0].message.content)

                if result.get("contains_sensitive_data"):
                    return {
                        "data_types": result.get("data_types", []),
                        "confidence": result.get("confidence", 0.9),
                        "details": {"description": result.get("details", "")}
                    }

        except Exception as e:
            logger.error(f"Error scanning image with AI: {e}")

        return None

    def _scan_text_with_regex(self, text: str) -> Optional[dict]:
        """
        Scan text content using regex patterns

        Fast detection for common patterns like credit cards, SSN, IBAN
        """
        detected_types = []
        matches = {}

        for data_type, pattern in self.PATTERNS.items():
            found = re.findall(pattern, text, re.IGNORECASE)
            if found:
                detected_types.append(data_type)
                matches[data_type] = len(found)

        if detected_types:
            return {
                "data_types": detected_types,
                "confidence": 0.95,  # Regex is very accurate
                "details": {"matches": matches}
            }

        return None

    async def _extract_text_from_document(self, content: bytes, file_ext: str) -> Optional[str]:
        """
        Extract text from PDF or Office documents

        For MVP, we can use simple text extraction. Later, add OCR.
        """
        # For now, return None. In production, use:
        # - PyPDF2 for PDFs
        # - python-docx for Word
        # - openpyxl for Excel
        # - Tesseract OCR for scanned documents

        logger.warning(f"Text extraction not yet implemented for {file_ext}")
        return None

    def _assess_risk_level(self, data_types: list[str], is_public: bool) -> str:
        """
        Assess the risk level based on data type and accessibility

        Returns: "low", "medium", "high", or "critical"
        """
        # Critical: highly sensitive data in public location
        critical_types = {"passport", "id_card", "ssn", "health_card", "medical_record"}

        if is_public and any(dt in critical_types for dt in data_types):
            return "critical"

        # High: highly sensitive data in private location
        if any(dt in critical_types for dt in data_types):
            return "high"

        # Medium: financial data or any data in public
        if is_public or "credit_card" in data_types or "iban" in data_types:
            return "medium"

        return "low"

    async def scan_tenant_files(self, tenant_id: UUID, file_paths: list[tuple[str, bytes, bool]]) -> list[GDPRScanResult]:
        """
        Scan multiple files for a tenant

        Args:
            tenant_id: Tenant UUID
            file_paths: List of (path, content, is_public) tuples

        Returns:
            List of GDPR scan results
        """
        results = []

        for file_path, content, is_public in file_paths:
            detection = await self.scan_file(file_path, content, is_public)

            if detection:
                # Save to database
                client = get_db_client()

                data = {
                    "tenant_id": str(tenant_id),
                    "file_path": detection.file_path,
                    "file_type": ", ".join(detection.data_types),
                    "risk_level": detection.risk_level,
                    "is_public": detection.is_public,
                    "detected_data_types": detection.data_types,
                    "recommendation": self._generate_recommendation(detection),
                    "status": "pending"
                }

                response = client.table("zen_it_gdpr_scans").insert(data).execute()
                results.append(GDPRScanResult(**response.data[0]))

                logger.info(
                    f"GDPR violation detected: {detection.file_path} "
                    f"({', '.join(detection.data_types)}) - {detection.risk_level} risk"
                )

        return results

    def _generate_recommendation(self, detection: SensitiveDataDetection) -> str:
        """Generate a user-friendly recommendation"""
        if detection.is_public and detection.risk_level == "critical":
            return (
                f"⚠️ URGENT : Ce fichier contient des données très sensibles "
                f"({', '.join(detection.data_types)}) et est accessible publiquement. "
                f"Déplacez-le immédiatement dans un dossier privé ou supprimez-le."
            )
        elif detection.is_public:
            return (
                f"Ce fichier contient des données sensibles et est accessible à tous. "
                f"Il devrait être dans un dossier privé."
            )
        else:
            return (
                f"Ce fichier contient des données sensibles. "
                f"Assurez-vous qu'il est bien protégé et supprimez-le si inutile."
            )


# Global instance
_detector: Optional[GDPRDetector] = None


def get_gdpr_detector() -> GDPRDetector:
    """Get the global GDPRDetector instance"""
    global _detector
    if _detector is None:
        _detector = GDPRDetector()
    return _detector
