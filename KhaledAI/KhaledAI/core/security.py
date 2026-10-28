"""
Security Layer
طبقة الأمان
"""

import hashlib
import time
from typing import Optional, List
from datetime import datetime, timedelta

from ..core.database import db_manager
from ..utils.logger import get_logger

logger = get_logger("security")

class SecurityManager:
    """مدير الأمان"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.failed_attempts = {}
        self.blocked_ips = {}
        self.max_attempts = 3
        self.block_duration = 300  # 5 دقائق

        self._initialized = True
        logger.info("Security Manager initialized")

    def is_command_allowed(self, command: str, source: str) -> bool:
        """التحقق من أن الأمر مسموح"""
        # قائمة الأوامر المحظورة
        blocked_keywords = [
            "format", "fdisk", "del /f", "rmdir /s",
            "reg delete", "net user", "net localgroup"
        ]

        command_lower = command.lower()

        for keyword in blocked_keywords:
            if keyword in command_lower:
                logger.warning(f"Blocked dangerous command: {command}")
                db_manager.log_security_event(
                    "BLOCKED_COMMAND",
                    source,
                    command,
                    "HIGH"
                )
                return False

        return True

    def requires_confirmation(self, command: str) -> bool:
        """التحقق مما إذا كان الأمر يحتاج تأكيد"""
        confirmation_keywords = [
            "احذف", "امسح", "delete", "shutdown", "restart",
            "اطفي", "اغلق الجهاز", "format"
        ]

        command_lower = command.lower()
        return any(kw in command_lower for kw in confirmation_keywords)

    def check_rate_limit(self, source: str) -> bool:
        """التحقق من حد المعدل"""
        now = time.time()

        # تنظيف المحاولات القديمة
        if source in self.failed_attempts:
            self.failed_attempts[source] = [
                t for t in self.failed_attempts[source]
                if now - t < 60
            ]

        # التحقق من الحظر
        if source in self.blocked_ips:
            if now - self.blocked_ips[source] < self.block_duration:
                return False
            else:
                del self.blocked_ips[source]

        return True

    def record_failed_attempt(self, source: str):
        """تسجيل محاولة فاشلة"""
        now = time.time()

        if source not in self.failed_attempts:
            self.failed_attempts[source] = []

        self.failed_attempts[source].append(now)

        # حظر إذا تجاوز الحد
        if len(self.failed_attempts[source]) >= self.max_attempts:
            self.blocked_ips[source] = now
            logger.warning(f"Blocked source: {source}")
            db_manager.log_security_event(
                "RATE_LIMIT_EXCEEDED",
                source,
                f"Blocked for {self.block_duration} seconds",
                "MEDIUM"
            )

    def verify_telegram_user(self, chat_id: str) -> bool:
        """التحقق من مستخدم التيليجرام"""
        from ..core.config import TELEGRAM_CHAT_ID, TELEGRAM_ALLOWED_USERS

        chat_id_str = str(chat_id)

        if chat_id_str == str(TELEGRAM_CHAT_ID):
            return True

        if chat_id_str in TELEGRAM_ALLOWED_USERS:
            return True

        logger.warning(f"Unauthorized Telegram user: {chat_id}")
        db_manager.log_security_event(
            "UNAUTHORIZED_ACCESS",
            "telegram",
            f"Chat ID: {chat_id}",
            "HIGH"
        )
        return False

    def log_security_event(self, event_type: str, source: str, details: str, severity: str = "INFO"):
        """تسجيل حدث أمني"""
        db_manager.log_security_event(event_type, source, details, severity)
        logger.info(f"Security event: {event_type} from {source}")

# Singleton
security_manager = SecurityManager()
