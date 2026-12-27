"""Local folders granted explicitly for one voice session."""

import os
import stat
from pathlib import Path


class FileRefusal(Exception):
    pass


def key(name):
    return name.casefold().replace("ё", "е")


def check_name(name):
    if (not name or name.startswith(".") or name != name.strip(" .")
            or any(c in '<>:"/\\|?*' or ord(c) < 32 for c in name)
            or (os.name == "nt" and os.path.isreserved(name)) or key(name) in {"desktop.ini", "thumbs.db", "$recycle.bin"}):
        raise FileRefusal("Назовите обычное имя без пути и специальных символов.")


def inspect(path):
    info = path.lstat()
    blocked = stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_SYSTEM | stat.FILE_ATTRIBUTE_HIDDEN
    if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & blocked
            or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode))
            or (stat.S_ISREG(info.st_mode) and info.st_nlink != 1)):
        raise FileRefusal("Скрытые, системные файлы и ссылки недоступны.")
    return info


class FileScope:
    def __init__(self, folders):
        self.roots = {}
        self.identities = {}
        for folder in folders:
            root = Path(folder).absolute()
            if not root.name or ".." in root.parts or root.drive.startswith("\\"):
                raise ValueError("Выберите отдельную локальную папку.")
            if os.name == "nt":
                from ctypes import windll
                if windll.kernel32.GetDriveTypeW(root.anchor) != 3:
                    raise ValueError("Нужен локальный фиксированный диск.")
            for parent in (*root.parents, root):
                if parent.is_symlink() or parent.is_junction():
                    raise ValueError("Ссылки на папки недоступны.")
            check_name(root.name)
            protected = [Path(os.environ[k]) for k in ("SystemRoot", "ProgramFiles",
                         "ProgramFiles(x86)", "ProgramData", "APPDATA") if k in os.environ]
            if (not root.is_dir() or root.resolve() != root
                    or any(root.is_relative_to(p) or p.is_relative_to(root) for p in protected)
                    or any(root.is_relative_to(p) or p.is_relative_to(root) for p in self.roots)):
                raise ValueError("Выберите отдельную пользовательскую папку без пересечений.")
            alias = key(root.name)
            if alias in self.roots.values():
                raise ValueError("Нужны папки с различными именами.")
            self.roots[root] = alias
            self.identities[root] = self.identity(root)
        if not self.roots:
            raise ValueError("Нужна разрешённая папка.")

    @staticmethod
    def identity(path):
        info = inspect(path)
        return info.st_dev, info.st_ino

    def root_for(self, path):
        for root in self.roots:
            if path.is_relative_to(root):
                return root
        raise FileRefusal("Папка недоступна.")

    def stamp(self, path):
        root = self.root_for(path)
        if root.resolve(strict=True) != root or self.identity(root) != self.identities[root]:
            raise FileRefusal("Разрешённая папка изменилась.")
        current = root
        for part in path.relative_to(root).parts:
            check_name(part)
            current /= part
            inspect(current)
        if current.resolve(strict=True) != current:
            raise FileRefusal("Путь изменился.")
        info = inspect(current)
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns

    def label(self, path):
        return " / ".join(path.relative_to(self.root_for(path).parent).parts)

    def scan(self, drive=None):
        queue = [p for p in self.roots if not drive or p.drive.casefold() == drive]
        if not queue:
            raise FileRefusal("На этом диске нет разрешённых папок.")
        folders, files = [], []
        count = 0
        while queue:
            parent = queue.pop()
            self.stamp(parent)
            folders.append(parent)
            with os.scandir(parent) as entries:
                for entry in entries:
                    count += 1
                    if count > 10000:
                        raise FileRefusal("Слишком много объектов. Разрешите более узкую папку.")
                    try:
                        check_name(entry.name)
                        path = Path(entry.path)
                        info = inspect(path)
                    except (FileRefusal, OSError):
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        queue.append(path)
                    else:
                        files.append((path, info))
        return folders, files
