"""База знаний параметров USPEX INPUT.txt.

Здесь собрано человекочитаемое описание параметров, которые чаще всего
встречаются в INPUT.txt. Каждая запись объясняет, *что* параметр делает, какие
значения допустимы и как он влияет на скорость/качество расчёта.

Именно этот модуль превращает "магические числа" INPUT.txt в понятные объяснения
как для команды ``explain`` (разбор чужого файла), так и для мастера ``new``
(сборка нового файла).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional


# ---------------------------------------------------------------------------
# Модель одного параметра
# ---------------------------------------------------------------------------
@dataclass
class Param:
    """Описание одного параметра INPUT.txt."""

    key: str                       # каноническое имя, как в INPUT.txt
    section: str                   # к какой секции относится
    title: str                     # короткое название (RU)
    kind: str                      # 'int' | 'float' | 'str' | 'choice' | 'block'
    summary: str                   # одно-двух-строчное объяснение
    details: str = ""              # развёрнутое объяснение
    default: Optional[str] = None  # значение по умолчанию (как строка)
    choices: Dict[str, str] = field(default_factory=dict)  # значение -> смысл
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    unit: str = ""
    required: bool = False
    speed_note: str = ""           # как параметр влияет на скорость
    # Проверка значения: возвращает None если ок, иначе текст ошибки.
    validator: Optional[Callable[[str], Optional[str]]] = None

    def describe_value(self, raw: str) -> str:
        """Вернуть человекочитаемое пояснение для конкретного значения."""
        raw = (raw or "").strip()
        if self.choices:
            # Для составных значений (например, "1 1 1") поясним каждый токен.
            tokens = raw.split()
            if len(tokens) > 1 and all(t in self.choices for t in tokens):
                # Если все этапы одинаковые — не повторять описание N раз.
                if len(set(tokens)) == 1:
                    t = tokens[0]
                    return f"{len(tokens)} этап(а/ов), все — {t}: {self.choices[t]}"
                return "; ".join(
                    f"этап {i + 1}: {t} = {self.choices[t]}"
                    for i, t in enumerate(tokens)
                )
            if raw in self.choices:
                return self.choices[raw]
        return ""


# Порядок секций для вывода и записи файла.
SECTION_ORDER: List[str] = [
    "TYPE OF RUN AND SYSTEM",
    "POPULATION",
    "FIRST VAR. COMP. GENERATION",
    "VARIATION OPERATORS",
    "CONSTRAINTS",
    "DETAILS OF AB INITIO CALCULATIONS",
]


# ---------------------------------------------------------------------------
# Словари-декодеры для составных значений
# ---------------------------------------------------------------------------
CALC_METHODS = {
    "USPEX": "эволюционный поиск глобального минимума (основной режим)",
    "VCNEB": "поиск пути перехода между двумя структурами (Variable-Cell NEB)",
    "META": "метадинамика (эволюция структуры под давлением)",
    "PSO": "оптимизация роем частиц",
}

OPT_TYPES = {
    "1": "энтальпия / полная энергия (стабильность) — самый частый выбор",
    "-1": "максимизировать энтальпию (редко)",
    "2": "объём ячейки",
    "3": "твёрдость (hardness)",
    "4": "структурный порядок",
    "5": "плотность",
    "6": "магнитный момент",
    "7": "ширина запрещённой зоны (band gap)",
    "8": "диэлектрическая проницаемость",
    "9": "модуль всестороннего сжатия (bulk modulus)",
    "10": "поведение под давлением / термоэлектрика",
}

# abinitioCode: чем релаксируется/считается энергия каждой структуры.
ABINITIO_CODES = {
    "0": "MatterSim — встроенный ML-потенциал (быстро, внешний код не нужен)",
    "1": "VASP (DFT, точно, но медленно; нужна лицензия и потенциалы)",
    "2": "SIESTA (DFT)",
    "3": "GULP (классические потенциалы, очень быстро)",
    "4": "LAMMPS (классические/ML потенциалы)",
    "5": "CP2K (DFT)",
    "6": "Quantum Espresso (DFT)",
    "7": "FHI-aims (DFT)",
    "8": "ATK",
    "9": "CASTEP (DFT)",
    "10": "Tinker",
    "11": "MOPAC (полуэмпирика)",
    "13": "DMACRYS (молекулярные кристаллы)",
    "14": "ORCA (квантовая химия)",
}

WHICH_CLUSTER = {
    "0": "запуск локально напрямую, без системы очередей",
    "1": "локальная отправка задач через job-script",
    "2": "удалённая отправка на кластер (по SSH)",
    "-1": "локально, специальный режим (как в примере с молекулами)",
}


def decode_calculation_type(value: str) -> str:
    """Расшифровать 3-значный calculationType (напр. 300, 301, 310).

    Формат: <dimension><molecular><varcomp>.
    """
    v = (value or "").strip()
    sign = ""
    if v.startswith("-"):
        sign = "поверхность/особый режим (отрицательный знак); "
        v = v[1:]
    if not v.isdigit() or len(v) < 3:
        return "не удалось распознать формат (ожидается 3 цифры, напр. 300)"
    dim, mol, var = v[-3], v[-2], v[-1]
    dim_map = {
        "0": "0D — изолированный кластер/молекула",
        "1": "1D — полимер/нанопроволока",
        "2": "2D — слой/поверхность",
        "3": "3D — объёмный кристалл",
    }
    parts = [
        sign + dim_map.get(dim, f"размерность={dim}"),
        "молекулярный кристалл" if mol == "1" else "атомарный (не молекулярный)",
        "переменный состав (varcomp)" if var == "1" else "фиксированный состав",
    ]
    return "; ".join(parts)


# ---------------------------------------------------------------------------
# Валидаторы
# ---------------------------------------------------------------------------
def _is_int(raw: str) -> Optional[str]:
    try:
        int(raw.strip())
        return None
    except ValueError:
        return "ожидается целое число"


def _is_float(raw: str) -> Optional[str]:
    try:
        float(raw.strip())
        return None
    except ValueError:
        return "ожидается число"


def _positive_int(raw: str) -> Optional[str]:
    err = _is_int(raw)
    if err:
        return err
    if int(raw.strip()) <= 0:
        return "должно быть положительным"
    return None


def _fraction(raw: str) -> Optional[str]:
    err = _is_float(raw)
    if err:
        return err
    v = float(raw.strip())
    if not (0.0 <= v <= 1.0):
        return "доля должна быть в диапазоне 0..1"
    return None


# ---------------------------------------------------------------------------
# Собственно база параметров
# ---------------------------------------------------------------------------
PARAMS: Dict[str, Param] = {}


def _add(p: Param) -> None:
    PARAMS[p.key] = p


# --- Секция: тип расчёта и система ------------------------------------------
_add(Param(
    key="calculationMethod", section="TYPE OF RUN AND SYSTEM",
    title="Метод расчёта", kind="choice",
    summary="Какой алгоритм поиска запускается.",
    details="Для предсказания кристаллической структуры почти всегда USPEX.",
    default="USPEX", choices=CALC_METHODS, required=True,
))
_add(Param(
    key="calculationType", section="TYPE OF RUN AND SYSTEM",
    title="Тип расчёта", kind="str",
    summary="3 цифры: размерность + молекулярность + переменность состава.",
    details=("Первая цифра — размерность (3 = объёмный кристалл), вторая — "
             "молекулярный ли кристалл (0/1), третья — переменный ли состав "
             "(0 — фиксированный, 1 — varcomp). Например 300 = обычный 3D-кристалл "
             "фиксированного состава; 301 = 3D с переменным составом."),
    default="300", required=True,
))
_add(Param(
    key="optType", section="TYPE OF RUN AND SYSTEM",
    title="Что оптимизируем", kind="choice",
    summary="Свойство, которое USPEX старается минимизировать (или максимизировать).",
    details=("1 — энтальпия/энергия (искать самую стабильную структуру). "
             "Знак минус перед значением означает максимизацию свойства."),
    default="1", choices=OPT_TYPES, required=True,
))
_add(Param(
    key="atomType", section="TYPE OF RUN AND SYSTEM",
    title="Типы атомов", kind="block",
    summary="Химические элементы в системе (символы через пробел).",
    details="Например: 'Si' или 'Mg Al O'. Порядок важен: он соответствует numSpecies.",
    required=True,
))
_add(Param(
    key="numSpecies", section="TYPE OF RUN AND SYSTEM",
    title="Число атомов каждого типа", kind="block",
    summary="Сколько атомов каждого элемента в ячейке.",
    details=("Для фиксированного состава — одна строка, напр. '8' (8 атомов Si) или "
             "'8 4' (8 атомов первого типа, 4 второго). Для переменного состава — "
             "несколько строк-блоков, задающих строительные блоки состава."),
    required=True,
))
_add(Param(
    key="AutoFrac", section="TYPE OF RUN AND SYSTEM",
    title="Автоподбор долей операторов", kind="choice",
    summary="Разрешить USPEX самому подстраивать доли вариационных операторов.",
    details="1 — включить автоподстройку (рекомендуется), 0 — использовать заданные вручную доли.",
    default="1", choices={"1": "включено", "0": "выключено"},
))

# --- Секция: популяция ------------------------------------------------------
_add(Param(
    key="populationSize", section="POPULATION",
    title="Размер популяции", kind="int",
    summary="Сколько структур считается в каждом поколении (кроме первого).",
    details=("Больше — тщательнее поиск, но каждое поколение дольше. Типично "
             "20–40 для простых систем, 100+ для сложных/varcomp."),
    default="20", minimum=1, validator=_positive_int, required=True,
    speed_note="Прямо пропорционально времени поколения: меньше значение = быстрее.",
))
_add(Param(
    key="initialPopSize", section="POPULATION",
    title="Размер первого поколения", kind="int",
    summary="Сколько случайных структур сгенерировать на старте.",
    details="Обычно равно или чуть больше populationSize, чтобы стартовое разнообразие было выше.",
    default="20", minimum=1, validator=_positive_int,
    speed_note="Увеличивает длительность только первого поколения.",
))
_add(Param(
    key="numGenerations", section="POPULATION",
    title="Максимум поколений", kind="int",
    summary="Верхняя граница числа поколений эволюции.",
    details="Расчёт остановится либо по достижении этого числа, либо по критерию stopCrit.",
    default="20", minimum=1, validator=_positive_int, required=True,
    speed_note="Меньше поколений = быстрее, но выше риск не найти оптимум.",
))
_add(Param(
    key="stopCrit", section="POPULATION",
    title="Критерий останова", kind="int",
    summary="Остановиться, если лучшая структура не меняется столько поколений подряд.",
    details="Хороший способ не тратить время впустую: если оптимум найден, расчёт завершится раньше numGenerations.",
    default="10", minimum=1, validator=_positive_int,
    speed_note="Меньше значение = раньше остановка = быстрее.",
))
_add(Param(
    key="bestFrac", section="POPULATION",
    title="Доля лучших для потомства", kind="float",
    summary="Какая доля лучших структур допускается к порождению следующего поколения.",
    details="Типично 0.5–0.7. Слишком малая доля снижает разнообразие.",
    default="0.6", minimum=0.0, maximum=1.0, validator=_fraction,
))
_add(Param(
    key="reoptOld", section="POPULATION",
    title="Переоптимизация выживших", kind="choice",
    summary="Пересчитывать ли перенесённые в новое поколение структуры.",
    default="1", choices={"1": "да", "0": "нет"},
))
_add(Param(
    key="keepBestHM", section="POPULATION",
    title="Сколько лучших переносить", kind="int",
    summary="Сколько лучших структур гарантированно переходит в следующее поколение.",
    validator=_positive_int,
))

# --- Секция: переменный состав ---------------------------------------------
_add(Param(
    key="firstGeneMax", section="FIRST VAR. COMP. GENERATION",
    title="Макс. составов в 1-м поколении", kind="int",
    summary="Сколько разных составов пробовать в первом поколении (varcomp).",
    validator=_positive_int,
))
_add(Param(
    key="minAt", section="FIRST VAR. COMP. GENERATION",
    title="Мин. число атомов в ячейке", kind="int",
    summary="Нижняя граница числа атомов в ячейке (varcomp).",
    validator=_positive_int,
    speed_note="Меньшие ячейки считаются быстрее.",
))
_add(Param(
    key="maxAt", section="FIRST VAR. COMP. GENERATION",
    title="Макс. число атомов в ячейке", kind="int",
    summary="Верхняя граница числа атомов в ячейке (varcomp).",
    validator=_positive_int,
    speed_note="Большие ячейки резко увеличивают время релаксации — держите maxAt умеренным.",
))

# --- Секция: вариационные операторы ----------------------------------------
_frac_docs = {
    "fracGene": ("Наследственность (heredity)",
                 "Доля потомков, полученных скрещиванием двух родителей. Основной оператор."),
    "fracRand": ("Случайные симметричные",
                 "Доля новых случайных структур, сгенерированных по пространственным группам."),
    "fracPyxtal": ("Случайные через PyXtal",
                   "Доля случайных структур, сгенерированных библиотекой PyXtal (по симметрии)."),
    "fracTopRand": ("Топологические случайные",
                    "Доля случайных структур, сгенерированных топологическим алгоритмом."),
    "fracPerm": ("Перестановки (permutation)",
                 "Доля потомков, полученных перестановкой атомов разных сортов. Полезно для сплавов."),
    "fracAtomsMut": ("Мягкая мутация атомов (softmutation)",
                     "Доля потомков, полученных смещением атомов вдоль мягких мод. Хорошо для доводки."),
    "fracTransMut": ("Трансмутация",
                     "Доля потомков со сменой сорта атома. Актуально для varcomp."),
    "fracTrans": ("Трансмутация",
                  "Доля потомков со сменой сорта атома (варкомп)."),
    "fracLatMut": ("Мутация решётки",
                   "Доля потомков с деформацией элементарной ячейки."),
    "fracRotMut": ("Ротационная мутация",
                   "Доля потомков с поворотом молекул (для молекулярных кристаллов)."),
}
for _k, (_t, _d) in _frac_docs.items():
    _add(Param(
        key=_k, section="VARIATION OPERATORS", title=_t, kind="float",
        summary=f"{_d}",
        details="Сумма всех долей fracXXX должна давать примерно 1.0.",
        minimum=0.0, maximum=1.0, validator=_fraction,
    ))

# --- Секция: ограничения ----------------------------------------------------
_add(Param(
    key="Latticevalues", section="CONSTRAINTS",
    title="Параметры решётки/объёма", kind="block",
    summary="Стартовый объём (или параметры ячейки) для генерации структур.",
))
_add(Param(
    key="MolCenters", section="CONSTRAINTS",
    title="Центры молекул", kind="block",
    summary="Задание молекулярных единиц (для молекулярных кристаллов).",
))
_add(Param(
    key="toleranceFing", section="CONSTRAINTS",
    title="Порог схожести структур", kind="float",
    summary="Толеранс по фингерпринту: насколько структуры считаются одинаковыми.",
    details="Меньше значение — строже отбор дубликатов (структуры считаются разными чаще).",
    validator=_is_float,
))
_add(Param(
    key="minDistMatrice", section="CONSTRAINTS",
    title="Мин. межатомные расстояния", kind="block",
    summary="Матрица минимально допустимых расстояний между сортами атомов.",
))

# --- Секция: ab initio ------------------------------------------------------
_add(Param(
    key="abinitioCode", section="DETAILS OF AB INITIO CALCULATIONS",
    title="Код релаксации по этапам", kind="block",
    summary="Каким кодом считать/релаксировать структуры на каждом этапе.",
    details=("Несколько чисел = несколько последовательных этапов релаксации "
             "(от грубого к точному). '0 0 0' — три этапа встроенным ML-потенциалом "
             "MatterSim. '1 1 1' — три этапа VASP. Можно смешивать, напр. '0 0 1' "
             "(быстрый предпросмотр ML, затем точный DFT)."),
    choices=ABINITIO_CODES, default="0 0 0",
    speed_note=("Главный рычаг скорости: MatterSim (0) в разы быстрее DFT (1). "
                "Дешёвые коды на ранних этапах экономят массу времени."),
))
_add(Param(
    key="commandExecutable", section="DETAILS OF AB INITIO CALCULATIONS",
    title="Команда запуска внешнего кода", kind="block",
    summary="Как именно вызывать внешний код (VASP/GULP/...) на каждом этапе.",
    details="Не нужно для MatterSim (abinitioCode 0). Пример для GULP: 'gulp < input > output'.",
))
_add(Param(
    key="KresolStart", section="DETAILS OF AB INITIO CALCULATIONS",
    title="K-разрешение по этапам", kind="block",
    summary="Плотность k-сетки для DFT на каждом этапе (только для DFT-кодов).",
    details="Большее число = более грубая (редкая) сетка = быстрее, но менее точно. Обычно первые этапы грубее.",
    speed_note="Более грубая сетка на ранних этапах заметно ускоряет DFT.",
))
_add(Param(
    key="numParallelCalcs", section="DETAILS OF AB INITIO CALCULATIONS",
    title="Параллельных релаксаций", kind="int",
    summary="Сколько структур релаксируется одновременно.",
    details=("Главный параметр параллелизма на одной машине. Оптимум ≈ "
             "(число ядер) / coresPerJob."),
    default="1", minimum=1, validator=_positive_int,
    speed_note="Ключевой ускоритель на многоядерной машине: поднимайте до числа ядер / coresPerJob.",
))
_add(Param(
    key="coresPerJob", section="DETAILS OF AB INITIO CALCULATIONS",
    title="Ядер на одну релаксацию", kind="int",
    summary="Сколько ядер выделяется на релаксацию одной структуры.",
    details="Для быстрых ML-потенциалов обычно 1. Для тяжёлого DFT — больше.",
    default="1", minimum=1, validator=_positive_int,
    speed_note="numParallelCalcs * coresPerJob не должно превышать число физических ядер.",
))
_add(Param(
    key="whichCluster", section="DETAILS OF AB INITIO CALCULATIONS",
    title="Где запускать", kind="choice",
    summary="Локальный запуск, локальная очередь задач или удалённый кластер.",
    default="0", choices=WHICH_CLUSTER,
))
_add(Param(
    key="ExternalPressure", section="DETAILS OF AB INITIO CALCULATIONS",
    title="Внешнее давление", kind="float",
    summary="Давление, при котором ищется структура.",
    details="В ГПа. 0 — обычные условия. Ненулевое давление ищет фазы высокого давления.",
    default="0.0", unit="ГПа", validator=_is_float,
))
_add(Param(
    key="sleepSeconds", section="DETAILS OF AB INITIO CALCULATIONS",
    title="Пауза опроса", kind="int",
    summary="Как часто (в секундах) USPEX проверяет завершение релаксаций.",
    details="Не влияет на результат, только на отзывчивость менеджера задач.",
    default="1", minimum=1, validator=_positive_int,
))


def get(key: str) -> Optional[Param]:
    """Вернуть описание параметра по имени (без учёта регистра)."""
    if key in PARAMS:
        return PARAMS[key]
    low = key.lower()
    for k, p in PARAMS.items():
        if k.lower() == low:
            return p
    return None


def params_in_section(section: str) -> List[Param]:
    return [p for p in PARAMS.values() if p.section == section]
