"""Resolve spoken names against the currently connected render endpoints."""

import re


_ALIASES = {
    "гарнитуру": ("гарнитур", "headset"),
    "гарнитура": ("гарнитур", "headset"),
    "наушники": ("наушник", "headphone", "headset", "гарнитур"),
    "монитор": ("монитор", "monitor"),
    "колонки": ("динамики", "speakers", "колонки"),
    "динамики": ("динамики", "speakers", "колонки"),
    "ред драгон": ("redragon", "red dragon"),
    "редрагон": ("redragon", "red dragon"),
    "ред драгон гарнитуру": ("redragon",),
    "файфайн": ("fifine",),
    "фифайн": ("fifine",),
    "ми монитор": ("mi monitor",),
    "цифровой выход": ("s/pdif", "digital audio", "цифровое аудио"),
}


def find_outputs(outputs, name, names):
    if not isinstance(name, str) or not name.strip():
        return []
    query = name.casefold().strip()
    if query in {"колонке", "колонку"}:  # Zipformer speech variants
        query = "колонки"
    canonical = {"гарнитуру": "наушники", "гарнитура": "наушники",
                 "high definition audio device": "колонки",
                 "динамики": "колонки", "динамик": "колонки"}.get(query, query)
    if canonical in {label.casefold() for label in names.values() if label}:
        return [o for o in outputs if (names.get(o.name) or "").casefold() == canonical]
    exact = [o for o in outputs if o.name.casefold() == query]
    if exact:
        return exact
    query = re.sub(r"^(гарнитуру|наушники|колонки|монитор) ", "", query)
    terms = _ALIASES.get(query, (query,))
    if len(query) < 3:
        return []
    return [o for o in outputs if any(part in o.name.casefold() for part in terms)]
