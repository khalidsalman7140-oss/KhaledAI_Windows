"""
Mouse & Keyboard Controller with Hand Tracking
متحكم الماوس والكيبورد مع التحكم باليد
"""

import time
import threading
import os
from typing import Optional, Tuple
from enum import Enum
from dataclasses import dataclass

import pyautogui
import cv2
import numpy as np
from pynput import mouse, keyboard
import mediapipe as mp

from ..utils.logger import get_logger

logger = get_logger("mouse_keyboard")

class HandGesture(Enum):
    OPEN_PALM = "open_palm"      # فتح اليد - تحريك المؤشر
    FIST = "fist"                # قبضة - سحب
    PINCH = "pinch"              # قرص - نقرة
    TWO_FINGERS = "two_fingers"  # إصبعان - نقرة مزدوجة
    THUMB_UP = "thumb_up"        # إبهام للأعلى - تمرير للأعلى
    THUMB_DOWN = "thumb_down"    # إبهام للأسفل - تمرير للأسفل
    PEACE = "peace"              # علامة النصر - نقرة يمين
    UNKNOWN = "unknown"

@dataclass
class HandPosition:
    x: float
    y: float
    gesture: HandGesture
    confidence: float

class MouseKeyboardController:
    """متحكم الماوس والكيبورد"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.05

        self.screen_width, self.screen_height = pyautogui.size()

        # حالة التحكم باليد
        self.hand_control_active = False
        self.hand_tracking_thread = None
        self.camera = None
        self._hand_resource_lock = threading.RLock()
        self._dragging = False
        self.last_error = ""

        # MediaPipe
        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils
        self.hands = None

        self._initialized = True
        logger.info(f"Mouse & Keyboard Controller initialized. Screen: {self.screen_width}x{self.screen_height}")

    # ===== الماوس الأساسي =====
    def move_mouse(self, x: int, y: int):
        """تحريك الماوس"""
        try:
            pyautogui.moveTo(x, y)
            return True
        except Exception as e:
            logger.error(f"Move mouse error: {e}")
            return False

    def click(self, x: Optional[int] = None, y: Optional[int] = None, button: str = "left"):
        """نقرة"""
        try:
            if x is not None and y is not None:
                pyautogui.click(x, y, button=button)
            else:
                pyautogui.click(button=button)
            return True
        except Exception as e:
            logger.error(f"Click error: {e}")
            return False

    def double_click(self, x: Optional[int] = None, y: Optional[int] = None):
        """نقرة مزدوجة"""
        try:
            if x is not None and y is not None:
                pyautogui.doubleClick(x, y)
            else:
                pyautogui.doubleClick()
            return True
        except Exception as e:
            logger.error(f"Double click error: {e}")
            return False

    def right_click(self, x: Optional[int] = None, y: Optional[int] = None):
        """نقرة يمين"""
        try:
            if x is not None and y is not None:
                pyautogui.rightClick(x, y)
            else:
                pyautogui.rightClick()
            return True
        except Exception as e:
            logger.error(f"Right click error: {e}")
            return False

    def scroll(self, amount: int):
        """تمرير"""
        try:
            pyautogui.scroll(amount)
            return True
        except Exception as e:
            logger.error(f"Scroll error: {e}")
            return False

    def drag(self, start_x: int, start_y: int, end_x: int, end_y: int, duration: float = 0.5):
        """سحب"""
        try:
            pyautogui.moveTo(start_x, start_y)
            pyautogui.dragTo(end_x, end_y, duration=duration, button='left')
            return True
        except Exception as e:
            logger.error(f"Drag error: {e}")
            return False

    def get_position(self) -> Tuple[int, int]:
        """الحصول على موقع المؤشر"""
        try:
            return pyautogui.position()
        except:
            return (0, 0)

    # ===== الكيبورد =====
    def type_text(self, text: str, interval: float = 0.05):
        """كتابة نص"""
        if not text:
            return False
        return self._type_via_clipboard(text)

    def _type_via_clipboard(self, text: str):
        """كتابة عبر الحافظة (للنصوص المعقدة)"""
        try:
            import pyperclip
            try:
                previous_clipboard = pyperclip.paste()
            except Exception:
                previous_clipboard = None
            pyperclip.copy(text)
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(0.1)
            if previous_clipboard is not None:
                pyperclip.copy(previous_clipboard)
            logger.info("Text pasted from clipboard")
            return True
        except Exception as e:
            logger.error(f"Clipboard typing error: {e}")
            return False

    def press_key(self, key: str):
        """ضغط مفتاح"""
        try:
            pyautogui.press(key)
            return True
        except Exception as e:
            logger.error(f"Press key error: {e}")
            return False

    def hotkey(self, *keys):
        """ضغط مجموعة مفاتيح"""
        try:
            pyautogui.hotkey(*keys)
            return True
        except Exception as e:
            logger.error(f"Hotkey error: {e}")
            return False

    # ===== التحكم باليد (Hand Tracking) =====
    def start_hand_control(self, camera_index: int = 0) -> bool:
        """بدء التحكم باليد"""
        try:
            if self.hand_control_active:
                logger.warning("Hand control already active")
                return True

            self.last_error = ""
            # فتح الكاميرا
            backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
            self.camera = cv2.VideoCapture(camera_index, backend)
            if not self.camera.isOpened():
                self.last_error = f"Camera {camera_index} could not be opened"
                logger.error("Failed to open camera")
                self.camera.release()
                self.camera = None
                return False

            # تهيئة MediaPipe
            self.hands = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=1,
                min_detection_confidence=0.7,
                min_tracking_confidence=0.5
            )

            self.hand_control_active = True

            # بدء خيط التتبع
            self.hand_tracking_thread = threading.Thread(target=self._hand_tracking_loop, daemon=True)
            self.hand_tracking_thread.start()

            logger.info("Hand control started")
            return True

        except Exception as e:
            self.last_error = f"{type(e).__name__}: {e}"
            logger.error(f"Start hand control error: {e}")
            self.hand_control_active = False
            self._release_hand_control_resources()
            return False

    def stop_hand_control(self):
        """إيقاف التحكم باليد"""
        self.hand_control_active = False

        thread = self.hand_tracking_thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout=10)
            if thread.is_alive():
                logger.error("Hand-control thread did not stop before timeout")
                return
        if thread is not threading.current_thread():
            self._release_hand_control_resources()

    def _release_hand_control_resources(self):
        with self._hand_resource_lock:
            if self._dragging:
                try:
                    pyautogui.mouseUp()
                except Exception:
                    pass
                self._dragging = False
            if self.camera:
                self.camera.release()
                self.camera = None
            if self.hands:
                self.hands.close()
                self.hands = None
            self.hand_tracking_thread = None
            try:
                cv2.destroyAllWindows()
            except Exception as e:
                logger.debug(f"Window cleanup: {e}")
            logger.info("Hand control stopped")

    def _hand_tracking_loop(self):
        """حلقة تتبع اليد"""
        prev_x, prev_y = 0, 0
        smooth_factor = 0.3

        try:
            while self.hand_control_active:
                ret, frame = self.camera.read()
                if not ret:
                    time.sleep(0.05)
                    continue

                # قلب الصورة (مرآة)
                frame = cv2.flip(frame, 1)
                h, w, _ = frame.shape

                # تحويل إلى RGB
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

                # معالجة اليد
                results = self.hands.process(rgb_frame)

                if results.multi_hand_landmarks:
                    for hand_landmarks in results.multi_hand_landmarks:
                        # رسم المعالم
                        self.mp_drawing.draw_landmarks(
                            frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS
                        )

                        # استخراج موقع اليد
                        hand_pos = self._extract_hand_position(hand_landmarks, w, h)

                        # التعرف على الإيماءة
                        gesture = self._recognize_gesture(hand_landmarks)

                        # تنفيذ الإجراء
                        self._execute_gesture(gesture, hand_pos, prev_x, prev_y, smooth_factor)

                        prev_x, prev_y = hand_pos.x, hand_pos.y
                elif self._dragging:
                    pyautogui.mouseUp()
                    self._dragging = False

                # عرض الصورة
                cv2.imshow("Khaled AI - Hand Control", frame)

                # خروج بـ ESC
                if cv2.waitKey(1) & 0xFF == 27:
                    self.hand_control_active = False
                    break
        except Exception as e:
            logger.error(f"Hand tracking error: {e}")
        finally:
            self.hand_control_active = False
            self._release_hand_control_resources()

    def _extract_hand_position(self, landmarks, w: int, h: int) -> HandPosition:
        """استخراج موقع اليد"""
        # استخدام معصم اليد كمرجع
        wrist = landmarks.landmark[0]
        x = wrist.x * self.screen_width
        y = wrist.y * self.screen_height

        return HandPosition(x=x, y=y, gesture=HandGesture.UNKNOWN, confidence=1.0)

    def _recognize_gesture(self, landmarks) -> HandGesture:
        """التعرف على إيماءة اليد"""
        thumb_tip = landmarks.landmark[4]
        index_tip = landmarks.landmark[8]
        thumb_base = landmarks.landmark[2]
        finger_pairs = ((8, 6), (12, 10), (16, 14), (20, 18))
        extended = [
            landmarks.landmark[tip].y < landmarks.landmark[pip].y - 0.01
            for tip, pip in finger_pairs
        ]
        thumb_extended = abs(thumb_tip.x - thumb_base.x) > 0.08
        pinch_distance = (
            (thumb_tip.x - index_tip.x) ** 2 + (thumb_tip.y - index_tip.y) ** 2
        ) ** 0.5

        if extended[0] and pinch_distance < 0.045:
            return HandGesture.PINCH
        if all(extended):
            return HandGesture.OPEN_PALM
        if not any(extended) and not thumb_extended:
            return HandGesture.FIST
        if extended[0] and extended[1] and not extended[2] and not extended[3]:
            return HandGesture.PEACE if thumb_extended else HandGesture.TWO_FINGERS
        if thumb_extended and not any(extended):
            wrist = landmarks.landmark[0]
            return HandGesture.THUMB_UP if thumb_tip.y < wrist.y else HandGesture.THUMB_DOWN
        if extended[0] and extended[1]:
            return HandGesture.TWO_FINGERS
        return HandGesture.UNKNOWN

    def _execute_gesture(self, gesture: HandGesture, pos: HandPosition, 
                         prev_x: float, prev_y: float, smooth: float):
        """تنفيذ الإيماءة"""
        try:
            if gesture == HandGesture.FIST:
                if not self._dragging:
                    pyautogui.mouseDown()
                    self._dragging = True
                return

            if self._dragging:
                pyautogui.mouseUp()
                self._dragging = False

            if gesture == HandGesture.OPEN_PALM:
                # تحريك المؤشر مع تنعيم
                smooth_x = prev_x + (pos.x - prev_x) * smooth
                smooth_y = prev_y + (pos.y - prev_y) * smooth
                self.move_mouse(int(smooth_x), int(smooth_y))

            elif gesture == HandGesture.PINCH:
                # نقرة
                self.click()
                time.sleep(0.3)  # منع النقرات المتكررة

            elif gesture == HandGesture.TWO_FINGERS:
                # نقرة مزدوجة
                self.double_click()
                time.sleep(0.5)
            elif gesture == HandGesture.PEACE:
                self.right_click()
                time.sleep(0.5)

            elif gesture == HandGesture.THUMB_UP:
                # تمرير للأعلى
                self.scroll(100)

            elif gesture == HandGesture.THUMB_DOWN:
                # تمرير للأسفل
                self.scroll(-100)

        except Exception as e:
            logger.error(f"Execute gesture error: {e}")

    def is_hand_control_active(self) -> bool:
        """التحقق من حالة التحكم باليد"""
        return self.hand_control_active

# Singleton
mouse_keyboard = MouseKeyboardController()
