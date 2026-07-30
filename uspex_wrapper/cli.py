"""Командный интерфейс дружелюбной оболочки USPEX.

Подкоманды:

* ``explain``  — разобрать существующий INPUT.txt и объяснить каждый параметр.
* ``new``      — интерактивно собрать новый INPUT.txt (мастер).
* ``params``   — справочник параметров (список или подробно про один).
* ``perf``     — советы по ускорению для конкретного INPUT.txt.
* ``run``      — запустить USPEX, а затем показать результаты и открыть VESTA.
* ``results``  — разобрать готовую папку результатов.
* ``vesta``    — открыть структуру (POSCAR/CIF) в VESTA.
* ``config``   — задать пути к исполняемым файлам USPEX и VESTA.
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional

from . import __version__, config, explain, parameters, perf, report, runner, utils, vesta
from .input_file import parse_file, write_file
from .results import load_results
from .wizard import run_wizard


def _cmd_menu(args: argparse.Namespace) -> int:
    from .menu import run_menu
    return run_menu()


def _cmd_explain(args: argparse.Namespace) -> int:
    if not os.path.isfile(args.input):
        print(utils.error(f"Файл не найден: {args.input}"))
        return 2
    print(explain.explain_file(args.input))
    return 0


def _cmd_new(args: argparse.Namespace) -> int:
    data = run_wizard()
    out = args.output or "INPUT.txt"
    if os.path.isfile(out) and not args.force:
        if not utils.confirm(f"Файл {out} существует. Перезаписать?", default=False):
            print("Отменено.")
            return 1
    write_file(data, out)
    print(utils.ok(f"INPUT.txt сохранён: {os.path.abspath(out)}"))
    print()
    # Показать краткое объяснение и советы по скорости.
    print(explain.explain_input(data))
    print(perf.format_tips(perf.analyze(data)))
    return 0


def _cmd_params(args: argparse.Namespace) -> int:
    if args.name:
        p = parameters.get(args.name)
        if not p:
            print(utils.error(f"Неизвестный параметр: {args.name}"))
            return 2
        print(utils.header(f"{p.key} — {p.title}"))
        print(utils.wrap(p.summary, indent="  "))
        if p.details:
            print(utils.wrap(p.details, indent="  "))
        if p.default is not None:
            print(f"  По умолчанию: {p.default}")
        if p.choices:
            print("  Возможные значения:")
            for v, d in p.choices.items():
                print(f"    {v} — {d}")
        if p.speed_note:
            print(utils.wrap("⏱ скорость: " + p.speed_note, indent="  "))
        return 0
    # Список всех параметров по секциям.
    for section in parameters.SECTION_ORDER:
        ps = parameters.params_in_section(section)
        if not ps:
            continue
        print(utils.header(section))
        for p in ps:
            print(f"  {utils.subheader(p.key):<28} {p.summary}")
    print()
    print(utils.wrap("Подробнее об одном: uspex-wrap params <имя>", indent=""))
    return 0


def _cmd_perf(args: argparse.Namespace) -> int:
    if not os.path.isfile(args.input):
        print(utils.error(f"Файл не найден: {args.input}"))
        return 2
    data = parse_file(args.input)
    print(perf.format_tips(perf.analyze(data)))
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    return runner.run(
        workdir=args.dir,
        exec_cmd=args.exec,
        extra_args=args.uspex_args or None,
        assume_yes=args.yes,
        open_vesta=not args.no_vesta,
    )


def _cmd_results(args: argparse.Namespace) -> int:
    results_dir = args.dir
    if not os.path.isdir(results_dir):
        print(utils.error(f"Папка не найдена: {results_dir}"))
        return 2
    summary = load_results(results_dir)
    print(report.format_summary(summary, top=args.top))
    if args.vesta and summary.best_poscar_path:
        if utils.confirm("\nОткрыть лучшую структуру в VESTA?", default=True):
            vesta.open_in_vesta(summary.best_poscar_path, args.vesta_exec)
    return 0


def _cmd_vesta(args: argparse.Namespace) -> int:
    ok = vesta.open_in_vesta(args.structure, args.vesta_exec)
    return 0 if ok else 2


def _cmd_config(args: argparse.Namespace) -> int:
    cfg = config.load_config()
    changed = False
    if args.exec:
        cfg["uspex_exec"] = args.exec
        changed = True
    if args.vesta:
        cfg["vesta_path"] = args.vesta
        changed = True
    if changed:
        config.save_config(cfg)
        print(utils.ok(f"Конфигурация сохранена: {config.CONFIG_PATH}"))
    # Показать текущее состояние.
    print(utils.header("Текущая конфигурация"))
    print(f"  Файл: {config.CONFIG_PATH}")
    print(f"  USPEX: {config.find_uspex() or utils.color('не найден', 'yellow')}")
    print(f"  VESTA: {config.find_vesta() or utils.color('не найдена', 'yellow')}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="uspex-wrap",
        description="USPEX: понятные параметры, советы по скорости, анализ "
                    "результатов и просмотр в VESTA.",
    )
    parser.add_argument("--version", action="version",
                        version=f"uspex-wrap {__version__}")
    sub = parser.add_subparsers(dest="command", required=False)

    p_menu = sub.add_parser("menu", help="интерактивное меню (по умолчанию)")
    p_menu.set_defaults(func=_cmd_menu)

    p_explain = sub.add_parser("explain", help="объяснить существующий INPUT.txt")
    p_explain.add_argument("input", nargs="?", default="INPUT.txt",
                           help="путь к INPUT.txt (по умолчанию ./INPUT.txt)")
    p_explain.set_defaults(func=_cmd_explain)

    p_new = sub.add_parser("new", help="собрать новый INPUT.txt в мастере")
    p_new.add_argument("-o", "--output", default="INPUT.txt", help="куда сохранить")
    p_new.add_argument("-f", "--force", action="store_true", help="перезаписать без вопроса")
    p_new.set_defaults(func=_cmd_new)

    p_params = sub.add_parser("params", help="справочник параметров USPEX")
    p_params.add_argument("name", nargs="?", help="имя параметра для подробностей")
    p_params.set_defaults(func=_cmd_params)

    p_perf = sub.add_parser("perf", help="советы по ускорению для INPUT.txt")
    p_perf.add_argument("input", nargs="?", default="INPUT.txt")
    p_perf.set_defaults(func=_cmd_perf)

    p_run = sub.add_parser("run", help="запустить USPEX и показать результаты")
    p_run.add_argument("-d", "--dir", default=".", help="рабочая папка с INPUT.txt")
    p_run.add_argument("--exec", help="команда/путь запуска USPEX")
    p_run.add_argument("-y", "--yes", action="store_true", help="не спрашивать подтверждений")
    p_run.add_argument("--no-vesta", action="store_true", help="не предлагать VESTA")
    p_run.add_argument("uspex_args", nargs=argparse.REMAINDER,
                       help="аргументы, передаваемые самому USPEX (после --)")
    p_run.set_defaults(func=_cmd_run)

    p_results = sub.add_parser("results", help="разобрать папку результатов")
    p_results.add_argument("dir", help="папка результатов (напр. results1)")
    p_results.add_argument("--top", type=int, default=5, help="сколько лучших показать")
    p_results.add_argument("--vesta", action="store_true", help="предложить открыть VESTA")
    p_results.add_argument("--vesta-exec", help="путь к VESTA")
    p_results.set_defaults(func=_cmd_results)

    p_vesta = sub.add_parser("vesta", help="открыть структуру в VESTA")
    p_vesta.add_argument("structure", help="файл структуры (POSCAR/CIF/...)")
    p_vesta.add_argument("--vesta-exec", help="путь к VESTA")
    p_vesta.set_defaults(func=_cmd_vesta)

    p_config = sub.add_parser("config", help="задать пути к USPEX и VESTA")
    p_config.add_argument("--exec", help="путь/команда USPEX")
    p_config.add_argument("--vesta", help="путь к VESTA")
    p_config.set_defaults(func=_cmd_config)

    return parser


def _force_utf8_output() -> None:
    """Перевести stdout/stderr в UTF-8, чтобы юникод-символы не падали на Windows."""
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if reconf is not None:
            try:
                reconf(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def main(argv: Optional[List[str]] = None) -> int:
    _force_utf8_output()
    parser = build_parser()
    args = parser.parse_args(argv)
    # Без подкоманды — запускаем интерактивное меню (двойной клик по start.bat).
    if getattr(args, "command", None) is None:
        from .menu import run_menu
        return run_menu()
    # argparse.REMAINDER оставляет ведущий '--'; уберём его.
    if getattr(args, "uspex_args", None) and args.uspex_args and args.uspex_args[0] == "--":
        args.uspex_args = args.uspex_args[1:]
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print(utils.warn("\nПрервано."))
        return 130


if __name__ == "__main__":
    sys.exit(main())
