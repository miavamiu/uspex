"""Лёгкие тесты парсеров на реальных примерах USPEX.

Запуск:  py -m pytest -q          (если установлен pytest)
или:     py tests/test_wrapper.py  (запустит проверки вручную)

Тесты используют примеры из ``C:\\uspex`` если они доступны; иначе часть
проверок пропускается.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uspex_wrapper import parameters
from uspex_wrapper.input_file import parse_text, render
from uspex_wrapper.parameters import decode_calculation_type
from uspex_wrapper.results import parse_individuals, parse_poscar_block


SAMPLE_INPUT = """PARAMETERS EVOLUTIONARY ALGORITHM
******************************************
*      TYPE OF RUN AND SYSTEM            *
******************************************
USPEX : calculationMethod (USPEX, VCNEB, META)
301   : calculationType (dimension: 0-3; molecule: 0/1; varcomp: 0/1)

% atomType
Mo B
% EndAtomType

% numSpecies
1 0
0 1
% EndNumSpecies

% abinitioCode
3 3 3 3
% ENDabinit

% commandExecutable
gulp < input > output
% EndExecutable

120     : numParallelCalcs
1       : coresPerJob
"""

SAMPLE_POSCAR = """number=161, energy=-43.31, e_above_hull=0.0, opt_property=0.0
1.0
   5.0 0.0 0.0
   0.0 5.0 0.0
   0.0 0.0 5.0
Si
8
Direct
   0.0 0.0 0.0
   0.1 0.1 0.1
   0.2 0.2 0.2
   0.3 0.3 0.3
   0.4 0.4 0.4
   0.5 0.5 0.5
   0.6 0.6 0.6
   0.7 0.7 0.7
"""


def test_parse_scalars_and_blocks():
    data = parse_text(SAMPLE_INPUT)
    assert data.get("calculationMethod") == "USPEX"
    assert data.get("calculationType") == "301"
    assert data.blocks["atomType"] == ["Mo B"]
    assert data.blocks["numSpecies"] == ["1 0", "0 1"]
    assert data.blocks["abinitioCode"] == ["3 3 3 3"]
    assert data.blocks["commandExecutable"] == ["gulp < input > output"]
    assert data.get("numParallelCalcs") == "120"
    print("ok: parse scalars & blocks")


def test_render_roundtrip():
    data = parse_text(SAMPLE_INPUT)
    text = render(data)
    data2 = parse_text(text)
    assert data2.get("calculationType") == "301"
    assert data2.blocks["numSpecies"] == ["1 0", "0 1"]
    assert data2.blocks["commandExecutable"] == ["gulp < input > output"]
    print("ok: render round-trip")


def test_decode_calculation_type():
    assert "3D" in decode_calculation_type("300")
    assert "фиксированный" in decode_calculation_type("300")
    assert "переменный" in decode_calculation_type("301")
    assert "молекул" in decode_calculation_type("310")
    print("ok: decode calculationType")


def test_parse_poscar():
    st = parse_poscar_block(SAMPLE_POSCAR.splitlines())
    assert st is not None
    assert st.symbols == ["Si"]
    assert st.counts == [8]
    assert st.natoms == 8
    assert abs(st.volume() - 125.0) < 1e-6
    assert abs(st.meta["energy"] - (-43.31)) < 1e-6
    print("ok: parse POSCAR")


def test_parse_individuals(tmp_path=None):
    line = ("         1        1             [8]   -40.942       120.784"
            "            51   PyxtalFirstGenParallel        []          2.374"
            "          2.374           0.002     3.297     3.295")
    import tempfile
    path = os.path.join(tempfile.mkdtemp(), "Individuals")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("header line ignored\n" + line + "\n")
    rows = parse_individuals(path)
    assert len(rows) == 1
    assert rows[0].number == 1
    assert abs(rows[0].energy - (-40.942)) < 1e-6
    assert rows[0].space_group == "51"
    assert rows[0].origin == "PyxtalFirstGenParallel"
    assert abs((rows[0].e_above_hull or 0) - 2.374) < 1e-6
    print("ok: parse Individuals")


def test_params_have_descriptions():
    for key, p in parameters.PARAMS.items():
        assert p.summary, f"нет summary у {key}"
        assert p.section in parameters.SECTION_ORDER, f"плохая секция у {key}"
    print("ok: params descriptions")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            pass
    test_parse_scalars_and_blocks()
    test_render_roundtrip()
    test_decode_calculation_type()
    test_parse_poscar()
    test_parse_individuals()
    test_params_have_descriptions()
    print("\nВсе проверки пройдены.")
