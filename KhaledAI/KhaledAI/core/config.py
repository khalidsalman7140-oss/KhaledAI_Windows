"""
Khaled AI Desktop Agent - Configuration
نظام خالد الذكي للتحكم بسطح المكتب
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# مسار المشروع ثابت بالنسبة إلى هذا الملف، فلا يعتمد تحميل الإعدادات على
# مجلد العمل الذي اختير عند تشغيل الاختصار أو التطبيق.
_config_path = Path(__file__).resolve()
BASE_DIR = next(
    (parent for parent in _config_path.parents if (parent / "app.py").is_file()),
    _config_path.parents[2],
)
load_dotenv(BASE_DIR / ".env")

# المسارات الأساسية
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
RECORDINGS_DIR = BASE_DIR / "recordings"
SCREENSHOTS_DIR = BASE_DIR / "screenshots"
PHOTOS_DIR = BASE_DIR / "photos"
ASSETS_DIR = BASE_DIR / "assets"

# إنشاء المجلدات إذا لم تكن موجودة
for dir_path in [DATA_DIR, LOGS_DIR, RECORDINGS_DIR, SCREENSHOTS_DIR, PHOTOS_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)

# إعدادات النظام
SYSTEM_NAME = "Khaled AI Desktop Agent"
SYSTEM_VERSION = "1.0.0"
OWNER_NAME = "الباش مهندس خالد سلمان"
OWNER_TITLE = "CEO & Founder"
COPYRIGHT = "© 2027 الباش مهندس خالد سلمان — جميع الحقوق محفوظة"
CONTACT_INFO = "+967 783 701 365"

# إعدادات الصوت
WAKE_WORD = "يا خالد"
SAMPLE_RATE = 16000
CHUNK_SIZE = 1024
_vosk_path = Path(os.getenv("VOSK_MODEL_PATH", str(DATA_DIR / "models" / "vosk-ar")))
VOSK_MODEL_PATH = str(_vosk_path if _vosk_path.is_absolute() else BASE_DIR / _vosk_path)

def _read_credential(name: str) -> str:
    """Treat untouched example values as unset configuration."""
    value = os.getenv(name, "").strip()
    if value.lower().startswith(("your_", "replace_", "paste_")):
        return ""
    return value


# إعدادات Telegram
TELEGRAM_BOT_TOKEN = _read_credential("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = _read_credential("TELEGRAM_CHAT_ID")
TELEGRAM_ALLOWED_USERS = {
    user_id.strip()
    for user_id in os.getenv("TELEGRAM_ALLOWED_USERS", "").split(",")
    if user_id.strip()
}

# إعدادات Gemini AI
GEMINI_API_KEY = _read_credential("GEMINI_API_KEY")

# إعدادات الأمان
SECURITY_ENABLED = True
CONFIRMATION_REQUIRED = ["delete", "shutdown", "restart", "format"]

# حالات النظام
class SystemState:
    SLEEPING = "SLEEPING"
    LISTENING = "LISTENING"
    PROCESSING = "PROCESSING"
    EXECUTING = "EXECUTING"
    SPEAKING = "SPEAKING"
    ERROR = "ERROR"

# حالات الخدمات
class ServiceStatus:
    AVAILABLE = "AVAILABLE"
    ERROR = "ERROR"
    PERMISSION_REQUIRED = "PERMISSION REQUIRED"
    RECOVERING = "RECOVERING"
    DISABLED = "DISABLED"
