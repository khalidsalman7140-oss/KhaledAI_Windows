"""
Khaled AI Dashboard - Main GUI
لوحة التحكم الرئيسية
"""

import os
import sys
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QTextEdit, QTabWidget, QGridLayout,
    QScrollArea, QFrame, QSizePolicy, QMessageBox, QFileDialog,
    QProgressBar, QStatusBar, QSplitter
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject, QSize
from PyQt6.QtGui import QFont, QIcon, QPixmap, QPalette, QColor, QImage

# استيراد المكونات
from ..core.config import (
    BASE_DIR, SYSTEM_NAME, SYSTEM_VERSION, OWNER_NAME, COPYRIGHT,
    CONTACT_INFO, SystemState
)
from ..core.orchestrator import orchestrator, SystemState as OrchestratorState
from ..core.database import db_manager
from ..services.voice_service import voice_service, VoiceStatus
from ..services.camera_service import camera_service
from ..services.audio_recorder import audio_recorder
from ..services.screen_recorder import screen_recorder
from ..services.telegram_service import telegram_service
from ..controllers.mouse_keyboard import mouse_keyboard
from ..controllers.windows_controller import windows_controller
from ..utils.logger import get_logger

logger = get_logger("dashboard")

# إشارات مخصصة
class DashboardSignals(QObject):
    state_changed = pyqtSignal(str)
    command_received = pyqtSignal(str, str)
    response_received = pyqtSignal(str)
    log_message = pyqtSignal(str)

class KhaledDashboard(QMainWindow):
    """لوحة التحكم الرئيسية"""

    def __init__(self):
        super().__init__()

        self.signals = DashboardSignals()
        self.init_ui()
        self.setup_connections()
        self.start_services()

        logger.info("Dashboard initialized")

    def init_ui(self):
        """تهيئة الواجهة"""
        self.setWindowTitle(f"{SYSTEM_NAME} v{SYSTEM_VERSION}")
        self.setGeometry(100, 100, 1400, 900)

        # الألوان
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1a1a2e;
                color: #eee;
            }
            QPushButton {
                background-color: #16213e;
                color: #eee;
                border: 2px solid #0f3460;
                border-radius: 8px;
                padding: 12px 24px;
                font-size: 14px;
                font-weight: bold;
                min-height: 50px;
            }
            QPushButton:hover {
                background-color: #0f3460;
                border-color: #533483;
            }
            QPushButton:pressed {
                background-color: #533483;
            }
            QPushButton#emergency {
                background-color: #e94560;
                border-color: #c73650;
            }
            QPushButton#emergency:hover {
                background-color: #c73650;
            }
            QLabel {
                color: #eee;
                font-size: 14px;
            }
            QLabel#title {
                font-size: 24px;
                font-weight: bold;
                color: #533483;
            }
            QLabel#status {
                font-size: 16px;
                font-weight: bold;
                padding: 8px;
                border-radius: 4px;
            }
            QTextEdit {
                background-color: #16213e;
                color: #eee;
                border: 2px solid #0f3460;
                border-radius: 8px;
                padding: 8px;
                font-size: 13px;
            }
            QTabWidget::pane {
                background-color: #16213e;
                border: 2px solid #0f3460;
                border-radius: 8px;
            }
            QTabBar::tab {
                background-color: #0f3460;
                color: #eee;
                padding: 10px 20px;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
            }
            QTabBar::tab:selected {
                background-color: #533483;
            }
            QFrame#card {
                background-color: #16213e;
                border-radius: 12px;
                padding: 16px;
            }
        """)

        # الويدجت المركزي
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(16)
        main_layout.setContentsMargins(20, 20, 20, 20)

        # ===== الترويسة =====
        header = QHBoxLayout()

        title = QLabel(f"🎙️ {SYSTEM_NAME}")
        title.setObjectName("title")
        header.addWidget(title)

        header.addStretch()

        # حالة النظام
        self.status_label = QLabel("🔴 SLEEPING")
        self.status_label.setObjectName("status")
        self.status_label.setStyleSheet("background-color: #e94560; color: white;")
        header.addWidget(self.status_label)

        main_layout.addLayout(header)

        # ===== التبويبات =====
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # تبويب التحكم الرئيسي
        self.tabs.addTab(self.create_control_tab(), "🎮 التحكم")

        # تبويب الصوت
        self.tabs.addTab(self.create_voice_tab(), "🎤 الصوت")

        # تبويب الكاميرا
        self.tabs.addTab(self.create_camera_tab(), "📷 الكاميرا")

        # تبويب الملفات
        self.tabs.addTab(self.create_files_tab(), "📁 الملفات")

        # تبويب Telegram
        self.tabs.addTab(self.create_telegram_tab(), "📱 Telegram")

        # تبويب السجلات
        self.tabs.addTab(self.create_logs_tab(), "📋 السجلات")

        # تبويب المالك (Designer)
        self.tabs.addTab(self.create_owner_tab(), "👤 المالك")

        # ===== شريط الحالة =====
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("جاهز | " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

        # مؤقت تحديث الحالة
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_status)
        self.update_timer.start(1000)

    def create_control_tab(self) -> QWidget:
        """تبويب التحكم الرئيسي"""
        widget = QWidget()
        layout = QGridLayout(widget)
        layout.setSpacing(16)

        # الصف الأول - الأزرار الرئيسية
        row = 0

        # زر الماوس
        self.mouse_btn = QPushButton("🖱️ الماوس باليد")
        self.mouse_btn.clicked.connect(self.toggle_hand_control)
        layout.addWidget(self.mouse_btn, row, 0)

        # زر الكاميرا
        self.camera_btn = QPushButton("📷 التقط صورة")
        self.camera_btn.clicked.connect(self.take_photo)
        layout.addWidget(self.camera_btn, row, 1)

        # زر لقطة الشاشة
        self.screenshot_btn = QPushButton("📸 لقطة شاشة")
        self.screenshot_btn.clicked.connect(self.take_screenshot)
        layout.addWidget(self.screenshot_btn, row, 2)

        # زر الصوت
        self.voice_btn = QPushButton("🎤 ابدأ الاستماع")
        self.voice_btn.clicked.connect(self.toggle_voice)
        layout.addWidget(self.voice_btn, row, 3)

        row += 1

        # زر الكيبورد
        self.keyboard_btn = QPushButton("⌨️ اختبار الكتابة")
        self.keyboard_btn.clicked.connect(self.test_typing)
        layout.addWidget(self.keyboard_btn, row, 0)

        # زر الملفات
        self.files_btn = QPushButton("📁 فتح الملفات")
        self.files_btn.clicked.connect(self.open_files)
        layout.addWidget(self.files_btn, row, 1)

        # زر الموسيقى
        self.music_btn = QPushButton("🎵 تشغيل الموسيقى")
        self.music_btn.clicked.connect(self.play_music)
        layout.addWidget(self.music_btn, row, 2)

        # زر المتصفح
        self.browser_btn = QPushButton("🌐 فتح المتصفح")
        self.browser_btn.clicked.connect(self.open_browser)
        layout.addWidget(self.browser_btn, row, 3)

        row += 1

        # زر تسجيل الشاشة
        self.screen_record_btn = QPushButton("⏺️ تسجيل الشاشة")
        self.screen_record_btn.clicked.connect(self.toggle_screen_recording)
        layout.addWidget(self.screen_record_btn, row, 0)

        # زر تسجيل الصوت
        self.audio_record_btn = QPushButton("🎙️ تسجيل صوتي")
        self.audio_record_btn.clicked.connect(self.toggle_audio_recording)
        layout.addWidget(self.audio_record_btn, row, 1)

        # زر Telegram
        self.telegram_btn = QPushButton("📱 حالة Telegram")
        self.telegram_btn.clicked.connect(self.show_telegram_status)
        layout.addWidget(self.telegram_btn, row, 2)

        # زر الإعدادات
        self.settings_btn = QPushButton("⚙️ الإعدادات")
        self.settings_btn.clicked.connect(self.show_settings)
        layout.addWidget(self.settings_btn, row, 3)

        row += 1

        # ===== الإيقاف الطارئ =====
        self.emergency_btn = QPushButton("🛑 إيقاف طارئ")
        self.emergency_btn.setObjectName("emergency")
        self.emergency_btn.setMinimumHeight(80)
        self.emergency_btn.clicked.connect(self.emergency_stop)
        layout.addWidget(self.emergency_btn, row, 0, 1, 2)

        # زر الاستئناف
        self.resume_btn = QPushButton("▶️ استئناف")
        self.resume_btn.setMinimumHeight(80)
        self.resume_btn.clicked.connect(self.resume_system)
        self.resume_btn.setEnabled(False)
        layout.addWidget(self.resume_btn, row, 2, 1, 2)

        row += 1

        # ===== منطقة الأوامر السريعة =====
        commands_label = QLabel("أوامر سريعة:")
        layout.addWidget(commands_label, row, 0)

        row += 1

        # شريط الأوامر السريعة
        quick_commands = [
            ("افتح المفكرة", "افتح المفكرة"),
            ("افتح المتصفح", "افتح المتصفح"),
            ("التقط صورة", "التقط صورة"),
            ("خذ لقطة شاشة", "خذ لقطة شاشة"),
            ("ارفع الصوت", "ارفع الصوت"),
            ("اكتب مرحبا", "اكتب مرحبا بالعالم"),
        ]

        for i, (label, command) in enumerate(quick_commands):
            btn = QPushButton(label)
            btn.clicked.connect(lambda checked, cmd=command: self.execute_command(cmd))
            layout.addWidget(btn, row, i % 4)
            if i % 4 == 3:
                row += 1

        return widget

    def create_voice_tab(self) -> QWidget:
        """تبويب الصوت"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # حالة الصوت
        status_frame = QFrame()
        status_frame.setObjectName("card")
        status_layout = QHBoxLayout(status_frame)

        self.voice_status_label = QLabel("حالة الصوت: جاري الفحص...")
        self.voice_status_label.setWordWrap(True)
        status_layout.addWidget(self.voice_status_label)

        layout.addWidget(status_frame)

        # منطقة المحادثة
        chat_label = QLabel("المحادثة:")
        layout.addWidget(chat_label)

        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        layout.addWidget(self.chat_display)

        # منطقة إدخال نصي
        input_layout = QHBoxLayout()

        self.text_input = QTextEdit()
        self.text_input.setMaximumHeight(60)
        self.text_input.setPlaceholderText("اكتب أمراً هنا...")
        input_layout.addWidget(self.text_input)

        send_btn = QPushButton("إرسال")
        send_btn.clicked.connect(self.send_text_command)
        input_layout.addWidget(send_btn)

        layout.addLayout(input_layout)

        # أزرار التحكم بالصوت
        voice_controls = QHBoxLayout()

        test_voice_btn = QPushButton("🔊 اختبار الصوت")
        test_voice_btn.clicked.connect(self.test_voice)
        voice_controls.addWidget(test_voice_btn)

        mute_btn = QPushButton("🔇 كتم")
        mute_btn.clicked.connect(lambda: windows_controller.volume_mute())
        voice_controls.addWidget(mute_btn)

        vol_up_btn = QPushButton("🔊 رفع الصوت")
        vol_up_btn.clicked.connect(lambda: windows_controller.volume_up())
        voice_controls.addWidget(vol_up_btn)

        vol_down_btn = QPushButton("🔉 خفض الصوت")
        vol_down_btn.clicked.connect(lambda: windows_controller.volume_down())
        voice_controls.addWidget(vol_down_btn)

        layout.addLayout(voice_controls)

        return widget

    def create_camera_tab(self) -> QWidget:
        """تبويب الكاميرا"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # حالة الكاميرا
        self.camera_status_label = QLabel("حالة الكاميرا: جاري الفحص...")
        layout.addWidget(self.camera_status_label)

        # أزرار الكاميرا
        camera_controls = QHBoxLayout()

        take_photo_btn = QPushButton("📷 التقط صورة")
        take_photo_btn.clicked.connect(self.take_photo)
        camera_controls.addWidget(take_photo_btn)

        record_video_btn = QPushButton("🎥 سجل فيديو (30 ثانية)")
        record_video_btn.clicked.connect(self.record_video)
        camera_controls.addWidget(record_video_btn)

        stop_record_btn = QPushButton("⏹️ إيقاف التسجيل")
        stop_record_btn.clicked.connect(self.stop_recording)
        camera_controls.addWidget(stop_record_btn)

        layout.addLayout(camera_controls)

        # عرض آخر صورة
        self.last_photo_label = QLabel("لا توجد صور بعد")
        self.last_photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.last_photo_label.setMinimumHeight(400)
        layout.addWidget(self.last_photo_label)

        return widget

    def create_files_tab(self) -> QWidget:
        """تبويب الملفات"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # أزرار الملفات
        files_controls = QHBoxLayout()

        open_explorer_btn = QPushButton("📁 فتح المستكشف")
        open_explorer_btn.clicked.connect(lambda: windows_controller.open_application("explorer"))
        files_controls.addWidget(open_explorer_btn)

        search_files_btn = QPushButton("🔍 بحث عن ملفات")
        search_files_btn.clicked.connect(self.search_files)
        files_controls.addWidget(search_files_btn)

        open_photos_btn = QPushButton("🖼️ فتح الصور")
        open_photos_btn.clicked.connect(self.open_photos_folder)
        files_controls.addWidget(open_photos_btn)

        open_recordings_btn = QPushButton("🎬 فتح التسجيلات")
        open_recordings_btn.clicked.connect(self.open_recordings_folder)
        files_controls.addWidget(open_recordings_btn)

        layout.addLayout(files_controls)

        # قائمة الملفات الأخيرة
        files_label = QLabel("الملفات الأخيرة:")
        layout.addWidget(files_label)

        self.files_list = QTextEdit()
        self.files_list.setReadOnly(True)
        layout.addWidget(self.files_list)

        return widget

    def create_telegram_tab(self) -> QWidget:
        """تبويب Telegram"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # حالة Telegram
        self.telegram_status_label = QLabel("حالة Telegram: جاري الفحص...")
        layout.addWidget(self.telegram_status_label)

        # معلومات البوت
        info_frame = QFrame()
        info_frame.setObjectName("card")
        info_layout = QVBoxLayout(info_frame)

        bot_info = QLabel("""
📱 بوت Telegram: @DarAlArqambot

للتحكم عن بعد، أرسل رسالة إلى البوت:
• افتح المفكرة
• التقط صورة
• خذ لقطة شاشة
• اكتب [النص]
• وأكثر...

ملاحظة: يجب ضبط TELEGRAM_BOT_TOKEN و TELEGRAM_CHAT_ID في ملف .env
        """)
        bot_info.setWordWrap(True)
        info_layout.addWidget(bot_info)

        layout.addWidget(info_frame)

        # زر إعادة تشغيل Telegram
        restart_telegram_btn = QPushButton("🔄 إعادة تشغيل خدمة Telegram")
        restart_telegram_btn.clicked.connect(self.restart_telegram)
        layout.addWidget(restart_telegram_btn)

        return widget

    def create_logs_tab(self) -> QWidget:
        """تبويب السجلات"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # أزرار السجلات
        logs_controls = QHBoxLayout()

        refresh_btn = QPushButton("🔄 تحديث")
        refresh_btn.clicked.connect(self.refresh_logs)
        logs_controls.addWidget(refresh_btn)

        clear_btn = QPushButton("🗑️ مسح السجلات")
        clear_btn.clicked.connect(self.clear_logs)
        logs_controls.addWidget(clear_btn)

        export_btn = QPushButton("📤 تصدير")
        export_btn.clicked.connect(self.export_logs)
        logs_controls.addWidget(export_btn)

        layout.addLayout(logs_controls)

        # عرض السجلات
        self.logs_display = QTextEdit()
        self.logs_display.setReadOnly(True)
        layout.addWidget(self.logs_display)

        return widget

    def create_owner_tab(self) -> QWidget:
        """تبويب المالك (Designer/Owner)"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # بطاقة المالك
        owner_card = QFrame()
        owner_card.setObjectName("card")
        owner_card.setMaximumWidth(500)
        owner_layout = QVBoxLayout(owner_card)

        # صورة المالك
        self.owner_photo = QLabel()
        self.owner_photo.setFixedSize(200, 200)
        self.owner_photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.owner_photo.setStyleSheet("""
            QLabel {
                background-color: #0f3460;
                border-radius: 100px;
                border: 4px solid #533483;
            }
        """)

        # محاولة تحميل صورة المالك
        owner_image_path = Path(__file__).parent.parent / "assets" / "images" / "owner.jpg"
        if owner_image_path.exists():
            pixmap = QPixmap(str(owner_image_path))
            self.owner_photo.setPixmap(pixmap.scaled(200, 200, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            self.owner_photo.setText("👤")
            self.owner_photo.setStyleSheet("""
                QLabel {
                    background-color: #0f3460;
                    border-radius: 100px;
                    border: 4px solid #533483;
                    font-size: 80px;
                }
            """)

        owner_layout.addWidget(self.owner_photo, alignment=Qt.AlignmentFlag.AlignCenter)

        # اسم المالك
        owner_name = QLabel(OWNER_NAME)
        owner_name.setStyleSheet("font-size: 24px; font-weight: bold; color: #533483;")
        owner_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        owner_layout.addWidget(owner_name)

        # اللقب
        owner_title = QLabel("المهندس المطور والمالك")
        owner_title.setStyleSheet("font-size: 16px; color: #888;")
        owner_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        owner_layout.addWidget(owner_title)

        # معلومات الاتصال
        contact_label = QLabel(f"📞 {CONTACT_INFO}")
        contact_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        owner_layout.addWidget(contact_label)

        # حقوق النشر
        copyright_label = QLabel(COPYRIGHT)
        copyright_label.setStyleSheet("font-size: 12px; color: #666; margin-top: 20px;")
        copyright_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        copyright_label.setWordWrap(True)
        owner_layout.addWidget(copyright_label)

        layout.addWidget(owner_card)

        # معلومات النظام
        system_info = QLabel(f"""
نظام: {SYSTEM_NAME}
الإصدار: {SYSTEM_VERSION}
التاريخ: {datetime.now().strftime("%Y-%m-%d")}
        """)
        system_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        system_info.setStyleSheet("color: #888; margin-top: 20px;")
        layout.addWidget(system_info)

        return widget

    def setup_connections(self):
        """إعداد الاتصالات"""
        self.signals.state_changed.connect(self.update_state_display)
        self.signals.command_received.connect(self.display_command)
        self.signals.response_received.connect(self.display_response)
        self.signals.log_message.connect(self._append_log_message)

        # إشارات المنسق
        orchestrator.add_state_callback(self.on_state_changed)
        orchestrator.add_command_callback(self.on_command_received)
        orchestrator.add_response_callback(self.on_response_received)

        # إشارات الصوت
        voice_service.add_response_callback(self.on_voice_response)

    def start_services(self):
        """بدء الخدمات"""
        try:
            status = orchestrator.start()
            self.log_message(
                "بدأ مستمع الصوت؛ سيعيد المحاولة إذا لم يتوفر الميكروفون."
                if status["voice"] else "تعذر بدء مستمع الصوت."
            )
            self.log_message(
                "اتصل Telegram."
                if status["telegram"] else
                "Telegram غير متصل؛ أضف بياناته محلياً إلى .env ثم أعد تشغيل الخدمة."
            )
        except Exception as e:
            self.log_message(f"خطأ في بدء الخدمات: {e}")

    # ===== دوال Callback =====

    def on_state_changed(self, state):
        """عند تغيير حالة النظام"""
        state_str = state.value if hasattr(state, 'value') else str(state)
        self.signals.state_changed.emit(state_str)

    def on_command_received(self, command: str, source: str):
        """عند استلام أمر"""
        self.signals.command_received.emit(command, source)

    def on_response_received(self, response: str):
        """عند استلام رد"""
        self.signals.response_received.emit(response)

    def on_voice_response(self, text: str):
        """رد الصوت (fallback نصي)"""
        self.signals.response_received.emit(f"[صوت]: {text}")

    # ===== دوال تحديث الواجهة =====

    def update_state_display(self, state: str):
        """تحديث عرض الحالة"""
        colors = {
            "SLEEPING": ("#e94560", "🔴 SLEEPING"),
            "LISTENING": ("#00d9ff", "🎧 LISTENING"),
            "PROCESSING": ("#ffc107", "⚙️ PROCESSING"),
            "EXECUTING": ("#00ff88", "⚡ EXECUTING"),
            "SPEAKING": ("#9d4edd", "🔊 SPEAKING"),
        }

        color, text = colors.get(state, ("#666", state))
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"background-color: {color}; color: white; padding: 8px; border-radius: 4px;")

    def display_command(self, command: str, source: str):
        """عرض أمر في المحادثة"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.chat_display.append(f"<b>[{timestamp}] {source}:</b> {command}")

    def display_response(self, response: str):
        """عرض رد في المحادثة"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.chat_display.append(f"<b>[{timestamp}] خالد:</b> {response}")

    def log_message(self, message: str):
        """إضافة رسالة للسجلات"""
        self.signals.log_message.emit(message)

    def _append_log_message(self, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.logs_display.append(f"[{timestamp}] {message}")

    def update_status(self):
        """تحديث الحالة الدورية"""
        # تحديث شريط الحالة
        self.status_bar.showMessage(f"جاهز | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        # تحديث حالة الصوت
        voice_status = voice_service.get_status()
        voice_text = f"حالة الصوت: {voice_status.value}"
        if voice_status == VoiceStatus.ERROR and voice_service.last_error:
            voice_text += f" — {voice_service.last_error}"
        if voice_service.tts_arabic_available:
            voice_text += " | النطق العربي متاح"
        elif voice_service.tts_error:
            voice_text += f" | مشكلة النطق: {voice_service.tts_error}"
        self.voice_status_label.setText(voice_text)

        # تحديث حالة الكاميرا
        cam_status = camera_service.get_camera_status()
        cam_text = "متاحة" if cam_status["available"] else "غير متاحة"
        if cam_status["recording"]:
            cam_text += " | جاري التسجيل..."
        self.camera_status_label.setText(f"حالة الكاميرا: {cam_text}")

        # تحديث حالة Telegram
        tg_status = telegram_service.get_status()
        tg_text = "متصل" if tg_status["running"] else "غير متصل"
        self.telegram_status_label.setText(f"حالة Telegram: {tg_text}")

    # ===== دوال الأزرار =====

    def toggle_hand_control(self):
        """تبديل التحكم باليد"""
        if mouse_keyboard.is_hand_control_active():
            mouse_keyboard.stop_hand_control()
            self.mouse_btn.setText("🖱️ الماوس باليد")
            self.log_message("تم إيقاف التحكم باليد")
        else:
            if mouse_keyboard.start_hand_control():
                self.mouse_btn.setText("🖱️ إيقاف التحكم باليد")
                self.log_message("تم تفعيل التحكم باليد")
            else:
                reason = mouse_keyboard.last_error or "تحقق من الكاميرا وصلاحياتها"
                QMessageBox.warning(self, "تعذر تفعيل الماوس باليد", reason)

    def take_photo(self):
        """التقاط صورة"""
        self.log_message("جاري التقاط صورة...")
        photo_path = camera_service.take_photo()

        if photo_path:
            self.log_message(f"تم حفظ الصورة: {photo_path}")

            # عرض الصورة
            pixmap = QPixmap(photo_path)
            if not pixmap.isNull():
                self.last_photo_label.setPixmap(pixmap.scaled(400, 400, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

            # إرسال إلى Telegram
            if telegram_service.send_photo(photo_path, "📸 صورة من Khaled AI"):
                self.log_message("أُرسلت الصورة عبر Telegram")
            else:
                self.log_message("حُفظت الصورة؛ Telegram غير متصل أو فشل الإرسال")
        else:
            self.log_message("فشل التقاط الصورة")
            QMessageBox.warning(self, "خطأ", "لم أستطع التقاط الصورة")

    def take_screenshot(self):
        """لقطة شاشة"""
        self.log_message("جاري التقاط لقطة شاشة...")
        screenshot_path = windows_controller.take_screenshot()

        if screenshot_path:
            self.log_message(f"تم حفظ لقطة الشاشة: {screenshot_path}")
            if telegram_service.send_photo(screenshot_path, "📸 لقطة شاشة من Khaled AI"):
                self.log_message("أُرسلت لقطة الشاشة عبر Telegram")
            else:
                self.log_message("حُفظت لقطة الشاشة؛ Telegram غير متصل أو فشل الإرسال")
        else:
            self.log_message("فشل التقاط لقطة الشاشة")

    def toggle_voice(self):
        """تبديل الاستماع الصوتي"""
        if voice_service.is_listening:
            voice_service.stop_listening()
            self.voice_btn.setText("🎤 ابدأ الاستماع")
            self.log_message("تم إيقاف الاستماع")
        else:
            voice_service.start_continuous_listening(
                wake_callback=orchestrator.wake_up,
                command_callback=lambda cmd: orchestrator.process_command(cmd, "voice")
            )
            self.voice_btn.setText("🎤 إيقاف الاستماع")
            self.log_message("بدء الاستماع")

    def test_typing(self):
        """اختبار الكتابة"""
        text = "مرحباً من Khaled AI"
        mouse_keyboard.type_text(text)
        self.log_message(f"تم كتابة: {text}")

    def open_files(self):
        """فتح الملفات"""
        windows_controller.open_application("explorer")

    def play_music(self):
        """تشغيل الموسيقى"""
        self.execute_command("شغل الموسيقى")

    def open_browser(self):
        """فتح المتصفح"""
        windows_controller.open_application("chrome")

    def toggle_screen_recording(self):
        """تبديل تسجيل الشاشة"""
        if screen_recorder.is_recording:
            path = screen_recorder.stop_recording()
            self.screen_record_btn.setText("⏺️ تسجيل الشاشة")
            self.log_message(f"تم حفظ تسجيل الشاشة: {path}" if path else "توقف التسجيل لكن تعذر حفظ الملف")
        else:
            path = screen_recorder.start_recording(30)
            if path:
                self.screen_record_btn.setText("⏹️ إيقاف التسجيل")
                self.log_message(f"بدأ تسجيل الشاشة: {path}")
            else:
                self.log_message("فشل بدء تسجيل الشاشة")

    def toggle_audio_recording(self):
        """تبديل التسجيل الصوتي"""
        if audio_recorder.is_recording:
            path = audio_recorder.stop_recording()
            self.audio_record_btn.setText("🎙️ تسجيل صوتي")
            self.log_message(f"تم حفظ التسجيل الصوتي: {path}" if path else "توقف التسجيل لكن تعذر حفظ الملف")
        else:
            path = audio_recorder.start_recording(30)
            if path:
                self.audio_record_btn.setText("⏹️ إيقاف التسجيل")
                self.log_message(f"بدأ التسجيل الصوتي: {path}")
            else:
                self.log_message("فشل بدء التسجيل الصوتي")

    def show_telegram_status(self):
        """عرض حالة Telegram"""
        status = telegram_service.get_status()
        QMessageBox.information(self, "حالة Telegram", f"""
الحالة: {'متصل' if status['running'] else 'غير متصل'}
مُهيأ: {'نعم' if status['configured'] else 'لا'}
        """)

    def show_settings(self):
        """عرض الإعدادات"""
        QMessageBox.information(
            self,
            "الإعدادات",
            "تُقرأ إعدادات Telegram وGemini من ملف .env في مجلد المشروع.\n"
            f"المسار: {BASE_DIR / '.env'}\n"
            "لا تضع المفاتيح في المحادثة أو داخل ملفات ZIP المشتركة. "
            "أعد تشغيل التطبيق بعد تعديل الإعدادات.",
        )

    def emergency_stop(self):
        """الإيقاف الطارئ"""
        orchestrator.emergency_stop_all()
        self.emergency_btn.setEnabled(False)
        self.resume_btn.setEnabled(True)
        self.log_message("🛑 تم تفعيل الإيقاف الطارئ")

    def resume_system(self):
        """استئناف النظام"""
        orchestrator.resume()
        self.emergency_btn.setEnabled(True)
        self.resume_btn.setEnabled(False)
        self.log_message("▶️ تم استئناف النظام")

    def execute_command(self, command: str):
        """تنفيذ أمر من الواجهة"""
        self.log_message(f"تنفيذ: {command}")
        threading.Thread(
            target=orchestrator.process_command,
            args=(command, "gui"),
            name="khaled-gui-command",
            daemon=True,
        ).start()

    def send_text_command(self):
        """إرسال أمر نصي"""
        text = self.text_input.toPlainText().strip()
        if text:
            self.execute_command(text)
            self.text_input.clear()

    def test_voice(self):
        """اختبار الصوت"""
        voice_service.speak("مرحباً! أنا خالد، مساعدك الذكي. كيف يمكنني مساعدتك؟")

    def record_video(self):
        """تسجيل فيديو"""
        path = camera_service.start_video_recording(30)
        self.log_message(f"بدأ تسجيل الفيديو: {path}" if path else "فشل بدء تسجيل الفيديو")

    def stop_recording(self):
        """إيقاف التسجيل"""
        if camera_service.is_recording:
            camera_service.stop_video_recording()
            self.log_message("تم إيقاف تسجيل الفيديو")

    def search_files(self):
        """البحث عن ملفات"""
        from PyQt6.QtWidgets import QInputDialog
        query, ok = QInputDialog.getText(self, "البحث", "اكتب اسم الملف:")
        if ok and query:
            results = windows_controller.search_files(query)
            self.files_list.setPlainText("\n".join(results[:20]) if results else "لا توجد نتائج")

    def open_photos_folder(self):
        """فتح مجلد الصور"""
        photos_dir = Path(__file__).parent.parent / "photos"
        photos_dir.mkdir(exist_ok=True)
        windows_controller.open_folder(str(photos_dir))

    def open_recordings_folder(self):
        """فتح مجلد التسجيلات"""
        recordings_dir = Path(__file__).parent.parent / "recordings"
        recordings_dir.mkdir(exist_ok=True)
        windows_controller.open_folder(str(recordings_dir))

    def restart_telegram(self):
        """إعادة تشغيل Telegram"""
        telegram_service.stop()
        if telegram_service.start():
            self.log_message("تم تشغيل خدمة Telegram.")
        else:
            self.log_message("تعذر تشغيل Telegram؛ تحقق من الإعدادات والاتصال.")

    def refresh_logs(self):
        """تحديث السجلات"""
        commands = db_manager.get_recent_commands(50)
        self.logs_display.clear()
        for cmd in commands:
            self.logs_display.append(f"[{cmd['timestamp']}] {cmd['source']}: {cmd['command_text']} -> {cmd['status']}")

    def clear_logs(self):
        """مسح السجلات"""
        self.logs_display.clear()

    def export_logs(self):
        """تصدير السجلات"""
        path, _ = QFileDialog.getSaveFileName(self, "تصدير السجلات", "logs.txt", "Text Files (*.txt)")
        if path:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(self.logs_display.toPlainText())

    def closeEvent(self, event):
        """عند إغلاق النافذة"""
        orchestrator.stop()
        event.accept()


def run_dashboard():
    """تشغيل لوحة التحكم"""
    app = QApplication(sys.argv)
    app.setApplicationName("Khaled AI")

    # دعم العربية
    font = QFont("Segoe UI", 10)
    app.setFont(font)

    dashboard = KhaledDashboard()
    dashboard.show()

    sys.exit(app.exec())
