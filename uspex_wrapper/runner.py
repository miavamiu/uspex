"""Запуск исполняемого файла USPEX и постобработка результатов.

Раннер:

1. Проверяет, что в рабочей папке есть INPUT.txt (иначе предлагает мастер).
2. Показывает предпусковую сводку параметров и советы по ускорению, просит
   подтверждение.
3. Запускает USPEX, транслируя его вывод в реальном времени.
4. После завершения разбирает результаты, печатает сводку и предлагает открыть
   лучшую структуру в VESTA.
"""

from __future__ import annotations

import os
import subprocess
from typing import List, Optional

from . import config, perf, report, utils, vesta
from .input_file import parse_file
from .results import load_results


def _find_results_dir(workdir: str) -> Optional[str]:
    """Найти самую свежую папку результатов (resultsN)."""
    candidates = []
    for name in os.listdir(workdir):
        full = os.path.join(workdir, name)
        if os.path.isdir(full) and name.lower().startswith("results"):
            candidates.append(full)
    if not candidates:
        return None
    return max(candidates, key=os.path.getmtime)


def pre_run_report(input_path: str) -> None:
    data = parse_file(input_path)
    print(perf.format_tips(perf.analyze(data)))


def run(workdir: str,
        exec_cmd: Optional[str] = None,
        extra_args: Optional[List[str]] = None,
        assume_yes: bool = False,
        open_vesta: bool = True) -> int:
    """Запустить USPEX в ``workdir``. Вернуть код возврата процесса."""
    workdir = os.path.abspath(workdir)
    input_path = os.path.join(workdir, "INPUT.txt")

    if not os.path.isfile(input_path):
        print(utils.error(f"В папке нет INPUT.txt: {workdir}"))
        print(utils.wrap("Создайте его: 'uspex-wrap new -o \"%s\"'" % input_path,
                         indent="  "))
        return 2

    uspex = config.find_uspex(exec_cmd)
    if not uspex:
        print(utils.error("Не найден исполняемый файл USPEX."))
        print(utils.wrap(
            "Укажите его: 'uspex-wrap config --exec <путь к uspex.exe>' или "
            "переменной окружения USPEX_EXEC, либо передайте --exec.", indent="  "))
        return 2

    # Предпусковая сводка.
    print(utils.header("Предпусковая проверка"))
    print(f"  Рабочая папка: {workdir}")
    print(f"  Команда USPEX: {uspex}")
    pre_run_report(input_path)

    if not assume_yes and not utils.confirm("\nЗапустить USPEX сейчас?", default=True):
        print("Отменено.")
        return 1

    # Сборка команды. Поддерживаем как строку с пробелами, так и один путь.
    cmd: List[str]
    has_sep = os.path.sep in uspex or (os.altsep and os.altsep in uspex)
    if os.path.isfile(uspex) or has_sep:
        cmd = [uspex]
    else:
        cmd = uspex.split()
    # На Linux/macOS .sh-скрипт запускаем через bash — не зависим от бита +x.
    if os.name != "nt" and len(cmd) == 1 and cmd[0].endswith(".sh"):
        cmd = ["bash"] + cmd
    if extra_args:
        cmd += extra_args

    print(utils.header("Запуск USPEX"))
    print("  " + utils.warn(
        "Первый старт может ДОЛГО ГРУЗИТЬСЯ (модели/библиотеки), а сам расчёт — "
        "идти часами. Не закрывайте окно и дождитесь завершения."))
    print(utils.color("  " + " ".join(cmd), "dim"))
    try:
        proc = subprocess.run(cmd, cwd=workdir)
        rc = proc.returncode
    except FileNotFoundError:
        print(utils.error(f"Не удалось запустить: {cmd[0]}"))
        return 2
    except KeyboardInterrupt:
        print(utils.warn("\nПрервано пользователем."))
        return 130

    if rc != 0:
        print(utils.warn(f"USPEX завершился с кодом {rc}."))
    else:
        print(utils.ok("USPEX завершился успешно."))

    # Постобработка результатов.
    post_run(workdir, open_vesta=open_vesta, assume_yes=assume_yes)
    return rc


def post_run(workdir: str,
             results_dir: Optional[str] = None,
             open_vesta: bool = True,
             assume_yes: bool = False) -> None:
    results_dir = results_dir or _find_results_dir(workdir)
    if not results_dir:
        print(utils.warn("Папка результатов не найдена."))
        return

    summary = load_results(results_dir)
    print(report.format_summary(summary))

    if open_vesta and summary.best_poscar_path:
        print()
        if assume_yes or utils.confirm(
                "Открыть лучшую структуру в VESTA (3D-модель)?", default=True):
            vesta.open_in_vesta(summary.best_poscar_path)
