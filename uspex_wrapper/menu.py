"""Интерактивное текстовое меню.

Это то, что запускается при двойном клике по ``start.bat`` (или при вызове
``uspex-wrap`` без подкоманды). Пользователю не нужно помнить команды — он просто
выбирает пункт цифрой.
"""

from __future__ import annotations

import os

from . import config, explain, perf, report, runner, utils, vesta
from .input_file import parse_file, write_file
from .results import load_results
from .wizard import run_wizard


ASCII_ART = r"""
     \        /\      _|    _|     _|_|_|   _|_|_|     _|_|_|_|   _|      _|
      )      ( ')     _|    _|   _|         _|    _|   _|           _|  _|
     (  /    )        _|    _|     _|_|     _|_|_|     _|_|_|         _|
      \(__) |         _|    _|         _|   _|         _|           _|  _|
                        _|_|     _|_|_|     _|         _|_|_|_|   _|      _|
"""

ABOUT = """USPEX (Universal Structure Predictor: Evolutionary Xtallography) — программа
для предсказания того, как атомы располагаются в кристалле. Вы задаёте только
химический состав (какие элементы и сколько атомов), а USPEX сам находит наиболее
устойчивое расположение атомов — то, которое встречается в природе.

Как это работает (эволюционный алгоритм):
  1. Генерируется первое поколение случайных структур.
  2. Каждая структура «релаксируется» — атомы сдвигаются в положение минимальной
     энергии (внешним кодом вроде VASP/GULP либо встроенным ML-потенциалом MatterSim).
  3. Самые устойчивые (с наименьшей энергией) структуры отбираются и «скрещиваются»
     и мутируют, порождая следующее поколение — как в природном отборе.
  4. Шаги 2–3 повторяются, пока лучшая структура не перестанет улучшаться.
Итог — набор самых стабильных структур; лучшую можно открыть 3D-моделью в VESTA."""

WARNING = """ВНИМАНИЕ: USPEX работает НЕ мгновенно.
  • Первый старт может ДОЛГО ГРУЖАТЬСЯ (загрузка моделей MatterSim/библиотек) —
    это нормально, дождитесь.
  • Сам расчёт (пункт 4) может идти от минут до многих часов/дней — зависит от
    числа атомов, размера популяции и выбранного кода релаксации.
  • Пункт 3 меню подскажет, как ускорить конкретный расчёт."""

MENU = """
  1) Объяснить существующий INPUT.txt (что означает каждый параметр)
  2) Создать новый INPUT.txt (пошаговый мастер)
  3) Советы: как ускорить расчёт
  4) ЗАПУСТИТЬ USPEX и посмотреть результаты
  5) Открыть готовые результаты + 3D-модель в VESTA
  6) Настроить пути к USPEX и VESTA
  0) Выход
"""


def _ask_path(text: str, default: str) -> str:
    p = utils.prompt(text, default).strip().strip('"')
    return os.path.abspath(os.path.expanduser(p)) if p else ""


def _do_explain() -> None:
    path = _ask_path("Путь к INPUT.txt", os.path.join(os.getcwd(), "INPUT.txt"))
    if not os.path.isfile(path):
        print(utils.error(f"Файл не найден: {path}"))
        return
    print(explain.explain_file(path))
    print(perf.format_tips(perf.analyze(parse_file(path))))


def _do_new() -> None:
    data = run_wizard()
    out = _ask_path("Куда сохранить INPUT.txt", os.path.join(os.getcwd(), "INPUT.txt"))
    if not out:
        out = os.path.join(os.getcwd(), "INPUT.txt")
    if os.path.isfile(out) and not utils.confirm(
            f"Файл {out} существует. Перезаписать?", default=False):
        print("Отменено.")
        return
    write_file(data, out)
    print(utils.ok(f"Сохранено: {out}"))


def _do_perf() -> None:
    path = _ask_path("Путь к INPUT.txt", os.path.join(os.getcwd(), "INPUT.txt"))
    if not os.path.isfile(path):
        print(utils.error(f"Файл не найден: {path}"))
        return
    print(perf.format_tips(perf.analyze(parse_file(path))))


def _do_run() -> None:
    workdir = _ask_path("Рабочая папка с INPUT.txt", os.getcwd())
    if not os.path.isdir(workdir):
        print(utils.error(f"Папка не найдена: {workdir}"))
        return
    runner.run(workdir=workdir, assume_yes=False, open_vesta=True)


def _do_results() -> None:
    d = _ask_path("Папка результатов (напр. ...\\results1)", os.getcwd())
    if not os.path.isdir(d):
        print(utils.error(f"Папка не найдена: {d}"))
        return
    summary = load_results(d)
    print(report.format_summary(summary))
    if summary.best_poscar_path and utils.confirm(
            "\nОткрыть лучшую структуру в VESTA?", default=True):
        vesta.open_in_vesta(summary.best_poscar_path)


def _do_config() -> None:
    print(utils.header("Текущая конфигурация"))
    print(f"  USPEX: {config.find_uspex() or utils.color('не найден', 'yellow')}")
    print(f"  VESTA: {config.find_vesta() or utils.color('не найдена', 'yellow')}")
    cfg = config.load_config()
    changed = False
    ex = utils.prompt("Путь к uspex.exe (Enter — пропустить)", "").strip().strip('"')
    if ex:
        cfg["uspex_exec"] = ex
        changed = True
    ve = utils.prompt("Путь к VESTA.exe (Enter — пропустить)", "").strip().strip('"')
    if ve:
        cfg["vesta_path"] = ve
        changed = True
    if changed:
        config.save_config(cfg)
        print(utils.ok(f"Сохранено в {config.CONFIG_PATH}"))


ACTIONS = {
    "1": _do_explain,
    "2": _do_new,
    "3": _do_perf,
    "4": _do_run,
    "5": _do_results,
    "6": _do_config,
}


def _startup_path_check() -> None:
    """В самом начале требуем указать путь к USPEX на этом ПК, если он не задан."""
    print(utils.header("Шаг 1. Путь к программе USPEX на вашем ПК"))
    found = config.find_uspex()
    if found:
        print("  " + utils.ok(f"USPEX найден: {found}"))
        return
    print("  " + utils.error("USPEX на этом компьютере не найден."))
    print(utils.wrap(
        "Чтобы запускать расчёты (пункт 4), нужно ОДИН РАЗ указать путь к "
        "исполняемому файлу USPEX (напр. C:\\USPEX\\uspex.exe). Это можно сделать "
        "сейчас или позже через пункт 6 меню.", indent="  "))
    ex = utils.prompt("  Путь к uspex.exe (Enter — указать позже)", "").strip().strip('"')
    if ex:
        cfg = config.load_config()
        cfg["uspex_exec"] = ex
        config.save_config(cfg)
        if config.find_uspex():
            print("  " + utils.ok("Путь сохранён."))
        else:
            print("  " + utils.warn("Файл по указанному пути не найден — проверьте позже (пункт 6)."))


def run_menu() -> int:
    print(utils.color(ASCII_ART, "cyan"))
    print(utils.header("USPEX"))
    print(utils.wrap(ABOUT, indent="  "))
    print()
    print(utils.warn("Долгая загрузка и долгий расчёт — это нормально:"))
    print(utils.wrap(WARNING, indent="  "))
    print()
    _startup_path_check()
    while True:
        print(utils.color(MENU, "cyan"))
        try:
            choice = input(utils.color("Ваш выбор: ", "green")).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if choice in ("0", "q", "exit", "выход"):
            print("До встречи!")
            return 0
        action = ACTIONS.get(choice)
        if not action:
            print(utils.warn("Нет такого пункта, введите цифру из меню."))
            continue
        try:
            action()
        except KeyboardInterrupt:
            print(utils.warn("\nДействие прервано."))
        except Exception as exc:  # noqa: BLE001 - в меню лучше не падать целиком
            print(utils.error(f"Ошибка: {exc}"))
        input(utils.color("\nНажмите Enter, чтобы вернуться в меню...", "dim"))
