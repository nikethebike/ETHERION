"""Only direct, complete user commands may request a desktop operation."""

from services.agent.desktop import APPS, Action, DesktopSession, Request


UPDATE_REPORT = (
    "Сэр, теперь я могу проверить состояние компьютера. "
    "Я покажу загрузку процессора и видеокарты, расход памяти и свободное место на дисках. "
    "Если доступны датчики, я предупрежу о высокой температуре по заданному вами порогу. "
    "Я также умею работать с файлами и управлять звуком. "
    "Для выключения, перезагрузки и перехода в сон мне нужно отдельное разрешение и ваше подтверждение."
)
_VERBS = {
    "открой": Action.OPEN, "запусти": Action.OPEN, "открыть": Action.OPEN,
    "переключись на": Action.FOCUS, "покажи окно": Action.FOCUS,
    "сверни": Action.MINIMIZE, "разверни": Action.MAXIMIZE,
    "восстанови": Action.RESTORE, "закрой": Action.CLOSE,
}
_ALIASES = {alias: key for key, app in APPS.items() for alias in app.aliases}
_PROJECTS = {"проект " + name for name in ("эфирион", "эферион", "etherion")}
_PROJECTS.update({f"{alias} и проект {name}" for alias in APPS["vscode"].aliases
                  for name in ("эфирион", "эферион", "etherion")})
_DISABLED = "Управление приложениями выключено. Для включения запустите сеанс с параметром apps."


def parse(text: str) -> Request | None:
    if text in {"какие приложения открыты", "какие программы открыты", "покажи открытые приложения"}:
        return Request(Action.LIST)
    for verb, action in _VERBS.items():
        if text.startswith(verb + " "):
            target = text[len(verb) + 1:].removeprefix("окно ")
            if action == Action.OPEN and target in _PROJECTS:
                return Request(Action.PROJECT, "vscode")
            return Request(action, _ALIASES.get(target, ""))
    return None


async def handle_desktop(text: str, session: DesktopSession | None) -> str | None:
    phrase = " ".join(text.casefold().replace("ё", "е").split()).strip(" .!?…")
    if phrase == "подтверждаю закрытие":
        return (await session.execute(confirm=True)).message if session else _DISABLED
    if session and session.pending:
        session.cancel()
        if phrase in {"отмена", "отмени", "нет", "не закрывай"}:
            return "Закрытие отменено, сэр."
    if phrase in {"что нового в эфирионе", "что нового в эферионе", "что нового в эфиреоне"}:
        return UPDATE_REPORT
    if phrase in {"какие приложения разрешены", "какими приложениями ты управляешь"}:
        if not session:
            return _DISABLED
        return "Разрешены " + ", ".join(app.name for key, app in APPS.items()
                                         if key in session.allowed) + "."
    request = parse(phrase)
    if request is None:
        return None
    if not session:
        return _DISABLED
    return (await session.execute(request)).message
