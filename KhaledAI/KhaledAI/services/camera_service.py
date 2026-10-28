"""
Camera Service - Real Camera Operations
خدمة الكاميرا الحقيقية
"""

import os
import time
import threading
from typing import Optional, Callable
from pathlib import Path
from datetime import datetime

import cv2

from ..core.config import PHOTOS_DIR, RECORDINGS_DIR
from ..utils.logger import get_logger

logger = get_logger("camera_service")

class CameraService:
    """خدمة الكاميرا الرئيسية"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.camera = None
        self.camera_index = 0
        self.is_recording = False
        self.video_writer = None
        self.recording_thread = None
        self.recording_path = ""
        self._lock = threading.RLock()
        self._camera_available = False
        self._availability_checked_at = 0.0

        self._initialized = True
        logger.info("Camera Service initialized")

    def _open_camera(self) -> bool:
        """فتح الكاميرا"""
        try:
            if self.camera is None:
                backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
                self.camera = cv2.VideoCapture(self.camera_index, backend)
                if not self.camera.isOpened():
                    self.camera.release()
                    self.camera = cv2.VideoCapture(self.camera_index)

                if not self.camera.isOpened():
                    self.camera.release()
                    self.camera = None
                    self._camera_available = False
                    self._availability_checked_at = time.monotonic()
                    logger.error("Failed to open camera")
                    return False

                self._camera_available = True
                self._availability_checked_at = time.monotonic()
                logger.info("Camera opened successfully")

            return True

        except Exception as e:
            logger.error(f"Open camera error: {e}")
            return False

    def _release_camera(self):
        """تحرير الكاميرا"""
        if self.camera:
            self.camera.release()
            self.camera = None
            logger.info("Camera released")

    def take_photo(self, save_path: Optional[str] = None) -> str:
        """التقاط صورة"""
        try:
            if self.is_recording:
                logger.warning("Cannot take a photo while video recording owns the camera")
                return ""
            if not self._open_camera():
                return ""

            # قراءة إطار
            ret, frame = self.camera.read()
            if not ret:
                logger.error("Failed to capture frame")
                self._release_camera()
                return ""

            # حفظ الصورة
            if not save_path:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                PHOTOS_DIR.mkdir(parents=True, exist_ok=True)
                save_path = str(PHOTOS_DIR / f"photo_{timestamp}.jpg")

            if not cv2.imwrite(save_path, frame):
                logger.error("OpenCV failed to write the photo")
                self._release_camera()
                return ""
            logger.info(f"Photo saved: {save_path}")

            # تحرير الكاميرا
            self._release_camera()

            return save_path

        except Exception as e:
            logger.error(f"Take photo error: {e}")
            self._release_camera()
            return ""

    def start_video_recording(self, duration: int = 30, save_path: Optional[str] = None) -> str:
        """بدء تسجيل فيديو"""
        try:
            if self.is_recording:
                logger.warning("Already recording")
                return ""

            if not self._open_camera():
                return ""

            # إعداد مسار الحفظ
            if not save_path:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
                save_path = str(RECORDINGS_DIR / f"video_{timestamp}.avi")

            self.recording_path = save_path

            # إعداد VideoWriter
            frame_width = int(self.camera.get(cv2.CAP_PROP_FRAME_WIDTH))
            frame_height = int(self.camera.get(cv2.CAP_PROP_FRAME_HEIGHT))
            if frame_width <= 0 or frame_height <= 0:
                self._release_camera()
                return ""
            fps = 20.0

            fourcc = cv2.VideoWriter_fourcc(*'XVID')
            self.video_writer = cv2.VideoWriter(save_path, fourcc, fps, (frame_width, frame_height))
            if not self.video_writer.isOpened():
                self.video_writer.release()
                self.video_writer = None
                self._release_camera()
                logger.error("Failed to initialize the video writer")
                return ""

            self.is_recording = True

            # بدء خيط التسجيل
            self.recording_thread = threading.Thread(
                target=self._record_video_loop,
                args=(duration,),
                daemon=True
            )
            self.recording_thread.start()

            logger.info(f"Started video recording: {save_path}")
            return save_path

        except Exception as e:
            logger.error(f"Start recording error: {e}")
            self.is_recording = False
            if self.video_writer:
                self.video_writer.release()
                self.video_writer = None
            self._release_camera()
            return ""

    def _record_video_loop(self, duration: int):
        """حلقة تسجيل الفيديو"""
        start_time = time.time()

        try:
            while self.is_recording and (time.time() - start_time) < duration:
                try:
                    ret, frame = self.camera.read()
                    if not ret:
                        logger.error("Camera frame read failed during recording")
                        break
                    self.video_writer.write(frame)
                    time.sleep(0.05)  # ~20 FPS
                except Exception as e:
                    logger.error(f"Recording error: {e}")
                    break
        finally:
            self._finish_video_recording()

    def _finish_video_recording(self):
        """Finalize the writer and release the camera exactly once."""
        with self._lock:
            self.is_recording = False
            if self.video_writer:
                self.video_writer.release()
                self.video_writer = None
            self._release_camera()
            self.recording_thread = None

    def stop_video_recording(self) -> str:
        """Stop recording, avoiding a worker joining itself."""
        path = self.recording_path
        self.is_recording = False
        thread = self.recording_thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout=10)
            if thread.is_alive():
                logger.error("Camera recorder did not stop before the timeout")
                return ""
        if not thread or thread is not threading.current_thread():
            self._finish_video_recording()
        return path if path and Path(path).is_file() else ""


    def get_camera_status(self) -> dict:
        """حالة الكاميرا"""
        try:
            if self.camera and self.camera.isOpened():
                return {
                    "available": True,
                    "recording": self.is_recording,
                    "resolution": (
                        int(self.camera.get(cv2.CAP_PROP_FRAME_WIDTH)),
                        int(self.camera.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    )
                }
            if time.monotonic() - self._availability_checked_at >= 10:
                # Probe occasionally rather than reopening the device every UI tick.
                backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
                test_cam = cv2.VideoCapture(self.camera_index, backend)
                self._camera_available = test_cam.isOpened()
                test_cam.release()
                self._availability_checked_at = time.monotonic()

            return {
                "available": self._camera_available,
                "recording": self.is_recording,
                "resolution": None
            }
        except Exception as e:
            logger.warning("Camera status check failed (%s)", type(e).__name__)
            return {"available": False, "recording": False, "resolution": None}

    def list_cameras(self) -> list:
        """قائمة الكاميرات المتاحة"""
        cameras = []
        for i in range(5):  # فحص أول 5 كاميرات
            try:
                backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
                cap = cv2.VideoCapture(i, backend)
                if cap.isOpened():
                    cameras.append({
                        "index": i,
                        "name": f"Camera {i}"
                    })
                cap.release()
            except:
                continue
        return cameras

# Singleton
camera_service = CameraService()
