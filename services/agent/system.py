"""Independent, session-scoped permissions for monitoring and power operations."""

import asyncio
import ctypes
import os
import subprocess
import time
from contextlib import suppress
from pathlib import Path
from uuid import uuid4

from . import hardware
from .desktop import record


POWER = {"shutdown": "выключение", "restart": "перезагрузку", "sleep": "переход в сон"}


def _sleep():
    import win32api
    import win32security

    access = win32security.TOKEN_ADJUST_PRIVILEGES | win32security.TOKEN_QUERY
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), access)
    privilege = win32security.LookupPrivilegeValue(None, win32security.SE_SHUTDOWN_NAME)
    previous = win32security.AdjustTokenPrivileges(
        token, False, [(privilege, win32security.SE_PRIVILEGE_ENABLED)])
    try:
        suspend = ctypes.WinDLL("powrprof", use_last_error=True).SetSuspendState
        suspend.argtypes = [ctypes.c_ubyte] * 3
        suspend.restype = ctypes.c_ubyte
        if not suspend(False, False, False):
            raise OSError("Windows rejected suspend")
    finally:
        win32security.AdjustTokenPrivileges(token, False, previous)


def power_request(action):
    if action == "sleep":
        import pywintypes
        try:
            _sleep()
        except pywintypes.error as error:
            raise OSError("Sleep privilege unavailable") from error
        return
    flag = {"shutdown": "/s", "restart": "/r"}[action]
    exe = Path(os.environ["SystemRoot"]) / "System32" / "shutdown.exe"
    # No force flag. A nonzero Windows countdown would imply forced app closure.
    subprocess.run([str(exe), flag, "/t", "0"], check=True, timeout=5,
                   creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True)


class SystemSession:
    def __init__(self, journal, *, monitor=False, power=False, clock=time.monotonic,
                 send=power_request, read=hardware.report):
        self.journal = journal
        self.monitor = monitor
        self.power = power
        self.clock = clock
        self.send = send
        self.read = read
        self.pending = None

    def cancel(self):
        if self.pending:
            action, _, token = self.pending
            self.pending = None
            with suppress(OSError):
                record(self.journal, token, action, "cancelled")

    async def execute(self, action, value=""):
        if action != "confirm":
            self.cancel()
        if action not in POWER and action != "confirm":
            if not self.monitor:
                return "Мониторинг компьютера отключён."
            try:
                return await asyncio.wait_for(asyncio.to_thread(self.read, action, value), 8)
            except (TimeoutError, OSError, ImportError):
                return "Не удалось получить показания Windows."
        if not self.power:
            return "Управление питанием отключено."
        try:
            if action != "confirm":
                token = uuid4().hex
                record(self.journal, token, action, "pending")
                self.pending = action, self.clock() + 45, token
                return f"Сохраните работу. Скажите «подтверждаю {POWER[action]}» или «отмена»."
            if not self.pending or value != self.pending[0] or self.clock() >= self.pending[1]:
                self.cancel()
                return "Нет актуального запроса. Повторите команду."
            action, _, token = self.pending
            self.pending = None
            record(self.journal, token, action, "confirmed")
        except OSError:
            return "Журнал недоступен. Команда не выполнена."
        try:
            self.send(action)
        except (OSError, subprocess.SubprocessError, ImportError):
            with suppress(OSError):
                record(self.journal, token, action, "error")
            return "Не удалось подтвердить выполнение команды Windows."
        with suppress(OSError):
            record(self.journal, token, action, "submitted")
        return "Запрос передан Windows."


class TemperatureAlerts:
    def __init__(self, cpu, gpu):
        self.cpu = cpu
        self.gpu = gpu
        self.hot = set()

    def update(self, readings):
        warnings = []
        for name, value in readings.items():
            limit = self.cpu if name == "процессор" else self.gpu
            if value is None or limit is None:
                continue
            if value <= limit - 5:
                self.hot.discard(name)
            if value >= limit and name not in self.hot:
                warnings.append(f"{name} — {value} градусов")
                self.hot.add(name)
        return "Внимание, высокая температура. " + ". ".join(warnings) if warnings else None
