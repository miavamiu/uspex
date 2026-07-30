"""Расшифровка существующего INPUT.txt в понятном для человека виде.

Команда ``explain`` берёт INPUT.txt (свой или из примеров с сайта) и печатает
для каждого параметра: что он значит, какое стоит значение и что это значение
означает на практике. Плюс предупреждения о подозрительных/несогласованных
настройках.
"""

from __future__ import annotations

from typing import List

from . import parameters, utils
from .input_file import UspexInput, parse_file
from .parameters import decode_calculation_type


def explain_input(data: UspexInput) -> str:
    lines: List[str] = []
    lines.append(utils.header("Разбор параметров USPEX INPUT.txt"))
    lines.append(utils.wrap(
        "Ниже — каждый заданный параметр, его смысл и трактовка текущего значения.",
        indent="",
    ))

    for section in parameters.SECTION_ORDER:
        section_params = [p for p in parameters.params_in_section(section)
                          if data.has(p.key)]
        if not section_params:
            continue
        lines.append(utils.header(section))
        for p in section_params:
            lines.extend(_explain_param(p.key, data))

    # Неизвестные ключи.
    known = set(parameters.PARAMS)
    unknown = [k for k in list(data.scalars) + list(data.blocks) if k not in known]
    if unknown:
        lines.append(utils.header("Прочие / нераспознанные параметры"))
        for k in unknown:
            val = data.get(k)
            lines.append(f"  {utils.subheader(k)} = {val}")
            lines.append(utils.wrap("Нет описания в базе — проверьте документацию USPEX.",
                                    indent="      "))

    # Итоговое резюме простыми словами.
    lines.append(utils.header("Резюме простыми словами"))
    lines.append(utils.wrap(_plain_summary(data), indent="  "))

    # Предупреждения о согласованности.
    warnings = check_consistency(data)
    if warnings:
        lines.append(utils.header("Предупреждения"))
        for w in warnings:
            lines.append("  " + utils.warn(w))

    return "\n".join(lines)


def _explain_param(key: str, data: UspexInput) -> List[str]:
    p = parameters.get(key)
    value = data.get(key)
    out: List[str] = []
    title = p.title if p else key
    out.append(f"\n  {utils.subheader(key)} — {title}")
    if p and p.summary:
        out.append(utils.wrap(p.summary, indent="      "))

    # Показать значение.
    if key in data.blocks:
        out.append("      " + utils.color("значение:", "dim"))
        for bl in data.blocks[key]:
            out.append("        " + bl)
    else:
        out.append("      " + utils.color("значение: ", "dim") + str(value))

    # Расшифровка значения.
    decoded = _decode_value(key, value or "", p)
    if decoded:
        out.append(utils.wrap("→ " + decoded, indent="      "))

    if p and p.speed_note:
        out.append(utils.wrap("⏱ скорость: " + p.speed_note, indent="      "))
    return out


def _decode_value(key: str, value: str, p) -> str:
    if key == "calculationType":
        return decode_calculation_type(value)
    if p is None:
        return ""
    desc = p.describe_value(value)
    if desc:
        return desc
    # Для блоков abinitioCode/optType попробуем расшифровать построчно.
    return ""


def _plain_summary(data: UspexInput) -> str:
    atoms = data.get("atomType") or "?"
    num = (data.get("numSpecies") or "?").replace("\n", " / ")
    ctype = data.get("calculationType") or ""
    pop = data.get("populationSize") or "?"
    gens = data.get("numGenerations") or "?"
    opt = data.get("optType") or "1"
    opt_desc = parameters.OPT_TYPES.get(opt.strip(), "заданное свойство")
    abi = (data.get("abinitioCode") or "").strip()
    abi_first = abi.split()[0] if abi.split() else ""
    abi_desc = parameters.ABINITIO_CODES.get(abi_first, "внешний код")
    n_stages = len(abi.split()) if abi else 0

    return (
        f"USPEX будет искать структуры из элементов [{atoms}] с числом атомов "
        f"[{num}]. Тип расчёта: {decode_calculation_type(ctype)}. "
        f"Оптимизируется: {opt_desc}. В каждом поколении рассматривается {pop} "
        f"структур, максимум {gens} поколений. Релаксация в {n_stages} этап(ов) "
        f"с помощью: {abi_desc}."
    )


def check_consistency(data: UspexInput) -> List[str]:
    """Простые проверки согласованности параметров."""
    warns: List[str] = []

    # Суммы долей операторов ≈ 1.
    frac_keys = [k for k in data.scalars if k.startswith("frac")]
    if frac_keys:
        total = 0.0
        ok = True
        for k in frac_keys:
            try:
                total += float(data.scalars[k])
            except ValueError:
                ok = False
        if ok and abs(total - 1.0) > 0.05:
            warns.append(
                f"Сумма долей операторов fracXXX = {total:.2f}, а ожидается ≈ 1.00. "
                "USPEX перенормирует их, но лучше задать явно."
            )

    # atomType vs numSpecies.
    atoms = (data.get("atomType") or "").split()
    ns = data.get("numSpecies") or ""
    if atoms and ns:
        first_row = ns.splitlines()[0].split() if ns.splitlines() else []
        if first_row and len(first_row) != len(atoms):
            warns.append(
                f"Число типов атомов ({len(atoms)}: {' '.join(atoms)}) не совпадает "
                f"с числом значений в строке numSpecies ({len(first_row)})."
            )

    # abinitioCode с внешним кодом, но без commandExecutable.
    abi = (data.get("abinitioCode") or "").split()
    needs_cmd = any(t not in ("0",) for t in abi)
    if needs_cmd and not data.has("commandExecutable"):
        warns.append(
            "abinitioCode использует внешний код (не MatterSim), но блок "
            "commandExecutable не задан — USPEX не будет знать, как его вызывать."
        )

    # numParallelCalcs * coresPerJob.
    try:
        npar = int(data.get("numParallelCalcs") or "1")
        cpj = int(data.get("coresPerJob") or "1")
        if npar * cpj > 256:
            warns.append(
                f"numParallelCalcs*coresPerJob = {npar*cpj} — очень много; "
                "убедитесь, что столько ядер реально доступно."
            )
    except ValueError:
        pass

    return warns


def explain_file(path: str) -> str:
    return explain_input(parse_file(path))
