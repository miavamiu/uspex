"""Интерактивный мастер сборки INPUT.txt.

Мастер ведёт пользователя по параметрам, объясняя каждый простым языком,
подставляя разумные значения по умолчанию и проверяя ввод. На выходе — готовый
INPUT.txt, значения которого пользователь полностью понимает, потому что видел
объяснение к каждому.
"""

from __future__ import annotations

from typing import List, Optional

from . import parameters, utils
from .input_file import UspexInput
from .parameters import Param, decode_calculation_type


def _ask_param(p: Param, suggested: Optional[str] = None) -> str:
    """Спросить значение одного параметра с объяснением и валидацией."""
    print()
    print(utils.subheader(f"{p.key} — {p.title}"))
    print(utils.wrap(p.summary, indent="  "))
    if p.details:
        print(utils.wrap(p.details, indent="  "))
    if p.choices:
        print(utils.color("  Варианты:", "dim"))
        for val, desc in p.choices.items():
            print(f"    {utils.color(val, 'bold')} — {desc}")
    if p.speed_note:
        print(utils.wrap("⏱ " + p.speed_note, indent="  "))

    default = suggested if suggested is not None else p.default
    while True:
        answer = utils.prompt(f"  Значение {p.key}", default)
        answer = answer.strip()
        if not answer and not p.required:
            return ""
        if not answer and p.required:
            print(utils.error("это обязательный параметр"))
            continue
        if p.validator:
            err = p.validator(answer)
            if err:
                print(utils.error(err))
                continue
        # Показать трактовку выбранного значения.
        if p.key == "calculationType":
            print(utils.wrap("→ " + decode_calculation_type(answer), indent="  "))
        else:
            desc = p.describe_value(answer)
            if desc:
                print(utils.wrap("→ " + desc, indent="  "))
        return answer


def _ask_scalar(data: UspexInput, key: str, suggested: Optional[str] = None) -> None:
    p = parameters.get(key)
    if not p:
        return
    val = _ask_param(p, suggested)
    if val:
        data.set_scalar(key, val)


def run_wizard() -> UspexInput:
    """Пройти мастер и вернуть заполненный :class:`UspexInput`."""
    data = UspexInput()
    print(utils.header("Мастер создания USPEX INPUT.txt"))
    print(utils.wrap(
        "Отвечайте на вопросы. У каждого параметра есть значение по умолчанию "
        "(в квадратных скобках) — нажмите Enter, чтобы принять его.", indent="",
    ))

    # 1. Тип расчёта и система.
    print(utils.header("1. Тип расчёта и система"))
    _ask_scalar(data, "calculationMethod")
    _ask_scalar(data, "calculationType")
    _ask_scalar(data, "optType")

    atoms = utils.prompt(
        "  Химические элементы через пробел (atomType), напр. 'Mg Al O'", None)
    while not atoms.strip():
        print(utils.error("нужно указать хотя бы один элемент"))
        atoms = utils.prompt("  Элементы (atomType)", None)
    data.set_block("atomType", [atoms.strip()])

    varcomp = (data.get("calculationType") or "300").strip().endswith("1")
    if varcomp:
        print(utils.wrap(
            "Переменный состав: numSpecies задаёт строительные блоки (по строке на блок). "
            "Например для Mo-B: '1 0' и '0 1'.", indent="  "))
        rows: List[str] = []
        n_atomtypes = len(atoms.split())
        print("  Вводите строки numSpecies (пустая строка — закончить):")
        while True:
            row = utils.prompt("    строка numSpecies", "")
            if not row.strip():
                break
            rows.append(row.strip())
        if not rows:
            rows = [" ".join(["1"] * n_atomtypes)]
        data.set_block("numSpecies", rows)
    else:
        ns = utils.prompt(
            "  Число атомов каждого типа в ячейке (numSpecies), напр. '8' или '8 4'",
            " ".join(["4"] * len(atoms.split())))
        data.set_block("numSpecies", [ns.strip()])

    # 2. Популяция.
    print(utils.header("2. Популяция и длительность"))
    _ask_scalar(data, "populationSize")
    _ask_scalar(data, "initialPopSize",
                suggested=data.get("populationSize"))
    _ask_scalar(data, "numGenerations")
    _ask_scalar(data, "stopCrit")
    _ask_scalar(data, "bestFrac")

    if varcomp:
        print(utils.header("3. Диапазон числа атомов (varcomp)"))
        _ask_scalar(data, "firstGeneMax")
        _ask_scalar(data, "minAt")
        _ask_scalar(data, "maxAt")

    # 4. Вариационные операторы.
    print(utils.header("4. Вариационные операторы"))
    if utils.confirm("Использовать типовой набор долей операторов?", default=True):
        if varcomp:
            preset = {"fracGene": "0.40", "fracRand": "0.10", "fracPyxtal": "0.10",
                      "fracAtomsMut": "0.20", "fracTransMut": "0.20"}
        else:
            preset = {"fracGene": "0.50", "fracRand": "0.20", "fracAtomsMut": "0.30"}
        for k, v in preset.items():
            data.set_scalar(k, v)
        print(utils.ok("Заданы доли: " + ", ".join(f"{k}={v}" for k, v in preset.items())))
    else:
        for k in ["fracGene", "fracRand", "fracPyxtal", "fracTopRand",
                  "fracAtomsMut", "fracTransMut", "fracLatMut", "fracPerm"]:
            _ask_scalar(data, k)

    # 5. ab initio.
    print(utils.header("5. Расчёт энергии (релаксация)"))
    print(utils.wrap(
        "Проще всего начать с MatterSim — встроенного ML-потенциала (код 0): не "
        "нужны ни VASP, ни лицензии, и это быстро.", indent="  "))
    p_abi = parameters.get("abinitioCode")
    abi = _ask_param(p_abi, suggested="0 0 0")
    data.set_block("abinitioCode", [abi])
    codes = abi.split()
    if any(c != "0" for c in codes):
        cmd = utils.prompt(
            "  Команда запуска внешнего кода (commandExecutable), напр. 'gulp < input > output'",
            "")
        if cmd.strip():
            data.set_block("commandExecutable", [cmd.strip()])

    _ask_scalar(data, "numParallelCalcs")
    _ask_scalar(data, "coresPerJob")
    _ask_scalar(data, "whichCluster")
    _ask_scalar(data, "ExternalPressure")
    _ask_scalar(data, "sleepSeconds")

    return data
