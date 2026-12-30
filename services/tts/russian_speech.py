"""Russian speech preparation. Only the synthesis prompt is changed."""
import json
import re
from datetime import date
from pathlib import Path

ONES = "ноль один два три четыре пять шесть семь восемь девять".split()
TEENS = "десять одиннадцать двенадцать тринадцать четырнадцать пятнадцать шестнадцать семнадцать восемнадцать девятнадцать".split()
TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят", "семьдесят", "восемьдесят", "девяносто"]
HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот", "семьсот", "восемьсот", "девятьсот"]
SCALES = [(), ("тысяча", "тысячи", "тысяч")] + [
    (s, s+"а", s+"ов") for s in ("миллион", "миллиард", "триллион", "квадриллион")
]
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
DAYS = ("первое второе третье четвёртое пятое шестое седьмое восьмое девятое десятое "
        "одиннадцатое двенадцатое тринадцатое четырнадцатое пятнадцатое шестнадцатое "
        "семнадцатое восемнадцатое девятнадцатое двадцатое").split()


def form(n, forms):
    if 11 <= n % 100 <= 14:
        return forms[2]
    return forms[0] if n % 10 == 1 else forms[1] if 2 <= n % 10 <= 4 else forms[2]


def cardinal(n, feminine=False):
    if not n:
        return ONES[0]
    groups = []
    for i, scale in enumerate(SCALES):
        n, group = divmod(n, 1000)
        if not group:
            continue
        hundreds, rest = divmod(group, 100)
        tens, ones = divmod(rest, 10)
        words = [HUNDREDS[hundreds]]
        if tens == 1:
            words.append(TEENS[ones])
        else:
            words.append(TENS[tens])
            if ones:
                female = i == 1 or (i == 0 and feminine)
                words.append(("", "одна", "две")[ones] if female and ones <= 2 else ONES[ones])
        if scale:
            words.append(form(group, scale))
        groups.append(" ".join(filter(None, words)))
    return " ".join(reversed(groups))


def year_genitive(year):
    if year == 2000:
        return "двухтысячного"
    if not 1900 < year < 2100:
        return str(year)
    last = year % 100
    tail = last if last <= 20 or last % 10 == 0 else last % 10
    ordinal = DAYS[tail-1] if tail <= 20 else {
        30: "тридцатое", 40: "сороковое", 50: "пятидесятое", 60: "шестидесятое",
        70: "семидесятое", 80: "восьмидесятое", 90: "девяностое",
    }[tail]
    return cardinal(year-tail) + " " + ("третьего" if tail == 3 else ordinal[:-2]+"ого")


def calendar_day(m):
    d, month, year = map(int, m[0].split("."))
    try:
        date(year, month, d)
    except ValueError:
        return m[0]
    day = DAYS[d-1] if d <= 20 else "тридцатое" if d == 30 else cardinal(d-d%10)+" "+DAYS[d%10-1]
    return f"{day} {MONTHS[month-1]} {year_genitive(year)} года"


def clock(m):
    h, minutes = map(int, m[0].split(":"))
    return (cardinal(h)+" "+form(h, ("час", "часа", "часов"))+" "+
            cardinal(minutes, True)+" "+form(minutes, ("минута", "минуты", "минут")))


UNITS = {
    "км/ч": ("километр в час", "километра в час", "километров в час"),
    "км/с": ("километр в секунду", "километра в секунду", "километров в секунду"),
    "м/с": ("метр в секунду", "метра в секунду", "метров в секунду"),
    "°C": ("градус Цельсия", "градуса Цельсия", "градусов Цельсия"),
    "°С": ("градус Цельсия", "градуса Цельсия", "градусов Цельсия"),
    "°": ("градус", "градуса", "градусов"),
    "%": ("процент", "процента", "процентов"),
    "₽": ("рубль", "рубля", "рублей"),
    "руб": ("рубль", "рубля", "рублей"),
    "мин": ("минута", "минуты", "минут"),
    "ч": ("час", "часа", "часов"),
    "сек": ("секунда", "секунды", "секунд"),
    "тыс": SCALES[1], "млн": SCALES[2], "млрд": SCALES[3], "трлн": SCALES[4],
}
for key, stem in {"м": "метр", "км": "километр", "см": "сантиметр", "мм": "миллиметр",
                  "кг": "килограмм", "градусов": "градус", "метров": "метр", "процентов": "процент",
                  "МГц": "мегагерц", "кГц": "килогерц", "Гц": "герц",
                  "ГБ": "гигабайт", "МБ": "мегабайт"}.items():
    UNITS[key] = (stem, stem+"а", stem+"ов")

ABBR = {
    "РФ": "эр эф", "США": "эс ша а", "СНГ": "эс эн гэ", "ЕС": "е эс", "ООН": "о о эн",
    "МКС": "эм ка эс", "МЧС": "эм че эс", "СМИ": "сми", "СССР": "эс эс эс эр",
    "ГЭС": "гэс", "АЭС": "а э эс", "КПП": "ка пэ пэ", "ИИ": "и и",
    "GPS": "джи пи эс", "ISS": "ай эс эс", "NASA": "Наса", "IP": "ай пи",
    "SDR": "эс ди ар", "FM": "эф эм", "AM": "эй эм", "USB": "ю эс би",
    "UTC": "ю ти си", "МСК": "московское время", "Open-Meteo": "Опен Метео",
    "км/ч": "километров в час", "м/с": "метров в секунду", "км/с": "километров в секунду",
    "М.А.Р.К.": "Марк", "т. е.": "то есть", "т.е.": "то есть",
    "т. д.": "так далее", "т.д.": "так далее", "т. п.": "тому подобное", "т.п.": "тому подобное",
    "ул.": "улица", "обл.": "область", "им.": "имени", "руб.": "рублей",
}
STRESS = json.loads(Path(__file__).with_name("pronunciation.ru.json").read_text("utf8"))


def alternatives(words):
    return "|".join(map(re.escape, sorted(words, key=len, reverse=True)))


# Protect structured identifiers from partial numeric replacements.
TOKEN = re.compile(
    r"(?P<keep>https?://\S+|\b[\w.+-]+@[\w.-]+|\b\d+(?:\.\d+){3}\b|"
    r"\b[A-Za-zА-Яа-яЁё]+-\d+\b|\b\d{1,2}:\d\d:\d\d\b)|"
    r"(?<!\w)(?P<date>\d{1,2}\.\d{1,2}\.\d{4})(?!\w)|"
    r"(?<!\w)(?P<time>(?:[01]?\d|2[0-3]):[0-5]\d)(?!\w)|"
    r"(?<!\w)(?P<abbr>"+alternatives(ABBR)+r")(?!\w)|"
    r"(?<!\w)(?P<sign>[+−-]?)(?P<number>\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)"
    r"(?P<decimal>[.,]\d+)?(?:[ \u00a0\u202f]*(?P<unit>"+alternatives(UNITS)+r"))?(?!\w)"
)
ACCENT = re.compile(r"(?<![\w\u0301])[А-Яа-яЁё]+(?![\w\u0301])")


def quantity(m):
    raw = "".join(m["number"].split())
    unit = m["unit"]
    fraction = (m["decimal"] or "")[1:]
    prefix = {"-": "минус ", "−": "минус ", "+": "плюс ", "": ""}[m["sign"]]
    if len(raw) > 18 or len(fraction) > 3 or (len(raw) > 1 and raw.startswith("0")):
        return m[0]
    n = int(raw)
    if (unit and n < 100 and not fraction and unit not in ("мин", "сек", "тыс")
            and re.search(r"\b(?:от|до|около|более|менее|свыше)\s+$", m.string[max(0, m.start()-12):m.start()], re.I)):
        _, few, many = UNITS[unit]
        return prefix+genitive(n)+" "+form(n, (few, many, many))
    words = cardinal(n, bool(fraction) or unit in ("мин", "сек", "тыс"))
    if fraction:
        f = int(fraction)
        base = ("десят", "сот", "тысячн")[len(fraction)-1]
        words += " "+form(n, ("целая", "целых", "целых"))+" "+cardinal(f, True)
        words += " "+form(f, (base+"ая", base+"ых", base+"ых"))
    if unit:
        forms = UNITS[unit]
        words += " "+(forms[1] if fraction else form(n, forms))
    return prefix+words


def replace(m):
    if m["keep"]:
        return m[0]
    if m["date"]:
        return calendar_day(m)
    if m["time"]:
        return clock(m)
    if m["abbr"]:
        return ABBR[m[0]]
    return quantity(m)


def accent(m):
    word = m[0]
    value = STRESS.get(word.lower())
    if not value:
        return word
    return value[0].upper()+value[1:] if word[0].isupper() else value


GENITIVE = ("нуля одного двух трёх четырёх пяти шести семи восьми девяти десяти одиннадцати "
            "двенадцати тринадцати четырнадцати пятнадцати шестнадцати семнадцати восемнадцати девятнадцати").split()
GEN_TENS = ["", "", "двадцати", "тридцати", "сорока", "пятидесяти", "шестидесяти",
            "семидесяти", "восьмидесяти", "девяноста"]


def genitive(n):
    if n < 20:
        return GENITIVE[n]
    return GEN_TENS[n//10]+(" "+GENITIVE[n%10] if n%10 else "")


def temperature_range(m):
    a, low, b, high = m.groups()
    unit = form(int(high), ("градуса", "градусов", "градусов"))
    return f"от {a or ''}{genitive(int(low))} до {b or ''}{genitive(int(high))} {unit}"


def spoken_year(m):
    prep, digits, unit = m.groups()
    gen = year_genitive(int(digits))
    if unit == "году" or (prep and unit == "г."):
        return (prep or "")+gen[:-3]+("ем" if gen.endswith("его") else "ом")+" году"
    if unit == "года":
        return (prep or "")+gen+" года"
    if gen.endswith("ьего"):
        ordinal = gen[:-4]+"ий"
    elif gen.endswith(("второго", "шестого", "седьмого", "восьмого", "сорокового")):
        ordinal = gen[:-3]+"ой"
    else:
        ordinal = gen[:-3]+"ый"
    return (prep or "")+ordinal+" год"


def prepare_russian(text):
    text = re.sub(r"\bот (минус )?(\d{1,2}) до (минус )?(\d{1,2}) градусов\b", temperature_range, text)
    text = re.sub(r"(?<![\w.])([Вв] )?(19(?:0[1-9]|[1-9]\d)|20\d\d) (году\b|года\b|год\b|г\.)", spoken_year, text)
    text = re.sub(r"(?<=\d) (тыс|млн|млрд|трлн|руб)\.(?= [а-яё])", r" \1", text)
    text = re.sub(r"(?<=\d) с(?=[.,!?;]|$)", " сек", text)
    text = re.sub(r"\b(тыс|млн|млрд|трлн)\.?\s*(?:руб(?!\w)|₽)", r"\1 рублей", text)
    text = re.sub(r"(?<!\d )\bг\.\s+(?=[А-ЯЁ])", "город ", text)
    # Genitive singular only. Leave plural «города́» and explicit accents alone.
    text = re.sub(r"\b(населени[еяюи]|жители|жителей|центр|центре|мэр|площадь|история|карта)(\s+)города\b(?!\u0301)",
                  r"\1\2го́рода", text, flags=re.I)
    text = ACCENT.sub(accent, TOKEN.sub(replace, text))
    # A combining accent can produce extra syllables with the cloned voice.
    return re.sub(r"([аоуыэяюиеёАУОЫЭЯЮИЕЁ])\u0301", lambda hit: hit[1].upper(), text)
