@echo off
chcp 65001 >nul
title Khaled AI - Setup
color 0A

echo ╔══════════════════════════════════════════════════════════╗
echo ║                                                          ║
echo ║     🎙️  Khaled AI Desktop Agent - Setup                  ║
echo ║                                                          ║
echo ║     نظام خالد الذكي - تجهيز البيئة                        ║
echo ║                                                          ║
echo ╚══════════════════════════════════════════════════════════╝
echo.

echo [1/5] التحقق من Python 3.10 إلى 3.12...
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python غير مثبت!
    echo 📥 ثبّت Python 3.11 من: https://python.org
    pause
    exit /b 1
)
python -c "import sys; raise SystemExit(0 if (3,10) <= sys.version_info[:2] < (3,13) else 1)"
if errorlevel 1 (
    echo ❌ هذا المشروع يحتاج Python 3.10 أو 3.11 أو 3.12.
    python --version
    echo 📥 ثبّت Python 3.11 من: https://python.org
    pause
    exit /b 1
)
python --version
python -c "import struct; raise SystemExit(0 if struct.calcsize('P') == 8 else 1)"
if errorlevel 1 (
    echo ❌ يلزم Python بنواة 64-bit لتثبيت MediaPipe.
    pause
    exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
    echo إنشاء بيئة Python خاصة بالمشروع...
    python -m venv .venv
    if errorlevel 1 (
        echo ❌ تعذر إنشاء بيئة Python.
        pause
        exit /b 1
    )
)
set "PYTHON=.venv\Scripts\python.exe"
echo ✅ بيئة Python جاهزة
echo.

echo [2/5] ترقية pip داخل بيئة المشروع...
%PYTHON% -m pip install --upgrade pip
if errorlevel 1 (
    echo ❌ تعذرت ترقية pip.
    pause
    exit /b 1
)
echo.

echo [3/5] تثبيت المكتبات المطلوبة...
echo ⏳ قد يستغرق هذا بضع دقائق...
%PYTHON% -m pip install -r requirements.txt
if errorlevel 1 (
    echo ❌ فشل تثبيت المكتبات. لم يتم تخطي أي مكتبة.
    pause
    exit /b 1
)
%PYTHON% -c "import mediapipe as mp, cv2, pyaudio, speech_recognition, pyautogui; assert hasattr(mp, 'solutions') and hasattr(mp.solutions, 'hands'); print('✅ فحص الصوت والكاميرا والتحكم باليد نجح')"
if errorlevel 1 (
    echo ❌ التثبيت انتهى لكن فحص MediaPipe أو الصوت أو التحكم فشل.
    echo 📋 شغل health_check.py وانسخ رسالة الخطأ للمساعدة في التشخيص.
    pause
    exit /b 1
)
echo.

echo [4/5] إنشاء المجلدات...
if not exist "logs" mkdir logs
if not exist "data" mkdir data
if not exist "recordings" mkdir recordings
if not exist "screenshots" mkdir screenshots
if not exist "photos" mkdir photos
echo ✅ تم إنشاء المجلدات
echo.

echo [5/5] إعداد ملف .env...
if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo ✅ تم إنشاء .env بقيم فارغة/توضيحية.
    echo 📝 أضف بيانات Telegram وGemini محلياً إلى .env قبل تشغيل الخدمات.
) else (
    echo ✅ ملف الإعدادات المحلي موجود؛ سيبقى دون تعديل.
)
echo.

echo ╔══════════════════════════════════════════════════════════╗
echo ║  ✅ اكتمل تثبيت المكتبات المطلوبة!                         ║
echo ║                                                          ║
echo ║  لتشغيل النظام:                                          ║
echo ║     1. شغل: run.bat                                      ║
echo ║     2. أو: .venv\Scripts\python.exe app.py               ║
echo ║                                                          ║
echo ╚══════════════════════════════════════════════════════════╝
echo.
pause
