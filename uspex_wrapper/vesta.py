"""Открытие 3D-модели структуры в VESTA.

VESTA распознаёт формат по расширению файла, а выходные структуры USPEX часто
называются без расширения (``best_structure_POSCAR``). Поэтому перед открытием мы
копируем выбранную структуру во временный файл с расширением ``.vasp``, которое
VESTA уверенно распознаёт как формат VASP POSCAR.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from typing import Optional

from . import config, utils


def _prepare_vasp_copy(structure_path: str) -> str:
    """Скопировать структуру в *.vasp во временную папку и вернуть путь."""
    base = os.path.basename(structure_path)
    root, ext = os.path.splitext(base)
    if ext.lower() in (".vasp", ".cif", ".xyz", ".vesta"):
        return structure_path  # уже распознаваемое расширение
    tmp_dir = tempfile.mkdtemp(prefix="uspex_vesta_")
    dest = os.path.join(tmp_dir, (root or "structure") + ".vasp")
    shutil.copyfile(structure_path, dest)
    return dest


def open_in_vesta(structure_path: str,
                  vesta_exec: Optional[str] = None) -> bool:
    """Открыть структуру в VESTA. Возвращает True при успешном запуске."""
    if not os.path.isfile(structure_path):
        print(utils.error(f"Файл структуры не найден: {structure_path}"))
        return False

    vesta = config.find_vesta(vesta_exec)
    if not vesta:
        print(utils.warn(
            "VESTA не найдена. Укажите путь: 'uspex-wrap config --vesta <путь к VESTA.exe>' "
            "или задайте переменную окружения USPEX_VESTA."))
        print(utils.wrap(
            "Скачать VESTA бесплатно: https://jp-minerals.org/vesta/en/download.html",
            indent="  "))
        return False

    to_open = _prepare_vasp_copy(structure_path)
    try:
        subprocess.Popen([vesta, to_open])
        print(utils.ok(f"VESTA запущена: {os.path.basename(to_open)}"))
        return True
    except OSError as exc:
        print(utils.error(f"Не удалось запустить VESTA: {exc}"))
        return False
