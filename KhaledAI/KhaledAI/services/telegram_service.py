"""
Telegram Service - Remote Control
خدمة التيليجرام للتحكم عن بعد
"""

import os
import asyncio
import threading
import time
from collections import defaultdict, deque
from typing import Optional, Callable
from datetime import datetime

from telegram import Update, Bot
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

from ..core.config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, TELEGRAM_ALLOWED_USERS
from ..utils.logger import get_logger

logger = get_logger("telegram_service")

class TelegramService:
    """خدمة التيليجرام الرئيسية"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.bot_token = TELEGRAM_BOT_TOKEN
        self.authorized_chat_id = TELEGRAM_CHAT_ID
        self.allowed_users = TELEGRAM_ALLOWED_USERS

        self.application = None
        self.bot = None
        self.is_running = False
        self.message_callback = None
        self._loop = None
        self._thread = None
        self._stop_event = None
        self._started_event = threading.Event()
        self._command_timestamps = defaultdict(deque)
        self.commands_per_minute = 20

        self._initialized = True
        logger.info("Telegram Service initialized")

    def set_message_callback(self, callback: Callable):
        """تعيين callback لاستقبال الرسائل"""
        self.message_callback = callback

    def is_authorized(self, user_id, chat_id, chat_type: str) -> bool:
        """Authorize a listed user; a group chat ID never authorizes its members."""
        user_id = str(user_id or "")
        private_chat_matches = (
            chat_type == "private"
            and bool(self.authorized_chat_id)
            and str(chat_id) == str(self.authorized_chat_id)
        )
        allowed = user_id in self.allowed_users or private_chat_matches
        if not allowed:
            logger.warning("Unauthorized Telegram user attempted access")
        return allowed

    def is_rate_limited(self, user_id) -> bool:
        """Limit each authorized Telegram user to 20 commands per rolling minute."""
        now = time.monotonic()
        timestamps = self._command_timestamps[str(user_id or "")]
        while timestamps and now - timestamps[0] >= 60:
            timestamps.popleft()
        if len(timestamps) >= self.commands_per_minute:
            return True
        timestamps.append(now)
        return False

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """معالجة أمر /start"""
        if not self.is_authorized(
            update.effective_user.id if update.effective_user else None,
            update.effective_chat.id if update.effective_chat else None,
            update.effective_chat.type if update.effective_chat else "",
        ):
            await update.message.reply_text("⛔ غير مصرح لك باستخدام هذا البوت")
            return

        welcome_msg = """مرحباً بك في Khaled AI 🎙️

الأوامر المتاحة:
• افتح المفكرة
• افتح المتصفح
• التقط صورة
• خذ لقطة شاشة
• اكتب [النص]
• شغل الموسيقى
• والمزيد...

أرسل أي أمر وسأنفذه على الكمبيوتر!"""

        await update.message.reply_text(welcome_msg)

    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """معالجة الرسائل الواردة"""
        if not self.is_authorized(
            update.effective_user.id if update.effective_user else None,
            update.effective_chat.id if update.effective_chat else None,
            update.effective_chat.type if update.effective_chat else "",
        ):
            await update.message.reply_text("⛔ غير مصرح لك")
            logger.warning(f"Unauthorized message from {update.effective_chat.id}")
            return

        user_id = update.effective_user.id if update.effective_user else None
        if self.is_rate_limited(user_id):
            await update.message.reply_text("⏳ تم تجاوز حد الأوامر؛ انتظر دقيقة ثم أعد المحاولة.")
            return

        message_text = update.message.text
        logger.info("Authorized Telegram command received")

        # إرسال تأكيد الاستلام
        await update.message.reply_text("🔄 جاري تنفيذ الأمر...")

        # استدعاء callback للمعالجة
        if self.message_callback:
            try:
                source = f"telegram:{user_id}" if user_id is not None else "telegram"
                result = await asyncio.to_thread(
                    self.message_callback, message_text, source
                )

                if result:
                    await update.message.reply_text(f"✅ {result}")
                else:
                    await update.message.reply_text("❌ لم أستطع تنفيذ الأمر")

            except Exception as e:
                logger.error("Telegram command processing failed (%s)", type(e).__name__)
                await update.message.reply_text("❌ تعذر تنفيذ الأمر. راجع السجل المحلي للتفاصيل.")

    async def _send_message(self, text: str) -> bool:
        """إرسال رسالة"""
        try:
            if self.bot:
                await self.bot.send_message(chat_id=self.authorized_chat_id, text=text)
                return True
        except Exception as e:
            logger.error("Send message failed (%s)", type(e).__name__)
        return False

    async def _send_photo(self, photo_path: str, caption: str = "") -> bool:
        """إرسال صورة"""
        try:
            if self.bot and os.path.exists(photo_path):
                with open(photo_path, 'rb') as photo:
                    await self.bot.send_photo(
                        chat_id=self.authorized_chat_id,
                        photo=photo,
                        caption=caption
                    )
                return True
        except Exception as e:
            logger.error("Send photo failed (%s)", type(e).__name__)
        return False

    async def _send_audio(self, audio_path: str, caption: str = "") -> bool:
        """إرسال ملف صوتي"""
        try:
            if self.bot and os.path.exists(audio_path):
                with open(audio_path, 'rb') as audio:
                    await self.bot.send_audio(
                        chat_id=self.authorized_chat_id,
                        audio=audio,
                        caption=caption
                    )
                return True
        except Exception as e:
            logger.error("Send audio failed (%s)", type(e).__name__)
        return False

    async def _send_video(self, video_path: str, caption: str = "") -> bool:
        """إرسال فيديو"""
        try:
            if self.bot and os.path.exists(video_path):
                with open(video_path, "rb") as video:
                    await self.bot.send_video(
                        chat_id=self.authorized_chat_id,
                        video=video,
                        caption=caption,
                    )
                return True
        except Exception as e:
            logger.error("Send video failed (%s)", type(e).__name__)
        return False

    async def _send_document(self, file_path: str, caption: str = "") -> bool:
        """إرسال مستند"""
        try:
            if self.bot and os.path.exists(file_path):
                with open(file_path, 'rb') as doc:
                    await self.bot.send_document(
                        chat_id=self.authorized_chat_id,
                        document=doc,
                        caption=caption
                    )
                return True
        except Exception as e:
            logger.error("Send document failed (%s)", type(e).__name__)
        return False

    def _submit(self, coroutine) -> bool:
        """Run Telegram API work on its owning asyncio loop from GUI/worker threads."""
        loop = self._loop
        if not self.is_running or loop is None or not loop.is_running():
            coroutine.close()
            return False
        try:
            return bool(asyncio.run_coroutine_threadsafe(coroutine, loop).result(timeout=30))
        except Exception as e:
            logger.error("Telegram request failed (%s)", type(e).__name__)
            return False

    def send_message(self, text: str) -> bool:
        return self._submit(self._send_message(text))

    def send_photo(self, photo_path: str, caption: str = "") -> bool:
        return self._submit(self._send_photo(photo_path, caption))

    def send_audio(self, audio_path: str, caption: str = "") -> bool:
        return self._submit(self._send_audio(audio_path, caption))

    def send_video(self, video_path: str, caption: str = "") -> bool:
        return self._submit(self._send_video(video_path, caption))

    def send_document(self, file_path: str, caption: str = "") -> bool:
        return self._submit(self._send_document(file_path, caption))

    def start(self):
        """بدء الخدمة"""
        if self.is_running or (self._thread and self._thread.is_alive()):
            return True

        if not self.bot_token:
            logger.error("Telegram bot token not configured")
            return False

        try:
            # إنشاء التطبيق
            self.application = Application.builder().token(self.bot_token).build()
            self.bot = self.application.bot

            # إضافة المعالجات
            self.application.add_handler(CommandHandler("start", self.start_command))
            self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))

            self._started_event.clear()

            def run_bot():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                self._loop = loop
                self._stop_event = asyncio.Event()

                try:
                    loop.run_until_complete(self._run_application())
                except Exception as e:
                    logger.error("Telegram bot failed to start or stopped (%s)", type(e).__name__)
                finally:
                    self.is_running = False
                    self._started_event.set()
                    self._loop = None
                    self._stop_event = None
                    loop.close()

            self._thread = threading.Thread(
                target=run_bot, name="khaled-telegram", daemon=True
            )
            self._thread.start()
            if not self._started_event.wait(timeout=15):
                logger.error("Telegram startup timed out")
                return False
            return self.is_running

        except Exception as e:
            logger.error("Failed to start Telegram service (%s)", type(e).__name__)
            return False

    async def _run_application(self):
        """Manage PTB lifecycle on one dedicated event loop."""
        try:
            await self.application.initialize()
            await self.application.start()
            if self.application.updater is None:
                raise RuntimeError("Telegram polling updater is unavailable")
            await self.application.updater.start_polling(
                allowed_updates=Update.ALL_TYPES
            )
            self.is_running = True
            self._started_event.set()
            logger.info("Telegram bot started")
            await self._stop_event.wait()
        finally:
            if self.application and self.application.updater:
                if self.application.updater.running:
                    await self.application.updater.stop()
            if self.application and self.application.running:
                await self.application.stop()
            if self.application:
                await self.application.shutdown()

    def stop(self):
        """إيقاف الخدمة"""
        loop = self._loop
        stop_event = self._stop_event
        if loop and loop.is_running() and stop_event:
            loop.call_soon_threadsafe(stop_event.set)
        thread = self._thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=15)
        self.is_running = False
        logger.info("Telegram service stopped")

    def get_status(self) -> dict:
        """حالة الخدمة"""
        return {
            "running": self.is_running,
            "configured": bool(self.bot_token),
            "authorized_chat": bool(self.authorized_chat_id)
        }

# Singleton
telegram_service = TelegramService()
