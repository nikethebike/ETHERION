"""Voice file operations. Only paths discovered under explicit roots are actionable."""

import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from .desktop import record
from .file_scope import FileRefusal, FileScope, check_name, key


@dataclass(frozen=True)
class Plan:
    action: str
    sources: tuple
    destination: Path | None
    stamps: tuple
    deadline: float


def recycle(path):
    # Require the modern Shell implementation. Never fall back to unlink.
    try:
        from send2trash.win.modern import send2trash
        import pywintypes
    except ImportError:
        raise FileRefusal("Компонент корзины не установлен.")
    try:
        send2trash(str(path))
    except pywintypes.com_error as error:
        raise OSError("Recycle Bin unavailable") from error


def move(source, target):
    if os.path.lexists(target) or source.drive != target.drive:
        raise FileRefusal("Перезапись и перенос между дисками запрещены.")
    # Windows rename also refuses to overwrite a concurrently created target.
    source.rename(target)


class FileSession:
    def __init__(self, folders, journal, *, clock=time.monotonic, trash=recycle, opener=None):
        self.scope = FileScope(folders)
        self.journal = journal
        self.clock = clock
        self.trash = trash
        self.opener = opener or (lambda path: os.startfile(path, "explore"))
        self.undo = None
        self.cancel()

    def cancel(self):
        self.pending = self.selected = self.folder = None
        self.results = []

    def execute(self, action, name="", dest=""):
        token = uuid.uuid4().hex
        pending, self.pending = self.pending, None
        try:
            record(self.journal, token, "files_" + action, "requested")
        except OSError:
            return "Журнал недоступен. Команда не выполнена."
        try:
            message = self._run(action, name, dest, pending)
            status = "pending" if self.pending else "completed"
        except FileRefusal as error:
            status, message = "blocked", str(error)
        except (OSError, UnicodeError):
            status, message = "error", "Проверьте доступ, содержимое и состояние файлов."
        try:
            record(self.journal, token, "files_" + action, status)
        except OSError:
            self.cancel()
            return "Проверьте результат операции. Журнал недоступен."
        return message

    def _folder(self, name, folders):
        if name == "эту папку" and self.folder in folders:
            return self.folder
        aliases = {"загрузок": "загрузки", "рабочем столе": "рабочий стол"}
        query = aliases.get(key(name), key(name))
        matches = [p for p in folders if key(p.name) == query]
        if not matches and query in ("загрузки", "рабочий стол"):
            alias = {"загрузки": "downloads", "рабочий стол": "desktop"}[query]
            matches = [p for p in self.scope.roots if key(p.name) == alias]
        if len(matches) != 1:
            raise FileRefusal("Не удалось однозначно выбрать разрешённую папку.")
        self.scope.stamp(matches[0])
        return matches[0]

    def _show(self, paths, sizes=None):
        self.selected = None
        self.results = [(p, self.scope.stamp(p)) for p in paths[:5]]
        if not paths:
            raise FileRefusal("Файлы не найдены.")
        if len(paths) == 1:
            self.selected = self.results[0]
        labels = [f"Номер {i}. {self.scope.label(p)}" for i, (p, _) in enumerate(self.results, 1)]
        if sizes:
            labels = [f"{label}, {sizes[path]} байт" for label, (path, _) in zip(labels, self.results)]
        return ". ".join(labels) + (". Скажите «выбери файл номер один» или другой номер." if len(paths) > 1 else ".")

    def _file(self, name, files):
        if not name or key(name) == "этот файл":
            if not self.selected:
                raise FileRefusal("Сначала выберите файл.")
            path, stamp = self.selected
            if self.scope.stamp(path) != stamp:
                raise FileRefusal("Файл изменился. Найдите его заново.")
            return path
        self.selected = None
        check_name(name)
        matches = [p for p, _ in files if key(name) in (key(p.name), key(p.stem))]
        if len(matches) != 1:
            raise FileRefusal(self._show(matches))
        self.selected = (matches[0], self.scope.stamp(matches[0]))
        return matches[0]

    def _plan(self, action, sources, destination=None):
        paths = tuple(sources) + ((destination,) if destination else ())
        stamps = tuple(self.scope.stamp(p) for p in paths)
        self.pending = Plan(action, tuple(sources), destination, stamps, self.clock() + 45)
        labels = ", ".join(self.scope.label(p) for p in sources)
        if destination:
            return f"Переместить {labels} в {self.scope.label(destination)}? Скажите «подтверждаю перенос»."
        return f"Отправить {labels} в корзину? Скажите «подтверждаю удаление»."

    def _confirm(self, plan, action):
        if not plan or plan.action != action or self.clock() >= plan.deadline:
            raise FileRefusal("Нет актуального запроса на подтверждение.")
        paths = plan.sources + ((plan.destination,) if plan.destination else ())
        if tuple(self.scope.stamp(p) for p in paths) != plan.stamps:
            raise FileRefusal("Файлы или папка изменились. Повторите команду.")
        if action == "trash":
            path, = plan.sources
            self.trash(path)
            if os.path.lexists(path):
                raise FileRefusal("Не удалось подтвердить отправку в корзину.")
            self.undo = None
            self.cancel()
            return "Файл отправлен в корзину. Восстановление доступно в Windows."
        pairs = [(p, plan.destination / p.name) for p in plan.sources]
        if len({target for _, target in pairs}) != len(pairs) or any(
                os.path.lexists(target) or source.drive != target.drive for source, target in pairs):
            raise FileRefusal("Перезапись и перенос между дисками запрещены.")
        self.undo = []
        self.cancel()
        for source, target in pairs:
            self.scope.stamp(target.parent)
            stamp = self.scope.stamp(source)
            if stamp != plan.stamps[len(self.undo)]:
                raise FileRefusal("Состояние файлов изменилось. Проверьте уже выполненные переносы.")
            try:
                move(source, target)
            except OSError:
                raise FileRefusal(f"Перенос прерван. Перемещено файлов — {len(self.undo)}.")
            self.undo.append((target, source, stamp))
        return f"Перемещено файлов — {len(pairs)}."

    def _undo(self):
        if not self.undo:
            raise FileRefusal("Нет операции для отмены. Удалённые файлы можно вернуть из корзины.")
        while self.undo:
            path, original, stamp = self.undo[-1]
            if self.scope.stamp(path) != stamp:
                raise FileRefusal("Объект изменился. Отмена остановлена.")
            if original:
                self.scope.stamp(original.parent)
                move(path, original)
            else:
                path.rmdir()
            self.undo.pop()
        self.cancel()
        return "Последняя операция отменена."

    def _run(self, action, name, dest, pending):
        if action == "confirm":
            return self._confirm(pending, name)
        if action == "undo":
            return self._undo()
        if action == "roots":
            return "Доступны папки " + ", ".join(p.name for p in self.scope.roots) + "."
        if action == "select":
            self.selected = None
            if not 1 <= name <= len(self.results):
                raise FileRefusal("Нет такого номера в последнем списке.")
            self.selected = self.results[name - 1]
            return "Выбран файл " + self.scope.label(self._file("", [])) + "."
        if action in ("find", "large"):
            self.selected = None
            self.results = []
        if action in ("open", "mkdir"):
            self.folder = None
        if (action == "mkdir" and not dest) or (
            action in ("read", "trash") and (not name or key(name) == "этот файл")
        ):
            folders, files = list(self.scope.roots), []
        else:
            folders, files = self.scope.scan(name if action == "large" else None)
        if action == "large":
            ranked = sorted(files, key=lambda x: -x[1].st_size)
            return self._show([p for p, _ in ranked], {p: info.st_size for p, info in ranked[:5]})
        if action == "find":
            check_name(name)
            return self._show([p for p, _ in files if key(name) in key(p.name)])
        if action == "open":
            folder = self._folder(name, folders)
            self.opener(folder)
            self.folder = folder
            return "Запрошено открытие папки " + folder.name + "."
        if action == "mkdir":
            check_name(name)
            if not dest and len(self.scope.roots) != 1:
                raise FileRefusal("Уточните, в какой папке создать каталог.")
            parent = self._folder(dest, folders) if dest else next(iter(self.scope.roots))
            path = parent / name
            self.scope.stamp(parent)
            path.mkdir()
            self.undo = [(path, None, self.scope.stamp(path))]
            self.folder = path
            return "Создана папка " + self.scope.label(path) + "."
        if action == "photos":
            photos = [p for p, _ in sorted(files, key=lambda x: -x[1].st_mtime_ns)
                      if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".heic", ".webp"}
                      and p.parent != self.folder]
            if not photos or self.folder not in folders:
                raise FileRefusal("Откройте или создайте папку и проверьте наличие фотографий.")
            return self._plan("move", photos[:3], self.folder)
        path = self._file(name, files)
        if action == "move":
            return self._plan("move", [path], self._folder(dest, folders))
        if action == "trash":
            return self._plan("trash", [path])
        if action == "read":
            if path.suffix.lower() not in {".txt", ".md"}:
                raise FileRefusal("Поддерживаются текстовые файлы и Markdown в UTF-8.")
            with path.open(encoding="utf-8-sig") as file:
                text = file.read(601)
            return "Содержимое файла. " + " ".join(text[:600].split()) + (
                " Дальше текст сокращён." if len(text) > 600 else "")
        raise FileRefusal("Команда не поддерживается.")
