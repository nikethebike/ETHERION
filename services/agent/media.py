"""Audio control policy. No spoken text is passed to the OS or audit log."""

import asyncio
import json
import time
from contextlib import suppress
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from .desktop import Result, record
from .output_names import find_outputs


class MediaAction(StrEnum):
    LIST = "outputs"
    CURRENT = "current_output"
    SWITCH = "switch_output"
    BACK = "previous_output"
    LEVEL = "volume"
    SET = "set_volume"
    ADJUST = "adjust_volume"
    MUTE = "mute"
    UNMUTE = "unmute"
    PLAY = "play"
    PAUSE = "pause"
    NEXT = "next_track"
    PREVIOUS = "previous_track"
    CONFIRM = "confirm_audio"


@dataclass(frozen=True)
class Output:
    id: str
    name: str
    volume: int
    muted: bool


@dataclass(frozen=True)
class MediaRequest:
    action: MediaAction
    value: int | str | None = None


class MediaBackend(Protocol):
    def outputs(self) -> list[Output]: ...
    def current(self) -> Output: ...
    def change(self, device: Output, action: MediaAction, value: int) -> bool: ...
    async def transport(self, action: MediaAction) -> bool | None: ...


@dataclass(frozen=True)
class PendingAudio:
    device: Output
    source: Output
    action: MediaAction
    level: int
    deadline: float


def load_names(path: Path) -> dict[str, str | None]:
    if not path.exists():
        return {}
    names = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(names, dict) or any(
        v is not None and (not isinstance(v, str) or not v.strip()) for v in names.values()
    ):
        raise ValueError(f"Invalid audio device names in {path}")
    return names


class MediaSession:
    def __init__(self, backend: MediaBackend, journal: Path, clock=time.monotonic, *, names=None):
        self.names = names or {}
        self.backend = backend
        self.journal = journal
        self.clock = clock
        self.previous = None
        self.listed = ()
        self.pending = None

    def _outputs(self):
        return [o for o in self.backend.outputs() if self.names.get(o.name, o.name) is not None]

    def _label(self, device):
        name = self.names.get(device.name) or device.name
        return f"{name}, громкость {device.volume}%" + (", звук отключён" if device.muted else "")

    def cancel(self):
        self.pending = None

    async def execute(self, request: MediaRequest) -> Result:
        key = uuid4().hex
        name = "media." + request.action.value
        pending, self.pending = self.pending, None
        try:
            record(self.journal, key, name, "requested")
        except OSError:
            return Result("blocked", "Журнал недоступен. Команда не выполнена.")
        try:
            result = await self._run(request, pending)
        except asyncio.CancelledError:
            with suppress(OSError):
                record(self.journal, key, name, "interrupted")
            raise
        except OSError:
            result = Result("error", "Не удалось проверить результат. Проверьте настройки звука Windows.")
        try:
            record(self.journal, key, name, result.status)
        except OSError:
            self.cancel()
            return Result("audit_error", "Проверьте звук. Журнал недоступен.")
        return result

    async def _run(self, request, pending):
        action, value = request.action, request.value
        if action in (MediaAction.PLAY, MediaAction.PAUSE, MediaAction.NEXT, MediaAction.PREVIOUS):
            ok = await asyncio.wait_for(self.backend.transport(action), timeout=5)
            if ok is None:
                return Result("missing", "Нет активного медиаплеера, сэр.")
            if not ok:
                return Result("rejected", "Плеер не принял команду.")
            return Result("accepted", "Плеер принял команду, сэр.")

        if action == MediaAction.LIST:
            outputs = sorted(self._outputs(), key=lambda o: (o.name.casefold(), o.id))
            self.listed = tuple(o.id for o in outputs)
            if not outputs:
                return Result("missing", "Нет доступных выходов.")
            return Result("verified", " ".join(
                f"Номер {i}. {self._label(o)}." for i, o in enumerate(outputs, 1)
            ))

        current = self.backend.current()
        if action in (MediaAction.CURRENT, MediaAction.LEVEL):
            return Result("verified", f"Текущий выход — {self._label(current)}.")
        if action == MediaAction.CONFIRM:
            if not pending or self.clock() >= pending.deadline or current != pending.source:
                return Result("expired", "Нет действующего подтверждения. Повторите команду.")
            if pending.device not in self._outputs():
                return Result("changed", "Настройки устройства изменились. Повторите команду.")
            return self._apply(current, pending.device, pending.action, pending.level)

        target = current
        level = current.volume
        if action in (MediaAction.SWITCH, MediaAction.BACK):
            outputs = self._outputs()
            if action == MediaAction.BACK or isinstance(value, int):
                if action == MediaAction.BACK:
                    target_id = self.previous
                elif 1 <= value <= len(self.listed):
                    target_id = self.listed[value - 1]
                else:
                    return Result("missing", "Сначала запросите список выходов и выберите номер из него.")
                matches = [o for o in outputs if o.id == target_id]
            else:
                matches = find_outputs(outputs, value, self.names)
            if not matches:
                return Result("missing", "Выход не найден. Скажите «Какие есть аудиовыходы».")
            if len(matches) != 1:
                return Result("ambiguous", "Подходят несколько выходов. Запросите список и назовите номер.")
            target = matches[0]
            if target.id == current.id:
                return Result("unchanged", "Этот выход уже выбран.")
            action, level = MediaAction.SWITCH, target.volume
        elif action in (MediaAction.SET, MediaAction.ADJUST):
            if type(value) is not int or abs(value) > 100 or (action == MediaAction.SET and value < 0):
                return Result("invalid", "Назовите громкость от нуля до ста процентов.")
            level = value if action == MediaAction.SET else max(0, min(100, level + value))
            action = MediaAction.SET

        audible = not target.muted or action == MediaAction.UNMUTE
        old = 0 if current.muted else current.volume
        louder = level > old + 20 or (level >= 80 and level > old)
        if action != MediaAction.MUTE and audible and louder:
            self.pending = PendingAudio(target, current, action, level, self.clock() + 45)
            name = self.names.get(target.name) or target.name
            return Result("pending", f"Выход — {name}. Громкость будет {level}%. "
                          "Скажите «подтверждаю звук» или «отмена».")
        return self._apply(current, target, action, level)

    def _apply(self, source, target, action, level):
        if not self.backend.change(target, action, level):
            return Result("unverified", "Не удалось подтвердить изменение звука.")
        if action == MediaAction.SWITCH:
            self.previous = source.id
            return Result("verified", f"Выход переключён на {self._label(target)}.")
        if action == MediaAction.SET:
            return Result("verified", f"Громкость {level}%." + (" Звук отключён." if target.muted else ""))
        return Result("verified", "Звук отключён." if action == MediaAction.MUTE else "Звук включён.")
