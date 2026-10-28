"""
Audio Recorder Service
خدمة تسجيل الصوت
"""

import os
import time
import threading
import wave
from typing import Optional
from datetime import datetime
from pathlib import Path

import pyaudio

from ..core.config import RECORDINGS_DIR
from ..utils.logger import get_logger

logger = get_logger("audio_recorder")

class AudioRecorder:
    """مسجل الصوت"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.is_recording = False
        self.audio = None
        self.stream = None
        self.frames = []
        self.recording_thread = None
        self.output_path = ""
        self._finalized = True
        self._finalize_lock = threading.Lock()

        self.chunk = 1024
        self.format = pyaudio.paInt16
        self.channels = 1
        self.rate = 44100

        self._initialized = True
        logger.info("Audio Recorder initialized")

    def start_recording(self, duration: int = 60) -> str:
        """بدء التسجيل"""
        if duration <= 0:
            logger.error("Recording duration must be positive")
            return ""
        try:
            if self.is_recording:
                logger.warning("Already recording")
                return ""

            # إعداد مسار الحفظ
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
            self.output_path = str(RECORDINGS_DIR / f"audio_{timestamp}.wav")

            # تهيئة PyAudio
            self.audio = pyaudio.PyAudio()
            self.stream = self.audio.open(
                format=self.format,
                channels=self.channels,
                rate=self.rate,
                input=True,
                frames_per_buffer=self.chunk
            )

            self.frames = []
            self._finalized = False
            self.is_recording = True

            # بدء خيط التسجيل
            self.recording_thread = threading.Thread(
                target=self._record_loop,
                args=(duration,),
                daemon=True
            )
            self.recording_thread.start()

            logger.info(f"Started audio recording: {self.output_path}")
            return self.output_path

        except Exception as e:
            logger.error(f"Start recording error: {e}")
            self.is_recording = False
            if self.stream:
                try:
                    self.stream.close()
                except Exception:
                    pass
                self.stream = None
            if self.audio:
                try:
                    self.audio.terminate()
                except Exception:
                    pass
                self.audio = None
            return ""

    def _record_loop(self, duration: int):
        """حلقة التسجيل"""
        start_time = time.time()

        try:
            while self.is_recording and (time.time() - start_time) < duration:
                data = self.stream.read(self.chunk, exception_on_overflow=False)
                self.frames.append(data)
        except Exception as e:
            logger.error(f"Recording error: {e}")
        finally:
            self.is_recording = False
            self._finalize_recording()

    def stop_recording(self) -> str:
        """إيقاف التسجيل"""
        self.is_recording = False
        thread = self.recording_thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout=10)
            if thread.is_alive():
                logger.error("Audio recorder did not stop before the timeout")
                return ""
        if thread is not threading.current_thread():
            self._finalize_recording()
        return self.output_path if self._valid_output() else ""

    def _valid_output(self) -> bool:
        return bool(self.output_path and Path(self.output_path).is_file() and Path(self.output_path).stat().st_size > 44)

    def _finalize_recording(self):
        """Close audio resources and write the WAV file once."""
        with self._finalize_lock:
            if self._finalized:
                return
            self._finalized = True
            audio = self.audio
            stream = self.stream
            self.audio = None
            self.stream = None
            try:
                sample_width = audio.get_sample_size(self.format) if audio else 2
                if stream:
                    try:
                        if stream.is_active():
                            stream.stop_stream()
                    finally:
                        stream.close()
                if self.frames and self.output_path:
                    with wave.open(self.output_path, "wb") as wf:
                        wf.setnchannels(self.channels)
                        wf.setsampwidth(sample_width)
                        wf.setframerate(self.rate)
                        wf.writeframes(b"".join(self.frames))
                logger.info(f"Audio saved: {self.output_path}")
            except Exception as e:
                logger.error(f"Stop recording error: {e}")
                try:
                    Path(self.output_path).unlink(missing_ok=True)
                except OSError:
                    pass
            finally:
                if audio:
                    try:
                        audio.terminate()
                    except Exception as e:
                        logger.error(f"Audio device cleanup error: {e}")
                self.recording_thread = None

    def get_status(self) -> dict:
        """حالة المسجل"""
        return {
            "recording": self.is_recording,
            "output_path": self.output_path if self.is_recording else None
        }

# Singleton
audio_recorder = AudioRecorder()
