#!/usr/bin/env python3
"""
Khaled AI Desktop Agent - Main Entry Point
نقطة التشغيل الرئيسية لنظام خالد الذكي

Owner: الباش مهندس خالد سلمان
Copyright: © 2027 الباش مهندس خالد سلمان — جميع الحقوق محفوظة
"""

import sys
import os
from pathlib import Path

# إضافة مسار المشروع
project_root = Path(__file__).resolve().parent
package_parent = project_root / "KhaledAI"
# The imported archive keeps the Python package one directory below the project
# root (KhaledAI/KhaledAI). Put its parent first so imports resolve consistently
# whether the app is launched from its folder or from a shortcut.
sys.path.insert(0, str(package_parent))
sys.path.insert(1, str(project_root))

def check_dependencies():
    """التحقق من المكتبات المطلوبة"""
    required = {
        'PyQt6': 'PyQt6',
        'speech_recognition': 'SpeechRecognition',
        'pyttsx3': 'pyttsx3',
        'pyautogui': 'PyAutoGUI',
        'cv2': 'opencv-python',
        'mediapipe': 'mediapipe',
        'pyaudio': 'PyAudio',
        'psutil': 'psutil',
        'pygetwindow': 'pygetwindow',
        'pynput': 'pynput',
        'telegram': 'python-telegram-bot',
        'google.genai': 'google-genai',
        'dotenv': 'python-dotenv',
    }

    missing = []

    for module, package in required.items():
        try:
            __import__(module)
        except ImportError:
            missing.append(package)

    if missing:
        print("❌ المكتبات التالية مفقودة:")
        for pkg in missing:
            print(f"   - {pkg}")
        print("\n📦 لتثبيتها، شغل:")
        print(f"   pip install {' '.join(missing)}")
        print("\nأو شغل: setup_windows.bat")
        return False

    return True

def main():
    """الدالة الرئيسية"""
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║                                                          ║
    ║     🎙️  Khaled AI Desktop Agent v1.0.0                  ║
    ║                                                          ║
    ║     نظام خالد الذكي للتحكم بسطح المكتب                   ║
    ║                                                          ║
    ║     المالك: الباش مهندس خالد سلمان                        ║
    ║     © 2027 جميع الحقوق محفوظة                            ║
    ║                                                          ║
    ╚══════════════════════════════════════════════════════════╝
    """)

    if os.name != "nt":
        print("❌ هذا التطبيق يحتاج Windows 10/11؛ لا يمكن تنفيذ تحكم سطح مكتب حقيقي داخل بيئة Linux.")
        return 2

    # التحقق من المكتبات
    print("🔍 جاري فحص المكتبات...")
    if not check_dependencies():
        return 1

    print("✅ جميع المكتبات متوفرة")

    # التحقق من ملف .env
    print("\n🔐 جاري فحص الإعدادات...")
    env_path = project_root / ".env"
    env_example = project_root / ".env.example"

    if not env_path.exists() and env_example.exists():
        print("⚠️  ملف .env غير موجود")
        print("📝 تم إنشاء .env من .env.example")
        import shutil
        shutil.copy(env_example, env_path)
        print("⚠️  يرجى تعديل .env وإضافة التوكنات الخاصة بك")

    # Load settings only after ensuring the local environment file exists.
    # Do not modify an existing .env file.
    from KhaledAI.core.config import DATA_DIR, LOGS_DIR, RECORDINGS_DIR, SCREENSHOTS_DIR, PHOTOS_DIR

    # إنشاء المجلدات المطلوبة
    print("📁 جاري إنشاء المجلدات...")
    for dir_path in [DATA_DIR, LOGS_DIR, RECORDINGS_DIR, SCREENSHOTS_DIR, PHOTOS_DIR]:
        dir_path.mkdir(parents=True, exist_ok=True)
        print(f"   ✅ {dir_path.name}")

    # بدء النظام
    print("\n🚀 جاري تشغيل النظام...")

    try:
        from KhaledAI.gui.dashboard import run_dashboard
        run_dashboard()
    except Exception as e:
        print(f"\n❌ خطأ في تشغيل النظام: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
