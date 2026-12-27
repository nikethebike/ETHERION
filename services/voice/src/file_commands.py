"""Direct Russian file commands. File contents never become model prompts."""

import re

from services.agent.files import FileSession

_DIRECT = {
    "какие папки доступны": ("roots",),
    "прочитай содержимое документа": ("read",),
    "прочитай содержимое документы": ("read",),  # Zipformer variant
    "прочитай этот файл": ("read",),
    "удали этот файл": ("trash",),
    "подтверждаю удаление": ("confirm", "trash"),
    "подтверждаю перенос": ("confirm", "move"),
    "отмени последнее действие": ("undo",),
    "отмени последние действия": ("undo",),  # Zipformer variant, always one operation
    "перемести последние фотографии в эту папку": ("photos",),
}
_NUMBERS = ("один", "два", "три", "четыре", "пять")


def parse_file(text):
    text = " ".join(text.split()).strip(" !?…").removesuffix(".")
    lower = text.casefold()
    if lower in _DIRECT:
        return _DIRECT[lower]
    match = re.fullmatch(r"(?:выбери )?файл номер (\w+)", lower)
    if match:
        n = match[1]
        if n in _NUMBERS:
            return "select", _NUMBERS.index(n) + 1
        return "select", int(n) if n in {"1", "2", "3", "4", "5"} else 0
    match = re.fullmatch(r"(?:покажи )?самые большие файлы(?: на диске ([a-z]|дэ|д|ди|си|с))?", lower)
    if match:
        drive = {"дэ": "d", "д": "d", "ди": "d", "си": "c", "с": "c"}.get(match[1], match[1])
        return "large", drive + ":" if drive else ""
    for action, pattern in (
        ("find", r"найди файл(?: с названием)? (.+)"),
        ("open", r"открой папку (.+)"),
        ("mkdir", r"создай папку (.+?) на (рабочем столе)"),
        ("mkdir", r"создай папку (.+?) в папке (.+)"),
        ("mkdir", r"создай папку (.+)"),
        ("read", r"прочитай (?:файл|документ|содержимое файла|содержимое документа) (.+)"),
        ("move", r"перемести (этот файл) в (эту папку)"),
        ("move", r"перемести (?:файл )?(.+?) в папку (.+)"),
        ("trash", r"удали файл (.+)"),
    ):
        match = re.fullmatch(pattern, text, re.IGNORECASE)
        if match:
            return action, *match.groups()
    return None


def handle_files(text: str, session: FileSession | None):
    request = parse_file(text)
    if session and session.pending and not request:
        session.pending = None
        if text.casefold().strip(" .!?") in ("отмена", "отмени", "нет"):
            return "Операция с файлами отменена."
    if not request:
        return None
    if not session:
        return "Доступ к файлам отключён. Разрешите папку при запуске."
    return session.execute(*request)
