"""
SQLite Database Manager for Khaled AI
مدير قاعدة البيانات
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
from contextlib import contextmanager

from ..utils.logger import get_logger

logger = get_logger("database")

class DatabaseManager:
    """مدير قاعدة البيانات الرئيسي"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.db_path = Path(__file__).parent.parent / "data" / "khaled_ai.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._init_database()
        self._initialized = True
        logger.info("Database initialized successfully")

    @contextmanager
    def get_connection(self):
        """الحصول على اتصال بقاعدة البيانات"""
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            conn.close()

    def _init_database(self):
        """إنشاء الجداول المطلوبة"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("CREATE TABLE IF NOT EXISTS commands (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, source TEXT NOT NULL, command_text TEXT NOT NULL, intent TEXT, entities TEXT, status TEXT, result TEXT, execution_time REAL)")

            cursor.execute("CREATE TABLE IF NOT EXISTS security_events (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, event_type TEXT NOT NULL, source TEXT, details TEXT, severity TEXT DEFAULT 'INFO')")

            cursor.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT)")

            cursor.execute("CREATE TABLE IF NOT EXISTS system_state (id INTEGER PRIMARY KEY CHECK (id = 1), state TEXT, active_services TEXT, last_wake TEXT, updated_at TEXT)")

            cursor.execute("CREATE TABLE IF NOT EXISTS indexed_files (id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT UNIQUE, name TEXT, file_type TEXT, size INTEGER, modified_date TEXT, indexed_at TEXT)")

            conn.commit()
            logger.info("Database tables created/verified")

    def log_command(self, source: str, command: str, intent: str = "", entities: Dict = None, status: str = "SUCCESS", result: str = "", execution_time: float = 0):
        """تسجيل أمر جديد"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO commands (timestamp, source, command_text, intent, entities, status, result, execution_time) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (datetime.now().isoformat(), source, command, intent, json.dumps(entities or {}, ensure_ascii=False), status, result, execution_time))

    def log_security_event(self, event_type: str, source: str = "", details: str = "", severity: str = "INFO"):
        """تسجيل حدث أمني"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO security_events (timestamp, event_type, source, details, severity) VALUES (?, ?, ?, ?, ?)", (datetime.now().isoformat(), event_type, source, details, severity))

    def get_setting(self, key: str, default: Any = None) -> Any:
        """الحصول على إعداد"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row['value'] if row else default

    def set_setting(self, key: str, value: Any):
        """حفظ إعداد"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, ?)", (key, json.dumps(value, ensure_ascii=False), datetime.now().isoformat()))

    def get_recent_commands(self, limit: int = 50) -> List[Dict]:
        """الحصول على الأوامر الأخيرة"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM commands ORDER BY timestamp DESC LIMIT ?", (limit,))
            return [dict(row) for row in cursor.fetchall()]

    def update_system_state(self, state: str, active_services: List[str] = None):
        """تحديث حالة النظام"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT OR REPLACE INTO system_state (id, state, active_services, last_wake, updated_at) VALUES (1, ?, ?, ?, ?)", (state, json.dumps(active_services or [], ensure_ascii=False), datetime.now().isoformat(), datetime.now().isoformat()))

# Singleton
db_manager = DatabaseManager()
