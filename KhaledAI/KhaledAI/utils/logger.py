"""
Advanced Logging System for Khaled AI
نظام تسجيل متقدم مع دعم العربية
"""

import logging
import os
from datetime import datetime
from pathlib import Path
from logging.handlers import RotatingFileHandler
import sys

class ArabicFormatter(logging.Formatter):
    """مُنسّق رسائل يدعم العربية"""

    def format(self, record):
        record.msg = str(record.msg)
        return super().format(record)

class KhaledLogger:
    """مدير السجلات الرئيسي"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.loggers = {}
        self.logs_dir = Path(__file__).parent.parent / "logs"
        self.logs_dir.mkdir(exist_ok=True)

        self._initialized = True

    def get_logger(self, name: str) -> logging.Logger:
        """الحصول على logger مخصص"""
        if name in self.loggers:
            return self.loggers[name]

        logger = logging.getLogger(f"KhaledAI.{name}")
        logger.setLevel(logging.DEBUG)

        # منع التكرار
        if not logger.handlers:
            # Handler للملف مع rotation
            file_handler = RotatingFileHandler(
                self.logs_dir / f"{name}.log",
                maxBytes=10*1024*1024,  # 10MB
                backupCount=5,
                encoding='utf-8'
            )
            file_handler.setLevel(logging.DEBUG)

            # Handler للكونسول
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(logging.INFO)

            # التنسيق
            formatter = ArabicFormatter(
                '%(asctime)s | %(name)s | %(levelname)s | %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )

            file_handler.setFormatter(formatter)
            console_handler.setFormatter(formatter)

            logger.addHandler(file_handler)
            logger.addHandler(console_handler)

        self.loggers[name] = logger
        return logger

    def log_command(self, source: str, command: str, result: str = ""):
        """تسجيل الأوامر"""
        logger = self.get_logger("commands")
        logger.info(f"SOURCE: {source} | COMMAND: {command} | RESULT: {result}")

    def log_security(self, event: str, details: str = ""):
        """تسجيل الأحداث الأمنية"""
        logger = self.get_logger("security")
        logger.warning(f"SECURITY EVENT: {event} | DETAILS: {details}")

    def log_error(self, component: str, error: str, traceback: str = ""):
        """تسجيل الأخطاء"""
        logger = self.get_logger("errors")
        logger.error(f"COMPONENT: {component} | ERROR: {error} | TRACEBACK: {traceback}")

# Singleton instance
khaled_logger = KhaledLogger()

def get_logger(name: str) -> logging.Logger:
    """دالة مساعدة للحصول على logger"""
    return khaled_logger.get_logger(name)
