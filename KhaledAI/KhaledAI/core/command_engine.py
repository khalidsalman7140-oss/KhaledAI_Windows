"""
Command Engine - Natural Language Understanding
محرك فهم الأوامر العربية الطبيعية
"""

import re
import json
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

from ..utils.logger import get_logger

logger = get_logger("command_engine")

class IntentType(Enum):
    # النظام
    WAKE = "wake"
    SLEEP = "sleep"
    GREETING = "greeting"
    HELP = "help"
    STATUS = "status"

    # التطبيقات
    OPEN_APP = "open_app"
    CLOSE_APP = "close_app"
    OPEN_FILE = "open_file"
    OPEN_FOLDER = "open_folder"

    # الكتابة
    TYPE_TEXT = "type_text"
    PRESS_KEY = "press_key"
    HOTKEY = "hotkey"

    # الماوس
    MOUSE_MOVE = "mouse_move"
    MOUSE_CLICK = "mouse_click"
    MOUSE_SCROLL = "mouse_scroll"
    HAND_CONTROL_START = "hand_control_start"
    HAND_CONTROL_STOP = "hand_control_stop"

    # الكاميرا والوسائط
    TAKE_PHOTO = "take_photo"
    RECORD_VIDEO = "record_video"
    STOP_RECORDING = "stop_recording"
    SCREENSHOT = "screenshot"
    SCREEN_RECORD = "screen_record"

    # الصوت
    VOLUME_UP = "volume_up"
    VOLUME_DOWN = "volume_down"
    VOLUME_MUTE = "volume_mute"
    PLAY_MUSIC = "play_music"
    STOP_MUSIC = "stop_music"
    RECORD_AUDIO = "record_audio"

    # النوافذ
    MINIMIZE_WINDOW = "minimize_window"
    MAXIMIZE_WINDOW = "maximize_window"
    CLOSE_WINDOW = "close_window"
    SWITCH_WINDOW = "switch_window"

    # النظام
    LOCK_COMPUTER = "lock_computer"
    SHUTDOWN = "shutdown"
    CANCEL_SHUTDOWN = "cancel_shutdown"
    RESTART = "restart"
    SLEEP_COMPUTER = "sleep_computer"

    # الملفات
    SEARCH_FILES = "search_files"
    CREATE_FILE = "create_file"
    CREATE_NOTE = "create_note"
    DELETE_FILE = "delete_file"
    COPY_FILE = "copy_file"

    # المتصفح
    OPEN_URL = "open_url"
    SEARCH_WEB = "search_web"

    # غير معروف
    UNKNOWN = "unknown"

@dataclass
class Command:
    """تمثيل الأمر المفهوم"""
    raw_text: str
    intent: IntentType
    entities: Dict
    confidence: float
    source: str  # voice, telegram, gui
    requires_confirmation: bool = False

class ArabicCommandEngine:
    """محرك فهم الأوامر العربية"""

    def __init__(self):
        self.patterns = self._build_patterns()
        self.app_aliases = self._build_app_aliases()
        logger.info("Command Engine initialized")

    def _build_patterns(self) -> List[Tuple[IntentType, List[str]]]:
        """بناء أنماط التعرف على الأوامر"""
        patterns = [
            # التحية والنظام
            (IntentType.WAKE, ["يا خالد", "ياخالد", "هيا خالد", "خالد"]),
            (IntentType.SLEEP, ["توقف", "اصمت", "اذهب للنوم", "انتظر", "استرح"]),
            (IntentType.GREETING, ["السلام عليكم", "مرحبا", "اهلا", "هلا", "صباح الخير", "مساء الخير"]),
            (IntentType.HELP, ["مساعدة", "مساعده", "ساعدني", "وش تقدر تسوي", "ماذا تستطيع ان تفعل", "الاوامر المتاحة"]),
            (IntentType.STATUS, ["الحالة", "حالة النظام", "كيف حالك", "وش مسوي", "ماذا تفعل"]),

            # الأوامر الأكثر تحديداً تسبق الكلمات العامة مثل "افتح" و"شغل".
            # ترتيبها مهم لأن المحلل يستخدم أول تطابق فقط.
            (IntentType.HAND_CONTROL_START, ["افتح الماوس", "شغل التحكم باليد", "تحكم باليد", "الماوس باليد", "ابدأ التحكم باليد", "شغل الماوس"]),
            (IntentType.HAND_CONTROL_STOP, ["اغلق الماوس", "اوقف التحكم باليد", "توقف عن التحكم", "اقفل الماوس", "اوقف الماوس"]),
            (IntentType.PLAY_MUSIC, ["شغل موسيقى", "شغل الموسيقى", "شغل اغنية", "تشغيل الموسيقى", "شغل الصوت"]),
            (IntentType.OPEN_URL, ["افتح الموقع", "افتح موقع", "ادخل على", "افتح الرابط", "تصفح الانترنت", "تصفح الإنترنت"]),
            (IntentType.LOCK_COMPUTER, ["اقفل الكمبيوتر", "قفل الجهاز", "اقفل الشاشة", "قفل الكمبيوتر"]),
            (IntentType.STOP_RECORDING, ["اوقف التسجيل", "أوقف التسجيل", "وقف التسجيل", "انه التسجيل", "أوقف الفيديو"]),
            (IntentType.STOP_MUSIC, ["اوقف الموسيقى", "أوقف الموسيقى", "وقف الموسيقى", "اوقف الاغنية", "أوقف الأغنية"]),
            (IntentType.OPEN_FILE, ["افتح الملف", "شغل الملف"]),
            (IntentType.OPEN_FOLDER, ["افتح المجلد", "افتح مجلد"]),
            (IntentType.COPY_FILE, ["انسخ الملف", "انسخ"]),
            (IntentType.CLOSE_APP, ["اغلق البرنامج", "اقفل البرنامج", "اخرج من", "انهي", "اطفي البرنامج"]),
            (IntentType.MOUSE_CLICK, ["انقر", "اضغط بالماوس", "كليك", "اضغط هنا"]),
            (IntentType.MOUSE_SCROLL, ["مرر", "اسكرول", "حرك للاسفل", "حرك للاعلى"]),

            # الكتابة
            (IntentType.TYPE_TEXT, ["اكتب", "اكتبي", "اكتب لي", "اكتب النص", "اكتب الاتي"]),
            (IntentType.PRESS_KEY, ["اضغط", "اضغطي", "اضغط على", "اضغط زر"]),

            # الكاميرا والوسائط
            (IntentType.TAKE_PHOTO, ["التقط صورة", "خذ صورة", "صورني", "التقط صوره", "خذ لي صورة", "التقط صورة من الكاميرا"]),
            (IntentType.RECORD_VIDEO, ["سجل فيديو", "سجل فيديوه", "التقط فيديو", "سجل مقطع", "سجل فيديو من الكاميرا"]),
            (IntentType.SCREENSHOT, ["خذ لقطة شاشة", "التقط الشاشة", "سكرين شوت", "لقطة شاشة", "خذ سكرين"]),
            (IntentType.SCREEN_RECORD, ["سجل الشاشة", "سجل سطح المكتب", "تسجيل الشاشة", "سجل الشاشه"]),

            # الصوت
            (IntentType.VOLUME_UP, ["ارفع الصوت", "زيد الصوت", "علي الصوت", "ارفع الصوت شوي"]),
            (IntentType.VOLUME_DOWN, ["اخفض الصوت", "قلل الصوت", "نقص الصوت", "اخفض الصوت شوي"]),
            (IntentType.VOLUME_MUTE, ["اكتم الصوت", "اسكت الصوت", "بدون صوت", "صامت"]),
            (IntentType.RECORD_AUDIO, ["سجل صوت", "سجل الصوت", "سجل تسجيل صوتي", "ابدأ التسجيل الصوتي"]),

            # النوافذ
            (IntentType.MINIMIZE_WINDOW, ["صغر النافذة", "تصغير النافذة", "صغر الشاشة", "تصغير"]),
            (IntentType.MAXIMIZE_WINDOW, ["كبر النافذة", "تكبير النافذة", "كبر الشاشة", "ملء الشاشة"]),
            (IntentType.CLOSE_WINDOW, ["اغلق النافذة", "اقفل النافذة", "اغلق النافذه"]),
            (IntentType.SWITCH_WINDOW, ["بدل النافذة", "غير النافذة", "التالي", "النافذة التالية", "بدل الشاشة"]),

            # النظام
            (IntentType.CANCEL_SHUTDOWN, ["الغاء الايقاف", "إلغاء الإيقاف", "الغاء إيقاف التشغيل", "إلغاء إيقاف التشغيل", "الغاء اعادة التشغيل"]),
            (IntentType.SHUTDOWN, ["اطفي الجهاز", "اطفي الكمبيوتر", "اغلق الجهاز", "اغلق الكمبيوتر", "shutdown"]),
            (IntentType.RESTART, ["اعد تشغيل الجهاز", "اعد تشغيل الكمبيوتر", "ريستارت", "اعادة التشغيل"]),

            # الملفات
            (IntentType.SEARCH_WEB, ["ابحث في النت", "ابحث في جوجل", "دور في النت", "ابحث عن في الانترنت"]),
            (IntentType.SEARCH_FILES, ["ابحث عن", "دور على", "لقى الملف", "ابحث عن ملف", "وين الملف"]),
            (IntentType.CREATE_FILE, ["انشئ ملف", "سوي ملف", "اعمل ملف", "انشئ ملف جديد"]),
            (IntentType.DELETE_FILE, ["احذف الملف", "امسح الملف", "احذف الملفات", "امسح"]),

            # Keep broad application verbs after all specific actions.
            (IntentType.OPEN_APP, ["افتح", "فتح", "ابدأ", "شغل البرنامج"]),
        ]
        return patterns

    def _build_app_aliases(self) -> Dict[str, str]:
        """أسماء التطبيقات وبدائلها"""
        return {
            "المفكرة": "notepad",
            "المفكره": "notepad",
            "نوت باد": "notepad",
            "المتصفح": "chrome",
            "الكروم": "chrome",
            "جوجل كروم": "chrome",
            "فايرفوكس": "firefox",
            "الحاسبة": "calc",
            "الالة الحاسبة": "calc",
            "الآلة الحاسبة": "calc",
            "الرسام": "mspaint",
            "بينت": "mspaint",
            "الاعدادات": "ms-settings:",
            "الإعدادات": "ms-settings:",
            "التحكم": "control",
            "لوحة التحكم": "control",
            "المهام": "taskmgr",
            "ادارة المهام": "taskmgr",
            "إدارة المهام": "taskmgr",
            "الملفات": "explorer",
            "المستكشف": "explorer",
            "ويندوز اكسبلورر": "explorer",
            "الصور": "ms-photos:",
            "الكاميرا": "microsoft.windows.camera:",
            "الكاميره": "microsoft.windows.camera:",
            "الحاسوب": "explorer",
            "سطح المكتب": "explorer",
            "اليوتيوب": "https://youtube.com",
            "جوجل": "https://google.com",
            "البريد": "outlook",
            "الايميل": "outlook",
            "الإيميل": "outlook",
            "واتساب": "https://web.whatsapp.com",
            "تيليجرام": "https://web.telegram.org",
            "تيلغرام": "https://web.telegram.org",
            "تيك توك": "https://tiktok.com",
            "انستقرام": "https://instagram.com",
            "تويتر": "https://twitter.com",
            "اكس": "https://x.com",
            "فيسبوك": "https://facebook.com",
            "وورد": "winword",
            "مايكروسوفت وورد": "winword",
            "اكسل": "excel",
            "باوربوينت": "powerpnt",
            "باور بوينت": "powerpnt",
            "vlc": "vlc",
            "في ال سي": "vlc",
            "الميديا بلاير": "wmplayer",
            "ميديا بلاير": "wmplayer",
            "سبوتيفاي": "spotify",
            "notepad": "notepad",
            "chrome": "chrome",
            "google chrome": "chrome",
            "firefox": "firefox",
            "calculator": "calc",
            "paint": "mspaint",
            "explorer": "explorer",
            "settings": "ms-settings:",
            "task manager": "taskmgr",
            "word": "winword",
            "excel": "excel",
            "powerpoint": "powerpnt",
            "spotify": "spotify",
            "outlook": "outlook",
            "الساعة": "ms-clock:",
            "الطقس": "bingweather:",
            "الحاسبة": "calc",
            "cmd": "cmd",
            "سي ام دي": "cmd",
            "الطرفية": "cmd",
            "powershell": "powershell",
            "باورشل": "powershell",
        }

    def parse(self, text: str, source: str = "voice") -> Command:
        """تحليل النص وفهم المقصود"""
        text = text.strip()
        text_lower = text.lower()

        logger.info(f"Parsing command: {text} from {source}")

        # Keep commands whose payload can itself contain another intent phrase
        # (for example, typing "السلام عليكم") ahead of substring matching.
        if re.match(r"^(?:اكتب ملاحظة|أنشئ ملاحظة|انشئ ملاحظة|دون ملاحظة|سجل ملاحظة)\b", text):
            entities = self._extract_entities(text, IntentType.CREATE_NOTE)
            return Command(
                raw_text=text,
                intent=IntentType.CREATE_NOTE,
                entities=entities,
                confidence=0.9,
                source=source,
            )
        if re.match(r"^(?:اكتب|اكتبي)\b", text):
            return self._parse_type_command(text, source)

        # البحث عن نمط مطابق
        for intent, keywords in self.patterns:
            for keyword in keywords:
                if keyword in text_lower or keyword in text:
                    entities = self._extract_entities(text, intent)
                    confidence = self._calculate_confidence(text, keyword)

                    cmd = Command(
                        raw_text=text,
                        intent=intent,
                        entities=entities,
                        confidence=confidence,
                        source=source,
                        requires_confirmation=self._needs_confirmation(intent)
                    )

                    logger.info(f"Intent detected: {intent.value} with confidence {confidence}")
                    return cmd

        # محاولة استخراج النص للكتابة
        if any(w in text for w in ["اكتب", "اكتبي"]):
            return self._parse_type_command(text, source)

        # غير معروف
        return Command(
            raw_text=text,
            intent=IntentType.UNKNOWN,
            entities={"raw": text},
            confidence=0.3,
            source=source
        )

    def _extract_entities(self, text: str, intent: IntentType) -> Dict:
        """استخراج الكيانات من النص"""
        entities = {}

        if intent == IntentType.OPEN_APP:
            # البحث عن اسم التطبيق
            for arabic_name, app_path in self.app_aliases.items():
                if arabic_name.lower() in text.lower():
                    entities["app_name"] = arabic_name
                    entities["app_path"] = app_path
                    break
            else:
                # محاولة استخراج أي كلمة بعد "افتح"
                match = re.search(r'(?:افتح|فتح|شغل|ابدأ)\s+(.+)', text)
                if match:
                    entities["app_name"] = match.group(1).strip()

        elif intent == IntentType.CLOSE_APP:
            for alias, app_path in self.app_aliases.items():
                if alias.lower() in text.lower():
                    entities["app_name"] = app_path
                    break
            else:
                match = re.search(r'(?:اغلق البرنامج|اقفل البرنامج|اخرج من|انهي|اطفي البرنامج)\s+(.+)', text)
                if match:
                    entities["app_name"] = match.group(1).strip()

        elif intent == IntentType.OPEN_FILE:
            match = re.search(r'(?:افتح الملف|شغل الملف)\s+(.+)', text)
            if match:
                entities["path"] = match.group(1).strip().strip('"\'')

        elif intent == IntentType.OPEN_FOLDER:
            match = re.search(r'(?:افتح المجلد|افتح مجلد)\s+(.+)', text)
            if match:
                entities["path"] = match.group(1).strip().strip('"\'')

        elif intent == IntentType.COPY_FILE:
            match = re.search(r'(?:انسخ الملف|انسخ)\s+(.+?)\s+(?:إلى|الى)\s+(.+)', text)
            if match:
                entities["source"] = match.group(1).strip().strip('"\'')
                entities["destination"] = match.group(2).strip().strip('"\'')

        elif intent == IntentType.DELETE_FILE:
            match = re.search(r'(?:احذف الملف|امسح الملف|احذف الملفات|امسح)\s+(.+)', text)
            if match:
                entities["path"] = match.group(1).strip().strip('"\'')

        elif intent == IntentType.CREATE_FILE:
            match = re.search(r'(?:انشئ ملف|سوي ملف|اعمل ملف)\s+(.+)', text)
            if match:
                entities["path"] = match.group(1).strip().strip('"\'')

        elif intent == IntentType.CREATE_NOTE:
            match = re.search(r'(?:اكتب ملاحظة|أنشئ ملاحظة|انشئ ملاحظة|دون ملاحظة|سجل ملاحظة)\s+(.+)', text)
            if match:
                entities["content"] = match.group(1).strip()

        elif intent == IntentType.TYPE_TEXT:
            # استخراج النص المطلوب كتابته
            match = re.search(r'(?:اكتب(?:ي)?(?:\s+لي)?|اكتب\s+النص|اكتب\s+الاتي)\s+(.+)', text)
            if match:
                entities["text"] = match.group(1).strip()

        elif intent == IntentType.SEARCH_FILES:
            match = re.search(r'(?:ابحث عن|دور على)\s+(.+)', text)
            if match:
                entities["query"] = match.group(1)

        elif intent == IntentType.SEARCH_WEB:
            match = re.search(
                r'(?:ابحث في النت|ابحث في جوجل|دور في النت|ابحث عن في الانترنت)\s*(?:عن|على)?\s*(.+)',
                text,
            )
            if match:
                entities["query"] = match.group(1).strip()

        elif intent == IntentType.OPEN_URL:
            match = re.search(
                r'(?:افتح الموقع|افتح موقع|ادخل على|افتح الرابط|افتح)\s+(?:الرابط\s+)?(.+)',
                text,
            )
            if match:
                entities["url"] = match.group(1)

        return entities

    def _calculate_confidence(self, text: str, matched_keyword: str) -> float:
        """حساب درجة الثقة"""
        # كلما كان النص أقرب للكلمة المفتاحية، كانت الثقة أعلى
        if text == matched_keyword:
            return 0.95
        elif matched_keyword in text:
            return 0.85
        else:
            return 0.7

    def _needs_confirmation(self, intent: IntentType) -> bool:
        """تحديد ما إذا كان الأمر يحتاج تأكيد"""
        confirmation_intents = [
            IntentType.SHUTDOWN,
            IntentType.RESTART,
            IntentType.DELETE_FILE,
            IntentType.LOCK_COMPUTER
        ]
        return intent in confirmation_intents

    def _parse_type_command(self, text: str, source: str) -> Command:
        """تحليل أمر الكتابة"""
        # أنماط مختلفة لأمر الكتابة
        patterns = [
            r'اكتب لي\s+(.+)',
            r'اكتب النص\s+(.+)',
            r'اكتب الاتي\s+(.+)',
            r'اكتبي\s+(.+)',
            r'اكتب\s+(.+)',
        ]

        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                text_to_type = match.group(1).strip()
                # إزالة علامات الاقتباس إن وجدت
                text_to_type = text_to_type.strip('"\'')

                return Command(
                    raw_text=text,
                    intent=IntentType.TYPE_TEXT,
                    entities={"text": text_to_type},
                    confidence=0.9,
                    source=source
                )

        return Command(
            raw_text=text,
            intent=IntentType.TYPE_TEXT,
            entities={"text": ""},
            confidence=0.5,
            source=source
        )

# Singleton
command_engine = ArabicCommandEngine()
