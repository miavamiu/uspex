"""Мелкие утилиты вывода в терминал (цвета, заголовки, перенос текста)."""

from __future__ import annotations

import os
import sys
import textwrap
from typing import Optional


def _supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("USPEX_WRAP_NO_COLOR"):
        return False
    return sys.stdout.isatty()


_COLOR = _supports_color()

_CODES = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
}


def color(text: str, *styles: str) -> str:
    if not _COLOR or not styles:
        return text
    prefix = "".join(_CODES.get(s, "") for s in styles)
    return f"{prefix}{text}{_CODES['reset']}"


def header(text: str) -> str:
    bar = "=" * max(len(text), 4)
    return color(f"\n{text}\n{bar}", "bold", "cyan")


def subheader(text: str) -> str:
    return color(text, "bold")


def warn(text: str) -> str:
    return color("[!] " + text, "yellow")


def error(text: str) -> str:
    return color("[x] " + text, "red")


def ok(text: str) -> str:
    return color("[v] " + text, "green")


def wrap(text: str, indent: str = "    ", width: int = 88) -> str:
    lines = []
    for para in text.splitlines() or [text]:
        wrapped = textwrap.fill(
            para, width=width, initial_indent=indent, subsequent_indent=indent
        )
        lines.append(wrapped)
    return "\n".join(lines)


def prompt(text: str, default: Optional[str] = None) -> str:
    """Спросить пользователя, вернуть введённое (или default)."""
    suffix = f" [{default}]" if default is not None else ""
    try:
        answer = input(color(f"{text}{suffix}: ", "green")).strip()
    except EOFError:
        return default or ""
    return answer if answer else (default or "")


def confirm(text: str, default: bool = True) -> bool:
    d = "Y/n" if default else "y/N"
    try:
        answer = input(color(f"{text} [{d}]: ", "green")).strip().lower()
    except EOFError:
        return default
    if not answer:
        return default
    return answer in ("y", "yes", "д", "да")
