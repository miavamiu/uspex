"""Советник по ускорению прогонов USPEX.

Прогон USPEX может занимать часы и дни, при этом неочевидно, какие ручки крутить.
Модуль анализирует INPUT.txt и выдаёт конкретные, приоритизированные советы, а не
общие слова.
"""

from __future__ import annotations

import os
from typing import List

from . import utils
from .input_file import UspexInput


def _cpu_count() -> int:
    try:
        return os.cpu_count() or 1
    except NotImplementedError:
        return 1


def analyze(data: UspexInput) -> List[str]:
    """Вернуть список советов по ускорению (по убыванию важности)."""
    tips: List[str] = []
    cores = _cpu_count()

    def as_int(key: str, default: int) -> int:
        try:
            return int((data.get(key) or str(default)).split()[0])
        except (ValueError, IndexError):
            return default

    def as_float(key: str, default: float) -> float:
        try:
            return float((data.get(key) or str(default)).split()[0])
        except (ValueError, IndexError):
            return default

    abi = (data.get("abinitioCode") or "").split()
    npar = as_int("numParallelCalcs", 1)
    cpj = as_int("coresPerJob", 1)

    # 1. Параллелизм.
    ideal = max(1, cores // max(cpj, 1))
    if npar < ideal:
        tips.append(
            f"[параллелизм] numParallelCalcs={npar}, а на этой машине ~{cores} ядер "
            f"(coresPerJob={cpj}). Поднимите numParallelCalcs примерно до {ideal}, "
            "чтобы считать больше структур одновременно — это обычно даёт наибольший "
            "выигрыш."
        )
    if npar * cpj > cores:
        tips.append(
            f"[перегрузка] numParallelCalcs*coresPerJob = {npar*cpj} превышает число "
            f"ядер ({cores}). Из-за конкуренции за CPU расчёт может замедлиться — "
            "уменьшите одно из значений."
        )

    # 2. Выбор кода релаксации.
    uses_dft = any(c in ("1", "2", "5", "6", "7", "9") for c in abi)
    if uses_dft:
        tips.append(
            "[метод] Используется DFT-код (VASP/QE/...). Для разведки структур "
            "рассмотрите быстрый ML-потенциал MatterSim (abinitioCode 0) хотя бы на "
            "первых этапах: он в десятки-сотни раз быстрее DFT."
        )
        if abi and abi[0] in ("1", "2", "5", "6", "7", "9"):
            tips.append(
                "[метод] Сделайте первый этап дешёвым, а точный DFT — только на "
                "последнем, напр. abinitioCode '0 0 1': отсеивать плохие структуры "
                "дёшево, точно считать только выживших."
            )

    # 3. K-сетка для DFT.
    if uses_dft and not data.has("KresolStart"):
        tips.append(
            "[DFT] Не задан KresolStart. Для ранних этапов используйте более грубую "
            "k-сетку (большее значение Kresolution), это заметно ускоряет DFT без "
            "потери надёжности отбора."
        )

    # 4. Размер задачи.
    pop = as_int("populationSize", 20)
    if pop > 40:
        tips.append(
            f"[популяция] populationSize={pop} — крупная популяция. Для разведки можно "
            "начать с 20–30: каждое поколение будет считаться быстрее."
        )
    maxat = as_int("maxAt", 0)
    if maxat and maxat > 40:
        tips.append(
            f"[размер ячейки] maxAt={maxat}. Большие ячейки релаксируются намного "
            "дольше; если это допустимо химически, уменьшите верхнюю границу."
        )

    # 5. Ранняя остановка.
    gens = as_int("numGenerations", 20)
    stop = as_int("stopCrit", 0)
    if not data.has("stopCrit") or stop >= gens:
        tips.append(
            "[останов] Задайте разумный stopCrit (например, 8–10): расчёт остановится, "
            "как только лучшая структура перестанет меняться, не досчитывая лишние "
            "поколения."
        )

    # 6. Точность релаксации (fmax) — общий совет.
    tips.append(
        "[точность] Для ML/ASE-релаксации ослабление сходимости (больший fmax в "
        "Specific/input_ase_*.yaml, напр. 0.03 вместо 0.01) ускоряет каждую "
        "релаксацию; финальные структуры потом можно дожать точнее."
    )

    return tips


def format_tips(tips: List[str]) -> str:
    if not tips:
        return utils.ok("Явных узких мест не видно — параметры выглядят сбалансированно.")
    lines = [utils.header("Как ускорить этот расчёт")]
    for t in tips:
        lines.append(utils.wrap("• " + t, indent="  "))
    return "\n".join(lines)
