"""Разбор выходных файлов USPEX и формирование понятной сводки.

Основные интересующие химика файлы в папке результатов (обычно ``results1``):

* ``OUTPUT.txt``            — главный человекочитаемый журнал прогона.
* ``Individuals``          — таблица всех структур со свойствами.
* ``best_structure_POSCAR`` — лучшая структура в формате VASP POSCAR.
* ``gatheredPOSCARS``       — все релаксированные структуры (много POSCAR подряд).
* ``extended_convex_hull``  — для переменного состава: структуры на выпуклой оболочке.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import List, Optional


# ---------------------------------------------------------------------------
# Структуры данных
# ---------------------------------------------------------------------------
@dataclass
class Structure:
    """Одна кристаллическая структура (из POSCAR)."""

    title: str
    scale: float
    lattice: List[List[float]]
    symbols: List[str]
    counts: List[int]
    coords: List[List[float]]
    coord_mode: str = "Direct"
    # Метаданные из заголовка (number=..., energy=..., ...).
    meta: dict = field(default_factory=dict)

    @property
    def formula(self) -> str:
        return " ".join(f"{s}{c}" for s, c in zip(self.symbols, self.counts))

    @property
    def natoms(self) -> int:
        return sum(self.counts)

    def volume(self) -> float:
        a, b, c = self.lattice
        # Смешанное произведение (V = a . (b x c)) с учётом масштаба.
        cross = [
            b[1] * c[2] - b[2] * c[1],
            b[2] * c[0] - b[0] * c[2],
            b[0] * c[1] - b[1] * c[0],
        ]
        v = abs(sum(a[i] * cross[i] for i in range(3)))
        return v * (self.scale ** 3)


@dataclass
class Individual:
    """Строка таблицы Individuals."""

    generation: int
    number: int
    energy: float
    volume: float
    space_group: str
    origin: str
    e_above_hull: Optional[float] = None


# ---------------------------------------------------------------------------
# POSCAR
# ---------------------------------------------------------------------------
def parse_poscar_block(lines: List[str]) -> Optional[Structure]:
    """Разобрать один POSCAR из списка строк."""
    if len(lines) < 7:
        return None
    title = lines[0].strip()
    try:
        scale = float(lines[1].split()[0])
    except (ValueError, IndexError):
        return None
    lattice = []
    for i in range(2, 5):
        parts = lines[i].split()
        if len(parts) < 3:
            return None
        lattice.append([float(parts[0]), float(parts[1]), float(parts[2])])
    symbols = lines[5].split()
    # Иногда 6-я строка — числа (нет строки символов). Тогда символов нет.
    if symbols and all(_is_number(s) for s in symbols):
        # Нет строки символов: элементы неизвестны.
        counts = [int(float(x)) for x in symbols]
        symbols = [f"El{i+1}" for i in range(len(counts))]
        idx = 6
    else:
        counts = [int(float(x)) for x in lines[6].split()]
        idx = 7
    coord_mode = "Direct"
    if idx < len(lines) and lines[idx].strip():
        first = lines[idx].strip().lower()
        if first[0] in ("d", "c", "k", "s"):
            coord_mode = lines[idx].strip()
            idx += 1
    natoms = sum(counts)
    coords = []
    for i in range(idx, min(idx + natoms, len(lines))):
        parts = lines[i].split()
        if len(parts) < 3:
            break
        coords.append([float(parts[0]), float(parts[1]), float(parts[2])])
    meta = _parse_meta(title)
    return Structure(title=title, scale=scale, lattice=lattice, symbols=symbols,
                     counts=counts, coords=coords, coord_mode=coord_mode, meta=meta)


def _is_number(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


def _parse_meta(title: str) -> dict:
    """Разобрать заголовок вида 'number=161, energy=-43.31, e_above_hull=0.0'."""
    meta = {}
    for m in re.finditer(r"(\w+)\s*=\s*(-?[\d.eE+]+)", title):
        key, val = m.group(1), m.group(2)
        try:
            meta[key] = float(val)
        except ValueError:
            meta[key] = val
    return meta


def parse_poscar_file(path: str) -> Optional[Structure]:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return parse_poscar_block(fh.read().splitlines())


def parse_multi_poscar(path: str) -> List[Structure]:
    """Разобрать файл с несколькими POSCAR подряд (gatheredPOSCARS и т.п.)."""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    structures: List[Structure] = []
    # Заголовок каждого POSCAR в USPEX начинается со слова 'number=' или 'EA'.
    start_idxs = [i for i, ln in enumerate(lines)
                  if ln.strip().lower().startswith(("number=", "ea"))]
    if not start_idxs:
        st = parse_poscar_block(lines)
        return [st] if st else []
    start_idxs.append(len(lines))
    for a, b in zip(start_idxs, start_idxs[1:]):
        st = parse_poscar_block(lines[a:b])
        if st:
            structures.append(st)
    return structures


# ---------------------------------------------------------------------------
# Individuals
# ---------------------------------------------------------------------------
def parse_individuals(path: str) -> List[Individual]:
    result: List[Individual] = []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    for ln in lines:
        parts = ln.split()
        if len(parts) < 6 or not parts[0].isdigit():
            continue
        try:
            gen = int(parts[0])
            num = int(parts[1])
            # num_atoms_all в квадратных скобках, может быть '[8]' одним токеном.
            # Найдём числовые поля после скобок.
            rest = ln.split("]", 1)[-1].split() if "]" in ln else parts[2:]
            energy = float(rest[0])
            volume = float(rest[1])
            sg = rest[2]
            origin = rest[3] if len(rest) > 3 else ""
            eah = None
            # e_above_hull обычно идёт после origin/parents.
            nums = [p for p in rest[4:] if _is_number(p)]
            if nums:
                eah = float(nums[0])
            result.append(Individual(gen, num, energy, volume, sg, origin, eah))
        except (ValueError, IndexError):
            continue
    return result


# ---------------------------------------------------------------------------
# Сводка по папке результатов
# ---------------------------------------------------------------------------
@dataclass
class ResultsSummary:
    results_dir: str
    best_poscar_path: Optional[str] = None
    best_structure: Optional[Structure] = None
    individuals: List[Individual] = field(default_factory=list)
    output_tail: List[str] = field(default_factory=list)
    finished: bool = False
    n_relaxations: Optional[int] = None
    gathered_path: Optional[str] = None
    convex_hull_path: Optional[str] = None


def _find(results_dir: str, *names: str) -> Optional[str]:
    for name in names:
        p = os.path.join(results_dir, name)
        if os.path.isfile(p):
            return p
    return None


def load_results(results_dir: str) -> ResultsSummary:
    summary = ResultsSummary(results_dir=results_dir)

    best = _find(results_dir, "best_structure_POSCAR", "BESTgatheredPOSCARS")
    if best:
        summary.best_poscar_path = best
        if best.endswith("POSCARS"):
            structs = parse_multi_poscar(best)
            summary.best_structure = structs[0] if structs else None
        else:
            summary.best_structure = parse_poscar_file(best)

    indiv = _find(results_dir, "Individuals")
    if indiv:
        summary.individuals = parse_individuals(indiv)

    summary.gathered_path = _find(results_dir, "gatheredPOSCARS",
                                   "good_structures_POSCARS")
    summary.convex_hull_path = _find(results_dir, "extended_convex_hull_POSCARS")

    out = _find(results_dir, "OUTPUT.txt")
    if out:
        with open(out, "r", encoding="utf-8", errors="replace") as fh:
            olines = fh.read().splitlines()
        summary.output_tail = olines[-25:]
        for ln in olines:
            if "Job Finished" in ln:
                summary.finished = True
            m = re.search(r"runs\s+(\d+)\s+structural relaxations", ln)
            if m:
                summary.n_relaxations = int(m.group(1))
    return summary


def best_individuals(individuals: List[Individual], top: int = 5) -> List[Individual]:
    """Топ структур по энергии (или по e_above_hull, если есть)."""
    if not individuals:
        return []
    use_hull = any(i.e_above_hull is not None for i in individuals)
    if use_hull:
        key = lambda i: (i.e_above_hull if i.e_above_hull is not None else 1e9)
    else:
        key = lambda i: i.energy
    return sorted(individuals, key=key)[:top]
