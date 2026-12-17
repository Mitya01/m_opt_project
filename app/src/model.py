"""Исходные данные, ограничения и оценка расписания по формулам этапа «б»."""

from dataclasses import dataclass
from math import exp, isclose, isfinite, log1p, prod

Day = tuple[float, float, float]  # Часы трёх предметов за один день.
Schedule = tuple[Day, ...]       # Дни идут по порядку, начиная с первого.
TOLERANCE = 1e-8
MODES = {"F": "Ожидаемый балл", "G": "Гарантированный балл"}


@dataclass(frozen=True)
class Subject:
    name: str
    exam_day: int
    initial_score: float
    rate: float  # Доля пробела, которую закрывает один эффективный час.


@dataclass(frozen=True)
class Problem:
    subjects: tuple[Subject, ...] = (
        Subject("Методы оптимизации", 5, 40, 0.10),
        Subject("Теория вероятностей и математическая статистика", 8, 50, 0.08),
        Subject("Базы данных", 11, 60, 0.06),
    )
    hours: float = 6.0
    step: float = 0.25
    epsilon: float = 0.001
    ticket_probs: tuple[float, ...] = (0.2, 0.6, 0.2)  # Поправки +5, 0, −10.
    health_probs: tuple[float, ...] = (0.2, 0.6, 0.2)  # Коэффициенты 0,5, 1, 1,25.

    @property
    def periods(self) -> tuple[int, int, int]:
        """Число дней с тремя, двумя и одним доступным предметом."""
        first, second, third = self.subjects
        return (first.exam_day - 1, second.exam_day - first.exam_day,
                third.exam_day - second.exam_day)


def finite_number(value: object) -> bool:
    # В Python True и False могут вести себя как 1 и 0.
    if type(value) not in (int, float):
        return False
    try:
        return isfinite(value)
    except OverflowError:
        return False


def validate(problem: Problem, mode: str) -> None:
    if mode not in ("F", "G"):
        raise ValueError("Выберите режим F или G.")
    if not isinstance(problem.subjects, (tuple, list)) or len(problem.subjects) != 3:
        raise ValueError("Нужны три предмета в порядке сдачи экзаменов.")

    previous_day = 0
    for index, subject in enumerate(problem.subjects, start=1):
        if not isinstance(subject, Subject):
            raise ValueError(f"Проверьте данные предмета № {index}.")
        if not isinstance(subject.name, str) or not subject.name.strip():
            raise ValueError(f"Заполните название предмета № {index}.")
        if type(subject.exam_day) is not int or subject.exam_day <= previous_day:
            raise ValueError("Дни экзаменов должны быть положительными целыми "
                             "числами в строго возрастающем порядке.")
        previous_day = subject.exam_day
        if not finite_number(subject.initial_score) or not 10 <= subject.initial_score <= 95:
            raise ValueError(f"{subject.name} — начальный балл должен быть от 10 до 95.")
        if not finite_number(subject.rate) or not 0 < subject.rate < 1:
            raise ValueError(f"{subject.name} — задайте темп освоения между 0 и 1.")

    for name, probs in (("билетов", problem.ticket_probs),
                        ("самочувствия", problem.health_probs)):
        if (not isinstance(probs, (tuple, list)) or len(probs) != 3
                or any(not finite_number(p) or not 0 <= p <= 1 for p in probs)):
            raise ValueError(f"Задайте три вероятности {name} от 0 до 1.")
        if not isclose(sum(probs), 1.0, rel_tol=0, abs_tol=1e-12):
            raise ValueError(f"Сумма вероятностей {name} должна равняться единице.")

    if not finite_number(problem.hours) or not 0 <= problem.hours <= 24:
        raise ValueError("Дневной лимит должен быть от 0 до 24 часов.")
    if not finite_number(problem.step) or problem.step <= 0:
        raise ValueError("Шаг сетки должен быть больше нуля.")
    if not finite_number(problem.epsilon) or problem.epsilon <= 0:
        raise ValueError("Точность поиска должна быть больше нуля.")
    count = problem.hours / problem.step
    if not isfinite(count) or (problem.hours > 0 and round(count) == 0):
        raise ValueError("Проверьте соотношение шага и дневного лимита.")
    if not isclose(count, round(count), rel_tol=0, abs_tol=1e-9):
        raise ValueError("Дневной лимит должен делиться на шаг сетки без остатка.")


def validate_schedule(problem: Problem, schedule: Schedule) -> None:
    """О1–О3 проверяем по исходным часам до округления."""
    if (not isinstance(schedule, (tuple, list))
            or len(schedule) != problem.subjects[-1].exam_day - 1):
        raise ValueError("Требуется расписание до дня последнего экзамена.")
    for day, hours in enumerate(schedule, start=1):
        if (not isinstance(hours, (tuple, list)) or len(hours) != 3
                or not all(finite_number(x) for x in hours)):
            raise ValueError(f"День {day} — укажите три числовых значения.")
        if min(hours) < -TOLERANCE:
            raise ValueError(f"О1. День {day} — время занятий отрицательно.")
        if sum(hours) > problem.hours + TOLERANCE:
            raise ValueError(f"О2. День {day} — занято {sum(hours):g} ч при лимите "
                             f"{problem.hours:g} ч.")
        for subject, value in zip(problem.subjects, hours):
            if day >= subject.exam_day and abs(value) > TOLERANCE:
                raise ValueError(f"О3. День {day} — срок подготовки к экзамену "
                                 f"«{subject.name}» истёк.")


def initial_gaps(problem: Problem, mode: str) -> tuple[float, ...]:
    easy, _, hard = problem.ticket_probs
    correction = 5 * easy - 10 * hard if mode == "F" else -10
    return tuple(100 - s.initial_score - correction for s in problem.subjects)


def multiplier(problem: Problem, mode: str, index: int, hours: float) -> float:
    """Доля разрыва, оставшаяся после одного дня занятий."""
    # exp(t) = (1 - rate) ** hours. log1p точнее при малых темпах.
    t = log1p(-problem.subjects[index].rate) * hours
    if mode == "G":
        return exp(0.5 * t)
    poor, normal, good = problem.health_probs
    return poor * exp(0.5 * t) + normal * exp(t) + good * exp(1.25 * t)


def evaluate(problem: Problem, schedule: Schedule, mode: str) -> tuple[float, ...]:
    """Баллы по предметам для любого допустимого плана, включая неполную загрузку."""
    validate(problem, mode)
    validate_schedule(problem, schedule)
    scores = []
    for i, gap in enumerate(initial_gaps(problem, mode)):
        remaining = prod(multiplier(problem, mode, i, row[i])
                         for row in schedule[:problem.subjects[i].exam_day - 1])
        scores.append(100 - gap * remaining)
    return tuple(scores)
