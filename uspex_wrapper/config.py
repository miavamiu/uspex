"""Конфигурация оболочки: где лежат исполняемые файлы USPEX и VESTA.

Значения ищутся в таком порядке приоритета:

1. Явный аргумент командной строки (``--exec`` / ``--vesta``).
2. Переменные окружения (``USPEX_EXEC`` / ``USPEX_VESTA``).
3. Файл конфигурации ``~/.uspex_wrapper/config.json``.
4. Автопоиск в PATH и типичных местах установки.
"""

from __future__ import annotations

import json
import os
import shutil
from typing import Optional


CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".uspex_wrapper")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")


def load_config() -> dict:
    if os.path.isfile(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}
    return {}


def save_config(cfg: dict) -> None:
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# USPEX
# ---------------------------------------------------------------------------
def find_uspex(explicit: Optional[str] = None) -> Optional[str]:
    if explicit:
        return explicit
    env = os.environ.get("USPEX_EXEC") or os.environ.get("USPEX_EXE")
    if env:
        return env
    cfg = load_config()
    if cfg.get("uspex_exec"):
        return cfg["uspex_exec"]
    for name in ("uspex", "USPEX", "uspex.exe", "USPEX.exe", "uspex.sh"):
        found = shutil.which(name)
        if found:
            return found
    home = os.path.expanduser("~")
    # Типичные места установки (Windows + Linux/macOS).
    candidates = [
        # Windows
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "uspex_sfx"),
        r"C:\USPEX\uspex.exe",
        r"C:\Program Files\USPEX\uspex.exe",
        # Linux / macOS
        "/opt/uspex/uspex",
        "/usr/local/bin/uspex",
        os.path.join(home, ".local", "bin", "uspex"),
        os.path.join(home, "uspex", "uspex"),
        os.path.join(home, "USPEX", "uspex"),
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None


# ---------------------------------------------------------------------------
# VESTA
# ---------------------------------------------------------------------------
def find_vesta(explicit: Optional[str] = None) -> Optional[str]:
    if explicit:
        return explicit
    env = os.environ.get("USPEX_VESTA") or os.environ.get("VESTA_PATH")
    if env:
        return env
    cfg = load_config()
    if cfg.get("vesta_path"):
        return cfg["vesta_path"]
    found = shutil.which("VESTA") or shutil.which("vesta")
    if found:
        return found
    program_dirs = [
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        "C:\\",
        os.path.expanduser("~"),
        # Linux / macOS
        "/opt", "/usr/local", "/usr/local/bin", "/Applications",
    ]
    subpaths = [
        "VESTA-win64\\VESTA.exe",
        "VESTA-win32\\VESTA.exe",
        "VESTA\\VESTA.exe",
        "VESTA.exe",
        # macOS
        "VESTA.app/Contents/MacOS/VESTA",
        # Linux
        "VESTA/VESTA",
        "VESTA",
        "vesta",
    ]
    for base in program_dirs:
        if not base:
            continue
        for sub in subpaths:
            candidate = os.path.join(base, sub)
            if os.path.isfile(candidate):
                return candidate
    return None
