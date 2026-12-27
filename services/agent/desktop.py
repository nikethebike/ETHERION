"""Typed actions shared by local clients. One DesktopSession per conversation."""

import asyncio
import json
import time
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Protocol
from uuid import uuid4


class Action(StrEnum):
    OPEN = "open"
    PROJECT = "project"
    FOCUS = "focus"
    MINIMIZE = "minimize"
    MAXIMIZE = "maximize"
    RESTORE = "restore"
    CLOSE = "close"
    LIST = "list"


@dataclass(frozen=True)
class Application:
    name: str
    aliases: tuple[str, ...]


APPS = {
    "notepad": Application("Блокнот", ("блокнот", "блокнота", "notepad")),
    "calculator": Application("Калькулятор", ("калькулятор", "калькулятора", "calculator")),
    "explorer": Application("Проводник", ("проводник", "проводника", "explorer")),
    "vscode": Application("Visual Studio Code", (
        "visual studio code", "vs code", "vscode", "ви эс код", "вс код",
        "визуал студио код", "вижуал студио код", "визуал студия код",
    )),
}


@dataclass(frozen=True)
class Window:
    handle: int
    pid: int
    title: str


@dataclass(frozen=True)
class Request:
    action: Action
    app: str = ""


@dataclass(frozen=True)
class Result:
    status: str
    message: str


class Desktop(Protocol):
    def windows(self, app: str) -> list[Window]: ...
    async def perform(self, request: Request, window: Window | None) -> bool: ...


@dataclass(frozen=True)
class Pending:
    key: str
    request: Request
    window: Window
    deadline: float


def record(journal: Path, key: str, action: str, status: str, app: str | None = None) -> None:
    journal.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "id": key, "action": action, "app": app, "status": status,
    }
    with journal.open("a", encoding="utf-8") as file:
        file.write(json.dumps(event) + "\n")


class DesktopSession:
    """Only registered applications and structured operations reach Windows."""

    def __init__(self, desktop: Desktop, allowed: set[str], journal: Path, clock=time.monotonic):
        self.desktop = desktop
        self.allowed = frozenset(allowed).intersection(APPS)
        self.journal = journal
        self.clock = clock
        self.pending: Pending | None = None

    def _record(self, key: str, request: Request, status: str) -> None:
        record(self.journal, key, request.action.value, status,
               request.app if request.app in APPS else None)

    def cancel(self) -> None:
        previous, self.pending = self.pending, None
        if previous:
            with suppress(OSError):
                self._record(previous.key, previous.request, "cancelled")

    async def execute(self, request: Request | None = None, *, confirm: bool = False) -> Result:
        if not confirm:
            self.cancel()
        pending, self.pending = self.pending, None
        if confirm:
            if pending is None:
                return Result("missing", "Нет ожидающего подтверждения, сэр.")
            request = pending.request
        if request is None:
            return Result("cancelled", "Отменено, сэр.")
        key = pending.key if pending else uuid4().hex
        try:
            self._record(key, request, "confirm" if confirm else "requested")
        except OSError:
            return Result("blocked", "Журнал недоступен. Команда не выполнена.")
        try:
            result = await self._run(key, request, pending)
        except asyncio.CancelledError:
            self.cancel()
            with suppress(OSError):
                self._record(key, request, "verification_interrupted")
            raise
        except OSError:
            result = Result("error", "Не удалось выполнить команду. Проверьте установку приложения и доступ.")
        try:
            self._record(key, request, result.status)
        except OSError:
            self.cancel()
            return Result("audit_error", "Результат не записан в журнал. Проверьте состояние окна.")
        return result

    async def _run(self, key: str, request: Request, confirmation: Pending | None) -> Result:
        action, app = request.action, request.app
        if action == Action.LIST:
            names = [APPS[a].name for a in APPS if a in self.allowed and self.desktop.windows(a)]
            return Result("verified", "Открыты " + ", ".join(names) + "." if names
                          else "Окон разрешённых приложений не найдено.")
        if app not in self.allowed or (action == Action.PROJECT and app != "vscode"):
            return Result("denied", "Это приложение не разрешено, сэр.")
        if confirmation and self.clock() >= confirmation.deadline:
            return Result("expired", "Время подтверждения истекло. Повторите команду.")
        windows = self.desktop.windows(app)
        name = APPS[app].name
        if action != Action.PROJECT and len(windows) > 1:
            return Result("ambiguous", f"У приложения {name} несколько окон. Уточните выбор вручную.")
        window = windows[0] if windows else None
        if confirmation and window != confirmation.window:
            return Result("changed", "Окно изменилось. Закрытие отменено.")
        if not window and action not in (Action.OPEN, Action.PROJECT):
            return Result("missing", f"Окно приложения {name} не найдено.")
        if action == Action.CLOSE and not confirmation:
            self.pending = Pending(key, request, window, self.clock() + 45)
            return Result("pending", f"Закрыть {name}? Скажите «подтверждаю закрытие» или «отмена».")
        if not await self.desktop.perform(request, window):
            return Result("unverified", f"Не удалось подтвердить результат. Проверьте окно приложения {name}.")
        messages = {
            Action.OPEN: f"Открыл {name}, сэр.",
            Action.PROJECT: "Проект Эфирион открыт в редакторе, сэр.",
            Action.FOCUS: f"Переключился на {name}.",
            Action.MINIMIZE: f"Свернул {name}.",
            Action.MAXIMIZE: f"Развернул {name}.",
            Action.RESTORE: f"Восстановил окно приложения {name}.",
            Action.CLOSE: f"Окно приложения {name} закрыто.",
        }
        return Result("verified", messages[action])
