"""GDPR Scanner services for Zen-IT Platform"""

from .gdpr_detector import GDPRDetector, get_gdpr_detector, SensitiveDataDetection

__all__ = ["GDPRDetector", "get_gdpr_detector", "SensitiveDataDetection"]
