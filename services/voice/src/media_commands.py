"""Whole-utterance Russian commands for local media control."""

import re

from services.agent.desktop import APPS
from services.agent.media import MediaAction as A, MediaRequest, MediaSession


_DIRECT = {
    A.LIST: ("какие есть аудиовыходы", "какие есть аудио выходы", "список выходов", "покажи устройства вывода",
             "какие есть устройства вывода", "список устройств вывода", "какие есть выходы"),
    A.CURRENT: ("какой источник звука", "куда выводится звук", "какое устройство вывода", "куда идет звук", "какой сейчас выход", "текущий аудиовыход", "где играет звук"),
    A.BACK: ("верни прежний выход", "верни предыдущий выход", "верни звук обратно"),
    A.LEVEL: ("какая громкость", "какая сейчас громкость", "уровень громкости"),
    A.MUTE: ("выключить звук", "выключи звук", "отключи звук", "убери звук", "без звука"),
    A.UNMUTE: ("включи звук", "верни звук"),
    A.PAUSE: ("пауза", "поставь на паузу", "поставь музыку на паузу", "останови музыку"),
    A.PLAY: ("воспроизведи музыку", "включи воспроизведение", "включи музыку", "продолжи воспроизведение", "продолжи музыку", "возобнови воспроизведение"),
    A.NEXT: ("следующий трек", "следующая песня", "включи следующий трек", "переключи трек"),
    A.PREVIOUS: ("предыдущий трек", "предыдущая песня", "включи предыдущий трек"),
    A.CONFIRM: ("подтверждаю звук",),
}
_WORDS = ("ноль один два три четыре пять шесть семь восемь девять десять одиннадцать "
          "двенадцать тринадцать четырнадцать пятнадцать шестнадцать семнадцать восемнадцать девятнадцать")
_NUMBERS = {word: i for i, word in enumerate(_WORDS.split())}
_NUMBERS.update({"нуль": 0, "одну": 1, "две": 2, "сто": 100})
_TENS = "двадцать тридцать сорок пятьдесят шестьдесят семьдесят восемьдесят девяносто"
for i, word in enumerate(_TENS.split(), 2):
    _NUMBERS[word] = i * 10
    for j, unit in enumerate(_WORDS.split()[1:10], 1):
        _NUMBERS[word + " " + unit] = i * 10 + j


def _number(text):
    if re.fullmatch(r"[0-9]{1,3}", text):
        return int(text)
    return _NUMBERS.get(text)


def parse_media(text: str) -> MediaRequest | None:
    text = " ".join(text.casefold().replace("ё", "е").split()).strip(" .!?…")
    for action, phrases in _DIRECT.items():
        if text in phrases:
            return MediaRequest(action)
    switch = re.fullmatch(
        r"(?:переключи|переключить|переведи|выведи|перекинь|переключись|включи|выбери|поставь|смени)"
        r"(?: (?:вывод звука|звук|выход|источник звука|источник вывода звука|устройство вывода|аудиовыход))?"
        r"(?: с (?:наушников|колонок|монитора))? на (.+)"
        r"|(?:звук на|выбери выход|выбери устройство вывода|переключи выход|переключи звук на выход) (.+)", text)
    if switch:
        name = switch[1] or switch[2]
        if text.startswith("переключись на ") and any(name in app.aliases for app in APPS.values()):
            return None
        number = _number(re.sub(r"^(?:выход )?(?:номер )?", "", name))
        return MediaRequest(A.SWITCH, number if number is not None else name)

    text = re.sub(r"\s*(?:%|процент(?:а|ов)?)$", "", text)
    match = re.fullmatch(r"(?:(?:установи|поставь|сделай|выстави) )?громкость (?:на )?(.+)", text)
    if match:
        return MediaRequest(A.SET, _number(match[1]))
    match = re.fullmatch(
        r"(?:сделай )?(громче|тише|погромче|потише|прибавь|убавь|увеличь|уменьши)"
        r"(?: (?:громкость|звук))?(?: на (.+))?", text)
    if match:
        sign = -1 if match[1] in ("тише", "потише", "убавь", "уменьши") else 1
        amount = _number(match[2]) if match[2] else 5
        return MediaRequest(A.ADJUST, None if amount is None else sign * amount)
    return None


async def handle_media(text: str, session: MediaSession | None) -> str | None:
    request = parse_media(text)
    if session and session.pending and (not request or request.action != A.CONFIRM):
        session.cancel()
        if text.casefold().strip(" .!?") in ("отмена", "нет", "отмени"):
            return "Изменение звука отменено, сэр."
    if request is None:
        return None
    if not session:
        return "Управление звуком отключено. Запустите сеанс с параметром media."
    return (await session.execute(request)).message
