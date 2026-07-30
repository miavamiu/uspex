"""Формирование понятной сводки результатов прогона USPEX."""

from __future__ import annotations

from typing import List

from . import utils
from .results import Individual, ResultsSummary, Structure, best_individuals


def format_structure(st: Structure) -> str:
    lines: List[str] = []
    lines.append(f"  Формула:     {utils.subheader(st.formula)}  ({st.natoms} атомов)")
    if "energy" in st.meta:
        lines.append(f"  Энергия:     {st.meta['energy']:.4f} эВ")
    if "e_above_hull" in st.meta:
        lines.append(f"  Над оболочкой: {st.meta['e_above_hull']:.4f} эВ/атом "
                     "(0 = термодинамически стабильна)")
    lines.append(f"  Объём:       {st.volume():.2f} Å³")
    lines.append("  Вектора решётки (Å):")
    for row in st.lattice:
        lines.append("    " + "  ".join(f"{x:10.4f}" for x in row))
    return "\n".join(lines)


def _format_individual_table(rows: List[Individual]) -> str:
    header = f"    {'#':>4} {'поколение':>9} {'энергия(эВ)':>12} {'объём(Å³)':>10} {'группа':>7}"
    hull = any(r.e_above_hull is not None for r in rows)
    if hull:
        header += f" {'над обол.':>9}"
    header += "  происхождение"
    lines = [utils.color(header, "dim")]
    for r in rows:
        line = (f"    {r.number:>4} {r.generation:>9} {r.energy:>12.4f} "
                f"{r.volume:>10.2f} {r.space_group:>7}")
        if hull:
            eah = r.e_above_hull if r.e_above_hull is not None else float("nan")
            line += f" {eah:>9.4f}"
        line += f"  {r.origin}"
        lines.append(line)
    return "\n".join(lines)


def format_summary(summary: ResultsSummary, top: int = 5) -> str:
    lines: List[str] = []
    lines.append(utils.header("Результаты прогона USPEX"))
    lines.append(f"  Папка результатов: {summary.results_dir}")
    if summary.finished:
        lines.append("  " + utils.ok("Прогон завершён."))
    else:
        lines.append("  " + utils.warn("Признак завершения не найден "
                                        "(прогон идёт или прерван)."))
    if summary.n_relaxations:
        lines.append(f"  Всего релаксаций структур: {summary.n_relaxations}")

    if summary.best_structure:
        lines.append(utils.header("Лучшая найденная структура"))
        lines.append(format_structure(summary.best_structure))
        if summary.best_poscar_path:
            lines.append(utils.color(f"  файл: {summary.best_poscar_path}", "dim"))

    if summary.individuals:
        top_rows = best_individuals(summary.individuals, top)
        lines.append(utils.header(f"Топ-{len(top_rows)} структур"))
        lines.append(_format_individual_table(top_rows))
        lines.append(utils.wrap(
            "Чем ниже энергия (или 'над оболочкой' для переменного состава), тем "
            "стабильнее структура.", indent="  "))

    return "\n".join(lines)
