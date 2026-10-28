#!/usr/bin/env python3
"""
Health Check for Khaled AI Desktop Agent
فحص صحة النظام
"""

import sys
import os
import socket
import importlib
from pathlib import Path

def check_python():
    """فحص Python"""
    print("🐍 Python:", end=" ")
    version = sys.version_info
    if version.major == 3 and 10 <= version.minor <= 12:
        print(f"✅ {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print(f"❌ {version.major}.{version.minor} (المطلوب Python 3.10 إلى 3.12)")
        return False

def check_libraries():
    """فحص المكتبات"""
    print("\n📚 المكتبات:")
    libraries = [
        ("PyQt6", "PyQt6"),
        ("speech_recognition", "SpeechRecognition"),
        ("pyttsx3", "pyttsx3"),
        ("pyautogui", "PyAutoGUI"),
        ("cv2", "opencv-python"),
        ("mediapipe", "mediapipe"),
        ("pyaudio", "PyAudio"),
        ("psutil", "psutil"),
        ("pygetwindow", "pygetwindow"),
        ("pynput", "pynput"),
        ("telegram", "python-telegram-bot"),
        ("google.genai", "google-genai"),
        ("dotenv", "python-dotenv"),
    ]

    all_ok = True
    for module, package in libraries:
        try:
            importlib.import_module(module)
            print(f"   ✅ {package}")
        except ImportError:
            print(f"   ❌ {package}")
            all_ok = False

    return all_ok

def check_microphone():
    """فحص الميكروفون"""
    if os.name != "nt":
        print("🎤 الميكروفون: SKIP (يتطلب اختباراً على Windows)")
        return None
    print("\n🎤 الميكروفون:", end=" ")
    try:
        import pyaudio
        import speech_recognition as sr
        audio = pyaudio.PyAudio()
        mics = []
        for i in range(audio.get_device_count()):
            device_info = audio.get_device_info_by_index(i)
            if device_info.get('maxInputChannels') > 0:
                mics.append(device_info)
        try:
            default_input = audio.get_default_input_device_info()
        except Exception:
            default_input = None
        audio.terminate()

        if mics:
            print(f"تم العثور على {len(mics)} جهاز/أجهزة إدخال.")
        else:
            print("❌ لم يتم العثور على ميكروفون")
            return False

        if default_input:
            print(
                "   الافتراضي: "
                f"{default_input.get('name')} "
                f"({int(default_input.get('defaultSampleRate', 0))} Hz)"
            )
        else:
            print("   ❌ Windows لم يحدد ميكروفوناً افتراضياً.")
            return False

        # Exercise the same default-device path used by the app. Do not force
        # 16 kHz here; the recognizer resamples only when using Vosk.
        recognizer = sr.Recognizer()
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.3)
        print("   ✅ أمكن فتح الميكروفون الافتراضي.")
        return True
    except Exception as e:
        print(f"❌ خطأ: {e}")
        return False

def check_camera():
    """فحص الكاميرا"""
    if os.name != "nt":
        print("📷 الكاميرا: SKIP (يتطلب اختباراً على Windows)")
        return None
    print("\n📷 الكاميرا:", end=" ")
    try:
        import cv2
        cameras = []
        for i in range(5):
            cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
            if cap.isOpened():
                cameras.append(i)
            cap.release()

        if cameras:
            print(f"✅ {len(cameras)} كاميرا (الفهارس: {cameras})")
            return True
        else:
            print("❌ لم يتم العثور على كاميرا")
            return False
    except Exception as e:
        print(f"❌ خطأ: {e}")
        return False

def check_internet():
    """فحص الإنترنت"""
    print("\n🌐 الإنترنت:", end=" ")
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=3)
        print("✅ متصل")
        return True
    except OSError:
        print("❌ غير متصل")
        return False

def check_env():
    """Check only whether a local configuration file exists; never read secrets."""
    env_path = Path(__file__).parent / ".env"
    if env_path.is_file():
        print("\n🔐 الإعدادات: يوجد ملف .env محلي؛ تحقق من قيمه بنفسك دون طباعتها.")
        return True
    print("\n🔐 الإعدادات: لا يوجد .env؛ انسخ .env.example محلياً واضبط القيم.")
    return None

def check_directories():
    """فحص المجلدات"""
    print("\n📁 المجلدات:")
    dirs = ["logs", "data", "recordings", "screenshots", "photos"]
    all_ok = True
    for d in dirs:
        path = Path(__file__).parent / d
        if path.exists():
            print(f"   ✅ {d}")
        else:
            print(f"   ❌ {d} (سيتم إنشاؤه تلقائياً)")
            all_ok = False
    return all_ok

def main():
    """الفحص الرئيسي"""
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║                                                          ║
    ║     🏥  Khaled AI - Health Check                         ║
    ║                                                          ║
    ║     فحص صحة النظام                                       ║
    ║                                                          ║
    ╚══════════════════════════════════════════════════════════╝
    """)

    results = []

    results.append(("Python", check_python()))
    results.append(("المكتبات", check_libraries()))
    results.append(("الميكروفون", check_microphone()))
    results.append(("الكاميرا", check_camera()))
    results.append(("الإنترنت", check_internet()))
    results.append(("ملف .env", check_env()))
    results.append(("المجلدات", check_directories()))

    print("\n" + "="*50)
    print("📊 ملخص الفحص:")
    print("="*50)

    passed = sum(1 for _, r in results if r)
    total = len(results)

    for name, result in results:
        status = "✅" if result else "❌"
        print(f"{status} {name}")

    skipped = sum(1 for _, result in results if result is None)
    print(f"\nالنتيجة: {passed}/{total} ناجحة، {skipped} مؤجلة لاختبار Windows")

    if passed + skipped == total:
        print("\nاكتملت الفحوص المتاحة في هذه البيئة.")
        print("شغل run.bat على Windows بعد تثبيت الإعدادات.")
    else:
        print("\n⚠️ يرجى تثبيت المتطلبات أو إصلاح المشاكل أعلاه")
        print("شغل: setup_windows.bat للتجهيز")

    return 0 if passed + skipped == total else 1

if __name__ == "__main__":
    raise SystemExit(main())
