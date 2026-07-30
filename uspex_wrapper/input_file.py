"""Чтение и запись файла USPEX ``INPUT.txt``.

Формат INPUT.txt состоит из двух видов записей:

* Скалярные строки вида ``VALUE : name (необязательный комментарий)``.
* Блоки вида::

      % blockName
      ...содержимое (одна или несколько строк)...
      % EndblockName

Маркеры конца блока в USPEX именуются непоследовательно (``EndOptType``,
``ENDabinit``, ``Kresolend`` ...), поэтому парсер не полагается на их имена:
блок начинается на первой строке с ``%`` и заканчивается на следующей строке
с ``%``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from . import parameters


# Канонические маркеры конца блоков (для записи файла).
BLOCK_END_MARKERS = {
    "optType": "EndOptType",
    "atomType": "EndAtomType",
    "numSpecies": "EndNumSpecies",
    "abinitioCode": "ENDabinit",
    "commandExecutable": "EndExecutable",
    "KresolStart": "Kresolend",
    "Latticevalues": "Endvalues",
    "MolCenters": "EndMol",
    "minDistMatrice": "EndDistances",
}


@dataclass
class UspexInput:
    """Разобранное содержимое INPUT.txt.

    ``scalars`` — отображение имя параметра -> значение (строка).
    ``blocks``  — отображение имя блока -> список строк содержимого.
    ``order``   — порядок появления ключей (для сохранения исходного вида).
    """

    scalars: Dict[str, str] = field(default_factory=dict)
    blocks: Dict[str, List[str]] = field(default_factory=dict)
    order: List[Tuple[str, str]] = field(default_factory=list)  # (kind, key)

    # -- удобные аксессоры --------------------------------------------------
    def get(self, key: str) -> Optional[str]:
        if key in self.scalars:
            return self.scalars[key]
        if key in self.blocks:
            return "\n".join(self.blocks[key])
        return None

    def has(self, key: str) -> bool:
        return key in self.scalars or key in self.blocks

    def set_scalar(self, key: str, value: str) -> None:
        if key not in self.scalars:
            self.order.append(("scalar", key))
        self.scalars[key] = str(value)

    def set_block(self, key: str, lines: List[str]) -> None:
        if key not in self.blocks:
            self.order.append(("block", key))
        self.blocks[key] = list(lines)


def parse_text(text: str) -> UspexInput:
    """Разобрать текст INPUT.txt."""
    lines = text.splitlines()
    data = UspexInput()
    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or _is_decoration(stripped):
            i += 1
            continue
        if stripped.startswith("%"):
            # Начало блока. Имя — первый токен после '%'.
            name = stripped[1:].strip().split()[0] if stripped[1:].strip() else ""
            content: List[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("%"):
                if lines[i].strip():
                    content.append(lines[i].rstrip())
                i += 1
            # Строка с закрывающим '%' (если есть) — пропускаем.
            if i < n:
                i += 1
            if name:
                data.set_block(_canonical_block_name(name), content)
            continue
        if ":" in stripped:
            value, rest = stripped.split(":", 1)
            name_tokens = rest.strip().split()
            if name_tokens:
                key = _canonical_scalar_name(name_tokens[0])
                data.set_scalar(key, value.strip())
        i += 1
    return data


def parse_file(path: str) -> UspexInput:
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return parse_text(fh.read())


def _is_decoration(line: str) -> bool:
    """Строки-разделители из звёздочек/заголовки секций и т.п."""
    if line.startswith("PARAMETERS"):
        return True
    stripped = line.strip("*").strip()
    if not line.strip("* "):
        return True
    # Строки-заголовки секций внутри звёздочек: "*   POPULATION   *"
    if line.startswith("*") and line.endswith("*"):
        return True
    return False


def _canonical_scalar_name(name: str) -> str:
    p = parameters.get(name)
    return p.key if p else name


def _canonical_block_name(name: str) -> str:
    p = parameters.get(name)
    return p.key if p else name


def render(data: UspexInput) -> str:
    """Собрать канонический текст INPUT.txt, сгруппированный по секциям.

    Порядок секций и параметров берётся из :mod:`parameters`, что делает файл
    аккуратным и предсказуемым. Неизвестные ключи выводятся в конце.
    """
    out: List[str] = ["PARAMETERS EVOLUTIONARY ALGORITHM"]
    written = set()

    for section in parameters.SECTION_ORDER:
        section_params = parameters.params_in_section(section)
        present = [p for p in section_params if data.has(p.key)]
        if not present:
            continue
        out.append(_section_header(section))
        for p in section_params:
            if not data.has(p.key):
                continue
            out.extend(_render_entry(p.key, data))
            written.add(p.key)
        out.append("")

    # Неизвестные / без секции ключи.
    leftovers = [k for k in list(data.scalars) + list(data.blocks) if k not in written]
    if leftovers:
        out.append("******************************************")
        out.append("*                 OTHER                  *")
        out.append("******************************************")
        for k in leftovers:
            out.extend(_render_entry(k, data))
        out.append("")

    return "\n".join(out).rstrip() + "\n"


def _section_header(section: str) -> str:
    line = "*" * 42
    mid = f"*{section.center(40)}*"
    return f"{line}\n{mid}\n{line}"


def _render_entry(key: str, data: UspexInput) -> List[str]:
    if key in data.scalars:
        p = parameters.get(key)
        comment = f"  ({p.title})" if p else ""
        return [f"{data.scalars[key]:<8}: {key}{comment}"]
    if key in data.blocks:
        end = BLOCK_END_MARKERS.get(key, "End" + key)
        body = data.blocks[key]
        return [f"% {key}"] + list(body) + [f"% {end}"]
    return []


def write_file(data: UspexInput, path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(render(data))
