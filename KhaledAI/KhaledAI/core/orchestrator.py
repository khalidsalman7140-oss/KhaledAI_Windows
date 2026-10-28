"""
Main Orchestrator - Coordinates All Services
المنسق الرئيسي للنظام
"""

import os
import time
import threading
from datetime import datetime
from typing import Optional, Callable, List
from enum import Enum
from urllib.parse import quote_plus

from .command_engine import command_engine, Command, IntentType
from .config import DATA_DIR
from .database import db_manager
from .security import security_manager
from ..services.voice_service import voice_service
from ..services.camera_service import camera_service
from ..services.audio_recorder import audio_recorder
from ..services.screen_recorder import screen_recorder
from ..services.telegram_service import telegram_service
from ..services.ai_service import ai_service
from ..controllers.windows_controller import windows_controller
from ..controllers.mouse_keyboard import mouse_keyboard
from ..utils.logger import get_logger

logger = get_logger("orchestrator")

class SystemState(Enum):
    SLEEPING = "SLEEPING"
    LISTENING = "LISTENING"
    PROCESSING = "PROCESSING"
    EXECUTING = "EXECUTING"
    SPEAKING = "SPEAKING"

class Orchestrator:
    """المنسق الرئيسي"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.state = SystemState.SLEEPING
        self.is_running = False
        self.emergency_stop = False
        self._pending_confirmations = {}
        self._confirmation_lock = threading.Lock()

        # Callbacks للواجهة
        self.state_callbacks: List[Callable] = []
        self.command_callbacks: List[Callable] = []
        self.response_callbacks: List[Callable] = []

        self._initialized = True
        logger.info("Orchestrator initialized")

    def add_state_callback(self, callback: Callable):
        """إضافة callback لتغييرات الحالة"""
        self.state_callbacks.append(callback)

    def add_command_callback(self, callback: Callable):
        """إضافة callback للأوامر"""
        self.command_callbacks.append(callback)

    def add_response_callback(self, callback: Callable):
        """إضافة callback للردود"""
        self.response_callbacks.append(callback)

    def _notify_state(self, state: SystemState):
        """إشعار بتغيير الحالة"""
        self.state = state
        for callback in self.state_callbacks:
            try:
                callback(state)
            except Exception as e:
                logger.error(f"State callback error: {e}")

    def _notify_command(self, command: str, source: str):
        """إشعار بأمر جديد"""
        for callback in self.command_callbacks:
            try:
                callback(command, source)
            except Exception as e:
                logger.error(f"Command callback error: {e}")

    def _notify_response(self, response: str):
        """إشعار برد"""
        for callback in self.response_callbacks:
            try:
                callback(response)
            except Exception as e:
                logger.error(f"Response callback error: {e}")

    def wake_up(self, source: str = "system"):
        """إيقاظ النظام"""
        if self.emergency_stop:
            return

        self._notify_state(SystemState.LISTENING)
        logger.info(f"System woke up by {source}")

        # رد صوتي
        voice_service.speak("نعم، أنا هنا. كيف يمكنني مساعدتك؟")

    def sleep(self):
        """وضع النظام في السبات"""
        self._notify_state(SystemState.SLEEPING)
        logger.info("System sleeping")

    def process_command(self, text: str, source: str = "voice") -> str:
        """معالجة أمر"""
        if self.emergency_stop:
            return "النظام متوقف طارئًا"

        self._notify_state(SystemState.PROCESSING)
        self._notify_command(text, source)

        # التحقق من الأمان
        if not security_manager.is_command_allowed(text, source):
            response = "عذراً، هذا الأمر غير مسموح لأسباب أمنية"
            voice_service.speak(response)
            return response

        # التأكيد مرتبط بالمصدر نفسه وينتهي تلقائياً بعد 60 ثانية.
        normalized = text.strip().lower()
        affirmative = {"نعم", "نعم نفذ", "أكد", "تأكيد", "موافق"}
        negative = {"لا", "إلغاء", "الغاء", "ألغ", "الغ"}
        cancel_phrases = {
            "الغاء الايقاف",
            "إلغاء الإيقاف",
            "الغاء إيقاف التشغيل",
            "إلغاء إيقاف التشغيل",
            "الغاء اعادة التشغيل",
        }
        with self._confirmation_lock:
            pending = self._pending_confirmations.get(source)
            if pending and pending["expires_at"] <= time.monotonic():
                self._pending_confirmations.pop(source, None)
                pending = None

            if normalized in affirmative:
                if pending:
                    command = self._pending_confirmations.pop(source)["command"]
                else:
                    response = "لا يوجد أمر ينتظر التأكيد"
                    voice_service.speak(response)
                    return response
            elif normalized in negative or (pending and normalized in cancel_phrases):
                self._pending_confirmations.pop(source, None)
                response = "تم إلغاء الأمر المعلّق" if pending else "لا يوجد أمر ينتظر الإلغاء"
                voice_service.speak(response)
                return response
            else:
                command = command_engine.parse(text, source)
                if command.intent == IntentType.UNKNOWN and ai_service.is_available():
                    interpreted = ai_service.parse_command(text, source)
                    if interpreted is not None:
                        command = interpreted
                if command.requires_confirmation:
                    self._pending_confirmations[source] = {
                        "command": command,
                        "expires_at": time.monotonic() + 60,
                    }
                    response = "هذا الأمر حساس. أكّد خلال 60 ثانية بقول نعم أو أرسل نعم"
                    voice_service.speak(response)
                    db_manager.log_command(
                        source=source,
                        command=text,
                        intent=command.intent.value,
                        entities=command.entities,
                        status="AWAITING_CONFIRMATION",
                        result=response,
                    )
                    return response

        # تنفيذ الأمر
        self._notify_state(SystemState.EXECUTING)
        result = self._execute_command(command)

        # الرد
        self._notify_state(SystemState.SPEAKING)

        if result:
            response = result
            voice_service.speak(response)
            self._notify_response(response)

            # إرسال إلى Telegram إذا كان المصدر صوت
            if source == "voice":
                telegram_service.send_message(f"✅ {response}")
        else:
            response = "لم أستطع تنفيذ الأمر"
            voice_service.speak(response)

        # تسجيل في قاعدة البيانات
        db_manager.log_command(
            source=source,
            command=text,
            intent=command.intent.value,
            entities=command.entities,
            status="SUCCESS" if result else "FAILED",
            result=response
        )

        # العودة للسبات
        time.sleep(1)
        self.sleep()

        return response

    def _execute_command(self, command: Command) -> Optional[str]:
        """تنفيذ الأمر"""
        intent = command.intent
        entities = command.entities

        try:
            # ===== أوامر النظام =====
            if intent == IntentType.WAKE:
                return "أنا مستيقظ وجاهز"

            elif intent == IntentType.SLEEP:
                self.sleep()
                return "حسناً، سأنتظر نداءك"

            elif intent == IntentType.GREETING:
                responses = [
                    "وعليكم السلام ورحمة الله",
                    "أهلاً وسهلاً بك",
                    "مرحباً، كيف حالك؟"
                ]
                import random
                return random.choice(responses)

            elif intent == IntentType.HELP:
                return """أستطيع مساعدتك في:
• فتح التطبيقات: افتح المتصفح
• الكتابة: اكتب السلام عليكم
• التحكم بالماوس: افتح الماوس
• الكاميرا: التقط صورة
• الصوت: ارفع الصوت
• لقطات الشاشة: خذ لقطة شاشة
• وأكثر..."""

            elif intent == IntentType.STATUS:
                return f"أنا أعمل بشكل طبيعي. الحالة: {self.state.value}"

            # ===== التطبيقات =====
            elif intent == IntentType.OPEN_APP:
                app_name = entities.get("app_name", "")
                app_path = entities.get("app_path", app_name)

                if windows_controller.open_application(app_path):
                    return f"تم فتح {app_name} بنجاح"
                else:
                    return f"لم أستطع فتح {app_name}"

            elif intent == IntentType.CLOSE_APP:
                app_name = entities.get("app_name", "")
                if not app_name:
                    return "ما اسم التطبيق الذي تريد إغلاقه؟"
                if windows_controller.close_application(app_name):
                    return f"تم إغلاق {app_name}"
                else:
                    return f"لم أستطع إغلاق {app_name}"

            # ===== الكتابة =====
            elif intent == IntentType.TYPE_TEXT:
                text_to_type = entities.get("text", "")
                if text_to_type:
                    return f"تم كتابة: {text_to_type}" if mouse_keyboard.type_text(text_to_type) else "تعذرت الكتابة؛ تحقق من التركيز والحافظة"
                else:
                    return "ما النص الذي تريد كتابته؟"

            elif intent == IntentType.PRESS_KEY:
                key = entities.get("key", "enter")
                return f"تم الضغط على {key}" if mouse_keyboard.press_key(key) else "تعذر الضغط على المفتاح"

            # ===== الماوس =====
            elif intent == IntentType.HAND_CONTROL_START:
                if mouse_keyboard.start_hand_control():
                    return "تم تفعيل التحكم باليد. حرك يدك أمام الكاميرا"
                else:
                    return "لم أستطع تفعيل التحكم باليد"

            elif intent == IntentType.HAND_CONTROL_STOP:
                mouse_keyboard.stop_hand_control()
                return "تم إيقاف التحكم باليد"

            elif intent == IntentType.MOUSE_CLICK:
                return "تم النقر" if mouse_keyboard.click() else "تعذر النقر"

            elif intent == IntentType.MOUSE_SCROLL:
                amount = entities.get("amount", 100)
                return "تم التمرير" if mouse_keyboard.scroll(amount) else "تعذر التمرير"

            # ===== الكاميرا والوسائط =====
            elif intent == IntentType.TAKE_PHOTO:
                photo_path = camera_service.take_photo()
                if photo_path:
                    sent = telegram_service.send_photo(photo_path, "📸 صورة ملتقطة")
                    return "تم التقاط الصورة وإرسالها عبر Telegram" if sent else f"تم التقاط الصورة وحفظها، وتعذر إرسالها: {photo_path}"
                else:
                    return "لم أستطع التقاط الصورة. تحقق من الكاميرا"

            elif intent == IntentType.RECORD_VIDEO:
                duration = entities.get("duration", 30)
                video_path = camera_service.start_video_recording(duration)
                if video_path:
                    return f"بدأ تسجيل الفيديو لمدة {duration} ثانية"
                else:
                    return "لم أستطع بدء التسجيل"

            elif intent == IntentType.STOP_RECORDING:
                if camera_service.is_recording:
                    path = camera_service.stop_video_recording()
                    return self._recording_result(path, "video", "الفيديو")
                elif screen_recorder.is_recording:
                    path = screen_recorder.stop_recording()
                    return self._recording_result(path, "video", "الشاشة")
                elif audio_recorder.is_recording:
                    path = audio_recorder.stop_recording()
                    return self._recording_result(path, "audio", "الصوت")
                else:
                    return "لا يوجد تسجيل جارٍ"

            elif intent == IntentType.SCREENSHOT:
                screenshot_path = windows_controller.take_screenshot()
                if screenshot_path:
                    sent = telegram_service.send_photo(screenshot_path, "📸 لقطة شاشة")
                    return "تم التقاط لقطة الشاشة وإرسالها عبر Telegram" if sent else f"تم التقاط لقطة الشاشة وحفظها، وتعذر إرسالها: {screenshot_path}"
                else:
                    return "لم أستطع التقاط لقطة الشاشة"

            elif intent == IntentType.SCREEN_RECORD:
                duration = entities.get("duration", 30)
                path = screen_recorder.start_recording(duration)
                return f"بدأ تسجيل الشاشة لمدة {duration} ثانية: {path}" if path else "تعذر بدء تسجيل الشاشة"

            # ===== الصوت =====
            elif intent == IntentType.VOLUME_UP:
                return "تم رفع الصوت" if windows_controller.volume_up() else "تعذر رفع الصوت"

            elif intent == IntentType.VOLUME_DOWN:
                return "تم خفض الصوت" if windows_controller.volume_down() else "تعذر خفض الصوت"

            elif intent == IntentType.VOLUME_MUTE:
                return "تم كتم الصوت" if windows_controller.volume_mute() else "تعذر كتم الصوت"

            elif intent == IntentType.PLAY_MUSIC:
                # البحث عن ملفات موسيقى وفتحها
                music_extensions = ['.mp3', '.wav', '.flac', '.m4a', '.ogg']
                music_files = []

                for root, dirs, files in os.walk(os.path.expanduser("~/Music")):
                    for file in files:
                        if any(file.lower().endswith(ext) for ext in music_extensions):
                            music_files.append(os.path.join(root, file))

                if music_files:
                    if windows_controller.open_file(music_files[0]):
                        return f"تم تشغيل: {os.path.basename(music_files[0])}"
                    return "وجدت ملفاً صوتياً لكن تعذر فتحه"
                else:
                    return "لم أجد ملفات موسيقى"

            elif intent == IntentType.STOP_MUSIC:
                return "تم إرسال أمر إيقاف الوسائط" if windows_controller.stop_media() else "تعذر إيقاف الوسائط على هذا النظام"

            elif intent == IntentType.RECORD_AUDIO:
                duration = entities.get("duration", 30)
                path = audio_recorder.start_recording(duration)
                return f"بدأ التسجيل الصوتي لمدة {duration} ثانية: {path}" if path else "تعذر بدء التسجيل الصوتي"

            # ===== النوافذ =====
            elif intent == IntentType.MINIMIZE_WINDOW:
                return "تم تصغير النافذة" if windows_controller.minimize_window() else "تعذر تصغير النافذة"

            elif intent == IntentType.MAXIMIZE_WINDOW:
                return "تم تكبير النافذة" if windows_controller.maximize_window() else "تعذر تكبير النافذة"

            elif intent == IntentType.CLOSE_WINDOW:
                return "تم إغلاق النافذة" if windows_controller.close_window() else "تعذر إغلاق النافذة"

            elif intent == IntentType.SWITCH_WINDOW:
                mouse_keyboard.hotkey('alt', 'tab')
                return "تم التبديل بين النوافذ"

            # ===== النظام =====
            elif intent == IntentType.LOCK_COMPUTER:
                return "تم قفل الكمبيوتر" if windows_controller.lock_computer() else "تعذر قفل الكمبيوتر"

            elif intent == IntentType.CANCEL_SHUTDOWN:
                return "تم إلغاء إيقاف التشغيل المجدول" if windows_controller.cancel_shutdown() else "لا يوجد إيقاف مجدول أو تعذر إلغاؤه"

            elif intent == IntentType.SHUTDOWN:
                return "سيتم إيقاف التشغيل بعد دقيقة. قل 'إلغاء الإيقاف' للتراجع" if windows_controller.shutdown(60) else "تعذر جدولة إيقاف التشغيل"

            elif intent == IntentType.RESTART:
                return "سيتم إعادة التشغيل بعد دقيقة. قل 'إلغاء الإيقاف' للتراجع" if windows_controller.restart(60) else "تعذر جدولة إعادة التشغيل"

            # ===== الملفات =====
            elif intent == IntentType.SEARCH_FILES:
                query = entities.get("query", "")
                if not query:
                    return "ما اسم الملف الذي تريد البحث عنه؟"
                results = windows_controller.search_files(query)
                if results:
                    return f"وجدت {len(results)} ملف:\n" + "\n".join(results[:5])
                else:
                    return f"لم أجد ملفات تطابق {query}"

            elif intent == IntentType.CREATE_FILE:
                path = entities.get("path", "")
                if path and windows_controller.create_file(path):
                    return f"تم إنشاء الملف: {path}"
                else:
                    return "لم أستطع إنشاء الملف"

            elif intent == IntentType.CREATE_NOTE:
                content = entities.get("content", "")
                if not content:
                    return "ما النص الذي تريد تدوينه؟"
                notes_dir = DATA_DIR / "notes"
                notes_dir.mkdir(parents=True, exist_ok=True)
                note_path = notes_dir / f"note_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.txt"
                if windows_controller.create_file(str(note_path), content):
                    return f"تم حفظ الملاحظة: {note_path}"
                return "تعذر حفظ الملاحظة"

            elif intent == IntentType.DELETE_FILE:
                path = entities.get("path", "")
                if not path:
                    return "ما مسار الملف الذي تريد حذفه؟"
                return f"تم حذف الملف: {path}" if windows_controller.delete_file(path) else "تعذر حذف الملف؛ لا تُحذف المجلدات أو الملفات غير الموجودة"

            elif intent == IntentType.COPY_FILE:
                source = entities.get("source", "")
                destination = entities.get("destination", "")
                if not source or not destination:
                    return "اذكر مسار الملف المصدر والوجهة، مثلاً: انسخ الملف C:\\\\a.txt إلى C:\\\\b.txt"
                if windows_controller.copy_file(source, destination):
                    return f"تم نسخ الملف إلى: {destination}"
                return "تعذر النسخ؛ تأكد من المسارات وأن الوجهة غير موجودة مسبقاً"

            elif intent == IntentType.OPEN_FILE:
                path = entities.get("path", "")
                return f"تم فتح الملف: {path}" if path and windows_controller.open_file(path) else "تعذر فتح الملف؛ تحقق من المسار"

            elif intent == IntentType.OPEN_FOLDER:
                path = entities.get("path", "")
                return f"تم فتح المجلد: {path}" if path and windows_controller.open_folder(path) else "تعذر فتح المجلد؛ تحقق من المسار"

            # ===== المتصفح =====
            elif intent == IntentType.OPEN_URL:
                url = entities.get("url", "")
                if not url.lower().startswith(("http://", "https://")):
                    url = "https://" + url
                return f"تم فتح {url}" if windows_controller.open_application(url) else f"تعذر فتح {url}"

            elif intent == IntentType.SEARCH_WEB:
                query = entities.get("query", "")
                if not query:
                    return "ما الذي تريد البحث عنه؟"
                search_url = f"https://www.google.com/search?q={quote_plus(query)}"
                return f"تم البحث عن {query}" if windows_controller.open_application(search_url) else "تعذر فتح البحث"

            # ===== غير معروف =====
            elif intent == IntentType.UNKNOWN:
                if ai_service.is_available():
                    return ai_service.generate_response(command.raw_text)
                return "لم أفهم الأمر أو لم أتمكن من تحويله إلى أمر آمن. وضّح ما تريد."

            return "تم تنفيذ الأمر"

        except Exception as e:
            logger.error(f"Command execution error: {e}")
            return f"حدث خطأ: {str(e)}"

    @staticmethod
    def _recording_result(path: str, media_type: str, label: str) -> str:
        if not path:
            return f"توقف تسجيل {label}، لكن تعذر التحقق من الملف المحفوظ"
        if media_type == "audio":
            sent = telegram_service.send_audio(path, f"🎙️ تسجيل {label}")
        else:
            sent = telegram_service.send_video(path, f"🎬 تسجيل {label}")
            if not sent:
                sent = telegram_service.send_document(path, f"🎬 تسجيل {label}")
        if sent:
            return f"تم حفظ تسجيل {label} وإرساله عبر Telegram: {path}"
        return f"تم حفظ تسجيل {label} محلياً: {path} (تعذر الإرسال عبر Telegram)"

    def start(self) -> dict:
        """بدء النظام"""
        if self.is_running:
            return {
                "voice": bool(voice_service.is_listening),
                "telegram": bool(telegram_service.is_running),
            }

        self.is_running = True
        self.emergency_stop = False

        # بدء خدمة الصوت
        voice_started = voice_service.start_continuous_listening(
            wake_callback=self.wake_up,
            command_callback=lambda cmd: self.process_command(cmd, "voice")
        )

        # بدء خدمة Telegram
        telegram_service.set_message_callback(
            lambda msg, src: self.process_command(msg, src)
        )
        telegram_started = bool(telegram_service.start())

        logger.info(
            "Orchestrator started (voice listener=%s, Telegram=%s)",
            voice_started,
            telegram_started,
        )
        return {"voice": bool(voice_started), "telegram": telegram_started}

    def stop(self):
        """إيقاف النظام"""
        self.is_running = False

        voice_service.stop_listening()
        telegram_service.stop()
        mouse_keyboard.stop_hand_control()

        logger.info("Orchestrator stopped")

    def emergency_stop_all(self):
        """إيقاف طارئ"""
        self.emergency_stop = True

        # إيقاف جميع الخدمات
        mouse_keyboard.stop_hand_control()

        if camera_service.is_recording:
            camera_service.stop_video_recording()

        if screen_recorder.is_recording:
            screen_recorder.stop_recording()

        if audio_recorder.is_recording:
            audio_recorder.stop_recording()

        voice_service.speak("تم الإيقاف الطارئ. جميع العمليات متوقفة")
        logger.warning("EMERGENCY STOP ACTIVATED")

    def resume(self):
        """استئناف العمل"""
        self.emergency_stop = False
        voice_service.speak("تم استئناف العمل")
        logger.info("System resumed")

# Singleton
orchestrator = Orchestrator()
