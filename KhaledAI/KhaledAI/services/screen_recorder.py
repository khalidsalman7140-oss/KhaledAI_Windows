"""
Screen Recorder Service
خدمة تسجيل الشاشة
"""

import os
import time
import threading
from typing import Optional
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pyautogui

from ..core.config import RECORDINGS_DIR
from ..utils.logger import get_logger

logger = get_logger("screen_recorder")

class ScreenRecorder:
    """مسجل الشاشة"""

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
        self.video_writer = None
        self.recording_thread = None
        self.output_path = ""
        self.fps = 10
        self._finalized = True
        self._finalize_lock = threading.Lock()

        self._initialized = True
        logger.info("Screen Recorder initialized")

    def start_recording(self, duration: int = 60) -> str:
        """بدء تسجيل الشاشة"""
        if duration <= 0:
            logger.error("Recording duration must be positive")
            return ""
        try:
            if self.is_recording:
                logger.warning("Already recording screen")
                return ""

            # إعداد مسار الحفظ
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
            self.output_path = str(RECORDINGS_DIR / f"screen_{timestamp}.avi")

            # الحصول على أبعاد الشاشة
            screen_size = tuple(map(int, pyautogui.size()))
            if len(screen_size) != 2 or min(screen_size) <= 0:
                raise RuntimeError("Invalid screen dimensions")

            # إعداد VideoWriter
            fourcc = cv2.VideoWriter_fourcc(*'XVID')
            self.video_writer = cv2.VideoWriter(
                self.output_path, fourcc, self.fps, screen_size
            )
            if not self.video_writer.isOpened():
                self.video_writer.release()
                self.video_writer = None
                raise RuntimeError("Failed to initialize the screen video writer")

            self._finalized = False
            self.is_recording = True

            # بدء خيط التسجيل
            self.recording_thread = threading.Thread(
                target=self._record_loop,
                args=(duration,),
                daemon=True
            )
            self.recording_thread.start()

            logger.info(f"Started screen recording: {self.output_path}")
            return self.output_path

        except Exception as e:
            logger.error(f"Start screen recording error: {e}")
            self.is_recording = False
            if self.video_writer:
                self.video_writer.release()
                self.video_writer = None
            return ""

    def _record_loop(self, duration: int):
        """حلقة تسجيل الشاشة"""
        start_time = time.monotonic()
        frame_time = 1 / self.fps
        next_frame = start_time
        try:
            while self.is_recording and (time.monotonic() - start_time) < duration:
                screenshot = pyautogui.screenshot()
                frame = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
                self.video_writer.write(frame)
                next_frame += frame_time
                time.sleep(max(0, next_frame - time.monotonic()))
        except Exception as e:
            logger.error(f"Screen recording error: {e}")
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
                logger.error("Screen recorder did not stop before the timeout")
                return ""
        if thread is not threading.current_thread():
            self._finalize_recording()
        path = Path(self.output_path) if self.output_path else None
        return str(path) if path and path.is_file() and path.stat().st_size > 0 else ""

    def _finalize_recording(self):
        with self._finalize_lock:
            if self._finalized:
                return
            self._finalized = True
            if self.video_writer:
                self.video_writer.release()
                self.video_writer = None
            self.recording_thread = None
            logger.info(f"Screen recording finalized: {self.output_path}")

    def get_status(self) -> dict:
        """حالة المسجل"""
        return {
            "recording": self.is_recording,
            "output_path": self.output_path if self.is_recording else None
        }

# Singleton
screen_recorder = ScreenRecorder()
