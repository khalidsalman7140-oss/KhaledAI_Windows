@echo off
chcp 65001 >nul
title Khaled AI - Desktop Agent
color 0B

echo ╔══════════════════════════════════════════════════════════╗
echo ║                                                          ║
echo ║     🎙️  Khaled AI Desktop Agent                          ║
echo ║                                                          ║
echo ║     نظام خالد الذكي للتحكم بسطح المكتب                   ║
echo ║                                                          ║
echo ║     المالك: الباش مهندس خالد سلمان                        ║
echo ║     © 2027 جميع الحقوق محفوظة                            ║
echo ║                                                          ║
echo ╚══════════════════════════════════════════════════════════╝
echo.

if not exist ".venv\Scripts\python.exe" (
    echo ❌ شغل setup_windows.bat أولاً لتثبيت كل المتطلبات.
    pause
    exit /b 1
)

echo 🚀 جاري تشغيل النظام...
echo.

.venv\Scripts\python.exe app.py

if errorlevel 1 (
    echo.
    echo ❌ حدث خطأ في تشغيل النظام
    echo 📦 تأكد من تشغيل setup_windows.bat أولاً
    echo.
    pause
)
