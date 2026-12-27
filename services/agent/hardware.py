"""Read local metrics on demand. No hardware names or sensor indexes are persisted."""

import csv
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GPU:
    name: str
    temperature: int | None
    load: int | None
    used: int | None
    total: int | None


def number(value):
    try:
        return round(float(value))
    except (ValueError, TypeError, OverflowError):
        return None


def nvidia():
    exe = Path(os.environ["SystemRoot"]) / "System32" / "nvidia-smi.exe"
    if not exe.is_file():
        return []
    try:
        data = subprocess.run(
            [str(exe), "--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            check=True, capture_output=True, timeout=4, creationflags=subprocess.CREATE_NO_WINDOW,
        ).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return []
    return [GPU(row[0], *map(number, row[1:])) for row in csv.reader(data.splitlines(), skipinitialspace=True)
            if len(row) == 5]


def query(namespace, table, columns):
    import pythoncom
    import pywintypes
    from win32com.client import Dispatch

    pythoncom.CoInitialize()
    try:
        server = Dispatch("WbemScripting.SWbemLocator").ConnectServer(".", namespace)
        rows = server.ExecQuery(f"SELECT {','.join(columns)} FROM {table}")
        return [tuple(getattr(row, column) for column in columns) for row in rows]
    except (pywintypes.com_error, AttributeError):
        return []
    finally:
        pythoncom.CoUninitialize()


def sensors():
    for provider in ("LibreHardwareMonitor", "OpenHardwareMonitor"):
        rows = query("root\\" + provider, "Sensor", ("Identifier", "SensorType", "Name", "Value"))
        if rows:
            return rows
    return []


def temperatures(rows, device):
    values = []
    for identifier, kind, _, raw in rows:
        value = number(raw)
        if (device in identifier.lower().strip("/").split("/")[0] and kind == "Temperature"
                and value is not None and 0 < value < 150):
            values.append(value)
    return max(values, default=None)


def cards(rows):
    devices = nvidia()
    groups = {}
    for identifier, kind, name, raw in rows:
        parts = identifier.strip("/").split("/")
        if len(parts) < 2 or "gpu" not in parts[0] or ("nvidia" in parts[0] and devices):
            continue
        group = groups.setdefault(tuple(parts[:2]), {})
        if kind == "Temperature" and name == "GPU Core":
            group["temp"] = number(raw)
        if kind == "Load" and name == "GPU Core":
            group["load"] = number(raw)
        if name in ("GPU Memory Used", "GPU Memory Total"):
            group[name] = number(raw)
    for (model, index), group in groups.items():
        devices.append(GPU(f"{model} {index}", group.get("temp"), group.get("load"),
                           group.get("GPU Memory Used"), group.get("GPU Memory Total")))
    return devices


def temperature_snapshot():
    rows = sensors()
    values = {"процессор": temperatures(rows, "cpu")}
    for i, gpu in enumerate(cards(rows), 1):
        values[f"видеокарта {i}"] = gpu.temperature
    return values


def disk_health():
    rows = query(r"root\Microsoft\Windows\Storage", "MSFT_PhysicalDisk", ("FriendlyName", "HealthStatus"))
    labels = {0: "исправен", 1: "предупреждение", 2: "неисправен"}
    return ". ".join(f"{name} — {labels.get(status, 'состояние неизвестно')}" for name, status in rows) or (
        "Windows не предоставила сведения о состоянии физических дисков.")


def disk_space(letter):
    import psutil

    reports = []
    for part in psutil.disk_partitions():
        if "fixed" not in part.opts or (letter and not part.device.lower().startswith(letter + ":")):
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except OSError:
            continue
        reports.append(f"Диск {part.device[0]}. Свободно {usage.free / 2**30:.1f} из "
                       f"{usage.total / 2**30:.1f} гигабайт")
    return ". ".join(reports) or "Локальный диск недоступен."


def processes(by_cpu):
    import psutil
    import time

    active = []
    for p in psutil.process_iter():
        if not p.pid:
            continue
        try:
            if by_cpu:
                p.cpu_percent()
            active.append(p)
        except psutil.Error:
            continue
    if by_cpu:
        time.sleep(.5)
    results = []
    for p in active:
        try:
            value = p.cpu_percent() / (psutil.cpu_count() or 1) if by_cpu else p.memory_info().rss / 2**20
            if value > 0:
                results.append((value, p.name()))
        except psutil.Error:
            continue
    unit = "процентов" if by_cpu else "мегабайт"
    top = sorted(results, reverse=True)[:3]
    return ". ".join(f"{name} — {value:.1f} {unit}" for value, name in top) or "Нет доступных показаний процессов."


def report(action, letter=""):
    import psutil

    if action == "health":
        return disk_health()
    if action == "space":
        return disk_space(letter)
    if action in ("top_cpu", "top_ram"):
        return processes(action == "top_cpu")
    lines = []
    if action in ("summary", "cpu"):
        lines.append(f"Загрузка процессора {round(psutil.cpu_percent(interval=.3))}%")
    if action in ("summary", "ram"):
        ram = psutil.virtual_memory()
        lines.append(f"Оперативная память занята на {round(ram.percent)}%. "
                     f"Доступно {ram.available / 2**30:.1f} из {ram.total / 2**30:.1f} гигабайт")
    if action in ("summary", "cpu_temp", "gpu", "temps"):
        rows = sensors()
        if action != "gpu":
            cpu = temperatures(rows, "cpu")
            lines.append(f"Максимальная температура процессора {cpu} °C" if cpu is not None
                         else "Температура процессора недоступна")
        if action != "cpu_temp":
            devices = cards(rows)
            if not devices:
                lines.append("Показания видеокарты недоступны")
            for gpu in devices:
                lines.append(gpu.name)
                lines.append(f"Температура {gpu.temperature} °C" if gpu.temperature is not None
                             else "Температура видеокарты недоступна")
                if action != "temps":
                    lines.append(f"Загрузка {gpu.load}%" if gpu.load is not None else "Загрузка недоступна")
                    lines.append(f"Видеопамять — {gpu.used} из {gpu.total} мегабайт"
                                 if gpu.used is not None and gpu.total else "Видеопамять недоступна")
    return ". ".join(lines) + "."
