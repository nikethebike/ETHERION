"""Russian memory commands are handled locally, without model-generated writes."""

import json
import re
from uuid import uuid4

from etherion_conversation import Memory, MemoryStore


UPDATE_REPORT = (
    "Сэр, теперь у меня есть долговременная память. "
    "По вашей просьбе я запомню ваши предпочтения, привычки и важные события. "
    "Я вспомню их и после перезапуска. "
    "Вы можете спросить, что я помню, исправить запись или попросить меня её забыть. "
    "Я также могу отвечать кратко или подробно. "
    "Все записи хранятся на вашем компьютере. "
    "Всегда к вашим услугам, сэр."
)
_STYLES = {
    "кратко": "Use one or two concise sentences.",
    "подробно": "Give a detailed explanation with examples when useful.",
}
_NUMBERS = ("ноль", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять", "десять")
_FIELDS = {
    "имя": r"меня зовут|моё имя|мое имя",
    "любимый цвет": r"мой любимый цвет",
    "любимый напиток": r"мой любимый напиток",
    "любимый фильм": r"мой любимый фильм",
    "любимая музыка": r"моя любимая музыка",
    "день рождения": r"мой день рождения|у меня день рождения",
    "обращение": r"называй меня",
}
_QUESTIONS = {
    "как меня зовут": "имя", "какое у меня имя": "имя",
    "когда у меня день рождения": "день рождения",
    "как ты ко мне обращаешься": "обращение",
}
_LIST = {"что ты помнишь", "что ты помнишь обо мне", "что ты знаешь обо мне",
         "покажи память", "мои воспоминания", "список воспоминаний"}
_DISABLED = "Долговременная память отключена для этого сеанса."
_MISSING = "Такой записи в моей памяти нет, сэр."


def _normal(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold().replace("ё", "е")))


def _label(entry: Memory) -> str:
    return entry.value if entry.topic.startswith("note:") else f"{entry.topic} — {entry.value}"


def _find(entries, target):
    target = re.sub(r"^(?:про |о |мой |мою |мое |моя )", "", _normal(target))
    number = re.fullmatch(r"(?:запись |воспоминание )(?:номер )?(\w+)", target)
    if number:
        word = number[1]
        key = str(_NUMBERS.index(word)) if word in _NUMBERS else word
        return [e for e in entries if str(e.id) == key]
    if not target:
        return []
    exact = [e for e in entries if target in (_normal(e.topic), _normal(e.value), _normal(_label(e)))]
    return exact or [e for e in entries if f" {target} " in f" {_normal(_label(e))} "]


def _describe(entries) -> str:
    if not entries:
        return _MISSING
    return " ".join(f"Запись {e.id}. {_label(e)}." for e in entries)


def _field(text):
    for topic, pattern in _FIELDS.items():
        match = re.fullmatch(rf"(?:{pattern})[\s,:—-]+(.+)", text, re.I)
        if match:
            return topic, match[1].strip()
    return "note:" + uuid4().hex, text


class PersonalMemory:
    def __init__(self, store: MemoryStore | None):
        self.store = store
        self.entries = ()

    def refresh(self) -> bool:
        current = self.store.entries() if self.store else ()
        changed = not set(self.entries).issubset(current)
        self.entries = current
        return changed

    def handle(self, text: str) -> str | None:
        text = " ".join(text.split()).strip(" .!?…")
        intent = _normal(text)
        if intent in {"что нового в эфирионе", "что нового в эферионе", "что нового в эфиреоне"}:
            return UPDATE_REPORT if self.store else _DISABLED
        topic = _QUESTIONS.get(intent)
        for field in _FIELDS:
            if intent in {f"какой мой {field}", f"какая моя {field}", f"когда мой {field}"}:
                topic = field
        if topic:
            if not self.store:
                return _DISABLED
            found = [e for e in self.entries if e.topic == topic]
            if not found:
                return _MISSING
            if topic == "имя":
                return f"Вас зовут {found[0].value}."
            possessive = "Ваша" if topic == "любимая музыка" else "Ваш"
            if topic == "обращение":
                return f"Вы просили называть вас {found[0].value}."
            return f"{possessive} {_label(found[0])}."

        if intent in _LIST or intent.startswith(("найди в памяти ", "что ты помнишь про ")):
            if not self.store:
                return _DISABLED
            if intent in _LIST:
                return _describe(self.entries) if self.entries else "Я пока ничего не сохранил, сэр."
            query = re.sub(r"^(найди в памяти|что ты помнишь про) ", "", intent)
            return _describe(_find(self.entries, query))

        if intent in ("отвечай кратко", "отвечай подробно", "отвечай как обычно"):
            if not self.store:
                return _DISABLED
            style = intent.removeprefix("отвечай ")
            if style == "как обычно":
                for entry in self.entries:
                    if entry.topic == "стиль":
                        self.store.change(entry, None)
            else:
                self.store.save("стиль", style)
            return f"Хорошо, сэр. Буду отвечать {style}."

        if not re.match(r"^(запомни|исправь|забудь|называй меня)\b", intent):
            return None
        if not self.store:
            return _DISABLED
        if intent.startswith(("запомни", "называй меня")):
            fact = re.sub(r"^запомни\b[\s,:—-]*(?:что\s+)?", "", text, flags=re.I)
            key, value = _field(fact)
            if not _normal(value):
                return "Что именно мне запомнить, сэр?"
            if not value or len(value) > 300 or intent == "называй меня":
                return "Скажите, что запомнить, одной фразой до трёхсот символов."
            if key.startswith("note:") and any(_normal(e.value) == _normal(value) for e in self.entries):
                return "Я уже помню это, сэр."
            self.store.save(key, value)
            return "Запомнил, сэр."

        if intent in {"забудь", "забудь все", "забудь все записи", "исправь"}:
            return "Уточните, пожалуйста, какую запись. Можно назвать её номер."
        deleting = intent.startswith("забудь")
        target = re.sub(r"^(забудь|исправь)\b[\s,:—-]*", "", text, flags=re.I)
        value = None
        if not deleting:
            parts = re.split(r"\s+на\s+", target, maxsplit=1, flags=re.I)
            if len(parts) != 2 or not 1 <= len(parts[1]) <= 300:
                return "Скажите, например, исправь мой любимый цвет на синий."
            target, value = parts
        if not deleting and not _normal(target):
            return "Укажите запись, которую нужно исправить."
        matches = _find(self.entries, target)
        if not matches:
            return _MISSING
        if len(matches) > 1:
            return "Нашёл несколько записей. Уточните номер записи, сэр."
        entry = matches[0]
        if entry.topic == "стиль" and value is not None and value not in _STYLES:
            return "Выберите краткий или подробный стиль."
        if not self.store.change(entry, value):
            return "Запись уже изменилась. Проверьте её ещё раз."
        return "Забыл, сэр." if deleting else "Исправил, сэр."

    def style(self) -> str:
        value = next((e.value for e in self.entries if e.topic == "стиль"), "")
        return _STYLES.get(value, "")

    def context(self, question: str) -> str:
        """Only attach relevant data to the user turn, never to system instructions."""
        words = {w[:4] for w in _normal(question).split() if len(w) >= 4}
        ranked = []
        for entry in self.entries:
            if entry.topic == "стиль":
                continue
            label = _label(entry)
            overlap = words.intersection(w[:4] for w in _normal(label).split())
            score = 10 if entry.topic == "обращение" else len(overlap)
            if score:
                ranked.append((score, entry.id, label))
        notes = []
        for _, _, label in sorted(ranked, reverse=True):
            data = json.dumps([*notes, label], ensure_ascii=False)
            if len(data.encode("utf-8")) <= 650:
                notes.append(label)
            if len(notes) == 3:
                break
        return json.dumps(notes, ensure_ascii=False) if notes else ""
