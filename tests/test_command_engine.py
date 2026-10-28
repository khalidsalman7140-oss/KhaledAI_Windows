import pytest

from KhaledAI.core.command_engine import IntentType, command_engine
from KhaledAI.services.wake_word import extract_command_after_wake


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("افتح المتصفح", IntentType.OPEN_APP),
        ("أوقف التسجيل", IntentType.STOP_RECORDING),
        ("أوقف الموسيقى", IntentType.STOP_MUSIC),
        ("خذ لقطة شاشة", IntentType.SCREENSHOT),
        ("افتح المجلد C:\\Users\\Khaled\\Downloads", IntentType.OPEN_FOLDER),
        ("افتح الملف C:\\Users\\Khaled\\readme.txt", IntentType.OPEN_FILE),
        ("ابدأ التسجيل الصوتي", IntentType.RECORD_AUDIO),
        ("ابحث في جوجل عن الطقس", IntentType.SEARCH_WEB),
        ("افتح الرابط https://example.com", IntentType.OPEN_URL),
        ("إلغاء الإيقاف", IntentType.CANCEL_SHUTDOWN),
    ],
)
def test_specific_intents_win_over_general_patterns(text, intent):
    assert command_engine.parse(text).intent is intent


def test_arabic_text_after_write_command_is_preserved():
    command = command_engine.parse("اكتب لي السلام عليكم")
    assert command.intent is IntentType.TYPE_TEXT
    assert command.entities["text"] == "السلام عليكم"


def test_delete_file_requires_confirmation_and_captures_path():
    command = command_engine.parse("احذف الملف C:\\Users\\Khaled\\old.txt")
    assert command.intent is IntentType.DELETE_FILE
    assert command.entities["path"] == "C:\\Users\\Khaled\\old.txt"
    assert command.requires_confirmation is True


def test_copy_file_extracts_source_and_destination():
    command = command_engine.parse("انسخ الملف C:\\a.txt إلى C:\\backup\\a.txt")
    assert command.intent is IntentType.COPY_FILE
    assert command.entities == {
        "source": "C:\\a.txt",
        "destination": "C:\\backup\\a.txt",
    }


def test_web_search_keeps_the_user_query():
    command = command_engine.parse("ابحث في جوجل عن الطقس")
    assert command.entities["query"] == "الطقس"


def test_open_link_extracts_only_the_url():
    command = command_engine.parse("افتح الرابط https://example.com")
    assert command.entities["url"] == "https://example.com"


def test_close_app_resolves_known_alias_to_executable_name():
    command = command_engine.parse("اغلق البرنامج المفكرة")
    assert command.intent is IntentType.CLOSE_APP
    assert command.entities["app_name"] == "notepad"


def test_notes_are_not_misclassified_as_keyboard_typing():
    command = command_engine.parse("اكتب ملاحظة اتصل بالطبيب غداً")
    assert command.intent is IntentType.CREATE_NOTE
    assert command.entities["content"] == "اتصل بالطبيب غداً"


def test_unknown_text_is_never_silently_converted_to_a_shell_command():
    command = command_engine.parse("نفذ هذا الأمر في موجه الأوامر")
    assert command.intent is IntentType.UNKNOWN


@pytest.mark.parametrize(
    ("phrase", "command"),
    [
        ("يا أحمد افتح المفكرة", "افتح المفكرة"),
        ("يا سارة، خذ لقطة شاشة", "خذ لقطة شاشة"),
        ("hey khaled open chrome", "open chrome"),
        ("يا خالد", ""),
    ],
)
def test_wake_phrase_accepts_arbitrary_names_and_preserves_trailing_command(phrase, command):
    assert extract_command_after_wake(phrase) == command


def test_wake_parser_does_not_activate_on_unaddressed_speech():
    assert extract_command_after_wake("افتح المفكرة") is None