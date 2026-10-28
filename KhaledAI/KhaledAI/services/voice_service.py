"""
Voice Service - Real Speech Recognition & Text-to-Speech
خدمة الصوت الحقيقية مع دعم العربية
"""

import os
import json
import queue
import threading
import time
from enum import Enum
from typing import Optional, Callable, List
from dataclasses import dataclass
from pathlib import Path

import speech_recognition as sr
import pyttsx3

from ..core.config import VOSK_MODEL_PATH
from ..utils.logger import get_logger
from .wake_word import extract_command_after_wake

logger = get_logger("voice_service")

class VoiceStatus(Enum):
    AVAILABLE = "AVAILABLE"
    ERROR = "ERROR"
    PERMISSION_REQUIRED = "PERMISSION REQUIRED"
    RECOVERING = "RECOVERING"
    DISABLED = "DISABLED"

@dataclass
class VoiceResponse:
    """استجابة صوتية"""
    text: str
    lang: str = "ar"
    priority: int = 0

class VoiceService:
    """خدمة الصوت الرئيسية"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.status = VoiceStatus.RECOVERING
        self.recognizer = None
        self.microphone = None
        self.tts_engine = None
        self.is_listening = False
        self.is_speaking = False

        self.speech_queue = queue.Queue(maxsize=20)
        self.response_callbacks: List[Callable] = []
        self.listener_thread = None
        self.vosk_model = None
        self.tts_available = False
        self.tts_arabic_available = False
        self.tts_error = ""
        self.last_error = ""

        self.wake_word_detected = False
        self.command_buffer = []
        self._command_after_wake = ""

        self._init_services()
        self._initialized = True

        self.speech_thread = threading.Thread(target=self._speech_worker, daemon=True)
        self.speech_thread.start()

        logger.info("Voice Service initialized")

    def _init_services(self):
        """تهيئة خدمات الصوت"""
        self.microphone = None
        try:
            self.recognizer = sr.Recognizer()
            # Let SpeechRecognition use the Windows default input-device rate.
            # Many built-in microphones do not support a forced 16 kHz capture
            # rate; Vosk conversion is handled later in _recognize_audio.
            self.recognizer.dynamic_energy_threshold = True
            self.recognizer.pause_threshold = 0.8

            self.microphone = sr.Microphone()
            with self.microphone as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=1)

            self.status = VoiceStatus.AVAILABLE
            self.last_error = ""
            logger.info("Microphone initialized successfully")

        except Exception as e:
            self.status = VoiceStatus.ERROR
            self.last_error = f"{type(e).__name__}: {e}"
            logger.error(f"Failed to initialize microphone: {e}")

        try:
            model_path = Path(VOSK_MODEL_PATH)
            if model_path.is_dir():
                from vosk import Model
                self.vosk_model = Model(str(model_path))
                logger.info("Offline Vosk speech model loaded")
            else:
                logger.info("No local Vosk model found; speech recognition will use the online fallback")
        except Exception as e:
            self.vosk_model = None
            logger.error(f"Offline speech model unavailable: {e}")

    def _initialize_tts(self):
        """Create and use the speech engine on its worker thread."""
        try:
            self.tts_engine = pyttsx3.init()
            voices = self.tts_engine.getProperty("voices")
            for voice in voices:
                voice_name = str(getattr(voice, "name", "")).lower()
                languages = []
                for language in getattr(voice, "languages", []) or []:
                    if isinstance(language, bytes):
                        language = language.decode("utf-8", errors="ignore")
                    languages.append(str(language).lower())
                if (
                    "arab" in voice_name
                    or any("arab" in language or language.strip().startswith("ar") for language in languages)
                ):
                    self.tts_engine.setProperty("voice", voice.id)
                    self.tts_arabic_available = True
                    logger.info("Arabic TTS voice selected")
                    break
            self.tts_engine.setProperty("rate", 150)
            self.tts_engine.setProperty("volume", 0.9)
            self.tts_available = True
            if not self.tts_arabic_available:
                self.tts_error = "لا يوجد صوت عربي مثبت في Windows"
        except Exception as e:
            self.tts_engine = None
            self.tts_available = False
            self.tts_arabic_available = False
            self.tts_error = f"{type(e).__name__}: {e}"
            logger.error(f"Failed to initialize TTS: {e}")

    def _speech_worker(self):
        """معالجة الردود الصوتية"""
        self._initialize_tts()
        while True:
            try:
                response = self.speech_queue.get(timeout=1)
                if response is None:
                    continue

                self._speak(response.text, response.lang)

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Speech worker error: {e}")

    def _speak(self, text: str, lang: str = "ar"):
        """النطق الفعلي"""
        if not text:
            return

        self.is_speaking = True

        try:
            if self.tts_engine:
                self.tts_engine.say(text)
                self.tts_engine.runAndWait()
            else:
                logger.warning("TTS not available, showing text only")
                self._notify_text_response(text)

        except Exception as e:
            logger.error(f"TTS error: {e}")
            self._notify_text_response(text)
        finally:
            self.is_speaking = False

    def _notify_text_response(self, text: str):
        """إشعار الرد النصي كـ fallback"""
        for callback in self.response_callbacks:
            try:
                callback(text)
            except Exception as e:
                logger.error(f"Callback error: {e}")

    def speak(self, text: str, lang: str = "ar", priority: int = 0):
        """إضافة رد للطابور الصوتي"""
        response = VoiceResponse(text=text, lang=lang, priority=priority)
        try:
            self.speech_queue.put_nowait(response)
        except queue.Full:
            logger.warning("Speech queue full; response was not queued")

    def speak_immediate(self, text: str, lang: str = "ar"):
        """نطق فوري"""
        self.speak(text, lang, priority=2)

    def listen_for_wake_word(self, timeout: int = 5) -> bool:
        """الاستماع لكلمة الإيقاظ"""
        if self.status != VoiceStatus.AVAILABLE:
            logger.warning(f"Cannot listen, status: {self.status}")
            return False

        try:
            with self.microphone as source:
                logger.debug("Listening for wake word...")
                audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=3)

            text = self._recognize_audio(audio)
            logger.info("Wake-word audio recognized")
            wake_command = extract_command_after_wake(text)
            if wake_command is not None:
                self._command_after_wake = wake_command
                self.wake_word_detected = True
                return True

        except sr.WaitTimeoutError:
            pass
        except sr.UnknownValueError:
            pass
        except Exception as e:
            logger.error(f"Wake word detection error: {e}")
            self.status = VoiceStatus.RECOVERING

        return False

    def listen_command(self, timeout: int = 10) -> Optional[str]:
        """الاستماع لأمر صوتي"""
        if self.status != VoiceStatus.AVAILABLE:
            return None

        try:
            with self.microphone as source:
                logger.info("Listening for command...")
                audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=10)

            text = self._recognize_audio(audio)
            logger.info("Voice command recognized")
            return text

        except sr.WaitTimeoutError:
            logger.info("Listening timeout")
        except sr.UnknownValueError:
            logger.info("Could not understand audio")
            self.speak("لم أفهم ما قلت، هل يمكنك التكرار؟")
        except Exception as e:
            logger.error(f"Command listening error: {e}")
            self.status = VoiceStatus.RECOVERING

        return None

    def _recognize_audio(self, audio) -> str:
        """Prefer on-device Vosk when its Arabic model is installed."""
        if self.vosk_model is not None:
            try:
                from vosk import KaldiRecognizer
                raw = audio.get_raw_data(convert_rate=16000, convert_width=2)
                recognizer = KaldiRecognizer(self.vosk_model, 16000)
                recognizer.AcceptWaveform(raw)
                result = json.loads(recognizer.FinalResult())
                text = str(result.get("text", "")).strip()
                if text:
                    return text
            except Exception as e:
                logger.warning(f"Offline recognition failed; trying online recognition: {e}")
        return self.recognizer.recognize_google(audio, language="ar-SA")

    def start_continuous_listening(self, wake_callback: Callable, command_callback: Callable):
        """بدء الاستماع المستمر"""
        if self.is_listening:
            return True
        self.is_listening = True

        def listening_loop():
            while self.is_listening:
                try:
                    if self.status != VoiceStatus.AVAILABLE:
                        self.recover()
                        if self.status != VoiceStatus.AVAILABLE:
                            time.sleep(3)
                            continue
                    if self.listen_for_wake_word(timeout=3):
                        wake_callback()

                        command = self._command_after_wake
                        self._command_after_wake = ""
                        if not command:
                            time.sleep(0.1)
                            deadline = time.monotonic() + 8
                            while (
                                time.monotonic() < deadline
                                and (self.is_speaking or not self.speech_queue.empty())
                            ):
                                time.sleep(0.05)
                            command = self.listen_command(timeout=10)
                        if command:
                            command_callback(command)

                    time.sleep(0.1)

                except Exception as e:
                    logger.error(f"Listening loop error: {e}")
                    time.sleep(1)

        self.listener_thread = threading.Thread(
            target=listening_loop, name="khaled-voice-listener", daemon=True
        )
        self.listener_thread.start()
        logger.info("Continuous listening started")
        return True

    def stop_listening(self):
        """إيقاف الاستماع"""
        self.is_listening = False
        thread = self.listener_thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout=5)
            if thread.is_alive():
                logger.warning("Voice listener is still stopping")
        logger.info("Listening stopped")

    def get_status(self) -> VoiceStatus:
        """الحصول على حالة الخدمة"""
        return self.status

    def recover(self):
        """محاولة الاستعادة"""
        self.status = VoiceStatus.RECOVERING
        logger.info("Attempting voice service recovery...")

        try:
            self._init_services()
            if self.recognizer and self.microphone and self.status == VoiceStatus.AVAILABLE:
                self.status = VoiceStatus.AVAILABLE
                logger.info("Voice service recovered")
            else:
                self.status = VoiceStatus.ERROR
        except Exception as e:
            logger.error(f"Recovery failed: {e}")
            self.status = VoiceStatus.ERROR

    def add_response_callback(self, callback: Callable):
        """إضافة callback للردود النصية"""
        self.response_callbacks.append(callback)

# Singleton
voice_service = VoiceService()
