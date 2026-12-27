"""Windows desktop backend. No shell, PATH lookup or dictated arguments."""

import asyncio
import ctypes as ct
import os
import subprocess
from ctypes import wintypes as wt
from pathlib import Path

from .desktop import Action, Request, Window


PROJECT = Path(__file__).resolve().parents[2]


def _bind(library, name, result, *args):
    function = getattr(library, name)
    function.restype = result
    function.argtypes = args
    return function


class WindowsDesktop:
    def __init__(self):
        if os.name != "nt":
            raise OSError("Windows desktop required")
        self.windows_dir = Path(os.environ["SystemRoot"])
        self.programs = Path(os.environ["ProgramFiles"])
        self.code_paths = (
            Path(os.environ["LOCALAPPDATA"]) / "Programs/Microsoft VS Code/Code.exe",
            self.programs / "Microsoft VS Code/Code.exe",
        )
        user = ct.WinDLL("user32", use_last_error=True)
        kernel = ct.WinDLL("kernel32", use_last_error=True)
        self.callback = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        self.enum = _bind(user, "EnumWindows", wt.BOOL, self.callback, wt.LPARAM)
        self.children = _bind(user, "EnumChildWindows", wt.BOOL, wt.HWND, self.callback, wt.LPARAM)
        self.pid = _bind(user, "GetWindowThreadProcessId", wt.DWORD, wt.HWND, ct.POINTER(wt.DWORD))
        self.exists = _bind(user, "IsWindow", wt.BOOL, wt.HWND)
        self.visible = _bind(user, "IsWindowVisible", wt.BOOL, wt.HWND)
        self.text = _bind(user, "GetWindowTextW", ct.c_int, wt.HWND, wt.LPWSTR, ct.c_int)
        self.class_name = _bind(user, "GetClassNameW", ct.c_int, wt.HWND, wt.LPWSTR, ct.c_int)
        self.show = _bind(user, "ShowWindowAsync", wt.BOOL, wt.HWND, ct.c_int)
        self.foreground = _bind(user, "SetForegroundWindow", wt.BOOL, wt.HWND)
        self.current = _bind(user, "GetForegroundWindow", wt.HWND)
        self.iconic = _bind(user, "IsIconic", wt.BOOL, wt.HWND)
        self.zoomed = _bind(user, "IsZoomed", wt.BOOL, wt.HWND)
        self.post = _bind(user, "PostMessageW", wt.BOOL, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
        self.open_process = _bind(kernel, "OpenProcess", wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
        self.image = _bind(kernel, "QueryFullProcessImageNameW", wt.BOOL, wt.HANDLE,
                           wt.DWORD, wt.LPWSTR, ct.POINTER(wt.DWORD))
        self.release = _bind(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)

    def _owner(self, hwnd):
        pid = wt.DWORD()
        self.pid(hwnd, ct.byref(pid))
        handle = self.open_process(0x1000, False, pid.value)  # QUERY_LIMITED_INFORMATION
        if handle:
            try:
                buf = ct.create_unicode_buffer(32768)
                length = wt.DWORD(len(buf))
                if self.image(handle, 0, buf, ct.byref(length)):
                    return pid.value, Path(buf.value)
            finally:
                self.release(handle)
        return pid.value, None

    def _matches(self, app, path):
        if path is None:
            return False
        if app == "vscode":
            return path in self.code_paths
        if app == "explorer":
            return path == self.windows_dir / "explorer.exe"
        if app == "notepad" and path in (self.windows_dir / "notepad.exe",
                                         self.windows_dir / "System32/notepad.exe"):
            return True
        root = self.programs / "WindowsApps"
        if not path.is_relative_to(root):
            return False
        package = path.relative_to(root).parts[0].lower()
        if app == "notepad":
            return package.startswith("microsoft.windowsnotepad_") and path.name.lower() == "notepad.exe"
        return (app == "calculator" and package.startswith("microsoft.windowscalculator_")
                and path.name.lower() in {"calculatorapp.exe", "calculator.exe"})

    def windows(self, app):
        found = []
        frames = []
        detached = []

        @self.callback
        def visit(hwnd, _):
            if not self.visible(hwnd):
                return True
            buf = ct.create_unicode_buffer(1024)
            self.class_name(hwnd, buf, len(buf))
            kind = buf.value
            if app == "explorer" and buf.value != "CabinetWClass":
                return True
            if buf.value in {"#32770", "tooltips_class32"}:
                return True
            pid, path = self._owner(hwnd)
            if app == "calculator" and path == self.windows_dir / "System32/ApplicationFrameHost.exe":
                # Packaged Calculator can be hosted by a shared frame process.
                @self.callback
                def child(child_hwnd, _):
                    nonlocal pid, path
                    owner, image = self._owner(child_hwnd)
                    if self._matches(app, image):
                        pid, path = owner, image
                        return False
                    return True

                self.children(hwnd, child, 0)
                if (kind == "ApplicationFrameWindow" and self.iconic(hwnd)
                        and not self._matches(app, path) and self.text(hwnd, buf, len(buf))):
                    frames.append((hwnd, buf.value))
            if self._matches(app, path) and self.text(hwnd, buf, len(buf)):
                item = Window(hwnd, pid, buf.value)
                if app == "calculator" and kind == "Windows.UI.Core.CoreWindow":
                    detached.append(item)
                else:
                    found.append(item)
            return True

        if not self.enum(visit, 0):
            raise OSError("Cannot enumerate desktop windows")
        # On minimize Windows detaches Calculator's content window from
        # ApplicationFrameHost. Only operate on a uniquely matching frame.
        for item in detached:
            handles = [h for h, title in frames if title == item.title]
            if len(handles) == 1 and not any(w.pid == item.pid for w in found):
                found.append(Window(handles[0], item.pid, item.title))
        return found

    def _launch(self, app, project):
        if app == "vscode":
            exe = next((p for p in self.code_paths if p.is_file()), None)
            if exe is None:
                raise FileNotFoundError("Code.exe")
        else:
            exe = self.windows_dir / {
                "notepad": "System32/notepad.exe", "calculator": "System32/calc.exe",
                "explorer": "explorer.exe",
            }[app]
        args = [str(exe)]
        if project:
            args.extend(["--new-window", str(PROJECT)])
        subprocess.Popen(args, shell=False, cwd=exe.parent)

    async def perform(self, request: Request, window: Window | None) -> bool:
        action, app = request.action, request.app
        project = action == Action.PROJECT
        if project or (action == Action.OPEN and window is None):
            before = {w.handle for w in self.windows(app)}
            self._launch(app, project)
            # A packaged app may replace its splash window during startup.
            previous = None
            stable = 0
            for _ in range(80):
                await asyncio.sleep(0.1)
                candidate = None
                for item in self.windows(app):
                    if project:
                        if PROJECT.name.casefold() not in item.title.casefold().split(" - "):
                            continue
                        if item.handle in before and item.handle != self.current():
                            continue
                    candidate = item
                    break
                stable = stable + 1 if candidate and candidate == previous else 0
                previous = candidate
                if stable >= 6:
                    return True
            return False

        if window is None or window not in self.windows(app):
            return False
        hwnd = window.handle
        if action in (Action.OPEN, Action.FOCUS):
            if self.iconic(hwnd):
                self.show(hwnd, 9)  # SW_RESTORE
            self.foreground(hwnd)
        elif action == Action.CLOSE:
            if not self.post(hwnd, 0x0010, 0, 0):  # WM_CLOSE, preserve save prompts
                return False
        else:
            if action == Action.RESTORE and self.iconic(hwnd):
                self.show(hwnd, 9)
                await asyncio.sleep(0.12)
            if window not in self.windows(app):
                return False
            self.show(hwnd, {Action.MINIMIZE: 6, Action.MAXIMIZE: 3, Action.RESTORE: 9}[action])
        for _ in range(30):
            await asyncio.sleep(0.08)
            present = any(w.handle == hwnd and w.pid == window.pid for w in self.windows(app))
            if action == Action.CLOSE:
                if not self.exists(hwnd):
                    return True
                continue
            if not present:
                # The frame and content briefly separate during state changes.
                if not self.exists(hwnd):
                    return False
                continue
            if action in (Action.OPEN, Action.FOCUS) and self.current() == hwnd and not self.iconic(hwnd):
                return True
            if action == Action.MINIMIZE and self.iconic(hwnd):
                return True
            if action == Action.MAXIMIZE and self.zoomed(hwnd):
                return True
            if action == Action.RESTORE and not self.iconic(hwnd) and not self.zoomed(hwnd):
                return True
        return False
