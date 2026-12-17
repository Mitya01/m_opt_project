"""Дополнительная проверка исходной задачи и построение графиков."""

import numpy as np
from matplotlib.figure import Figure
from scipy.optimize import minimize

from src import Problem, validate_schedule


def reference(mode):
    """Задача из этапа «б» без сетки и без объединения дней."""
    p = Problem()
    cells = [(i, t) for i, s in enumerate(p.subjects) for t in range(s.exam_day - 1)]
    subjects, days = zip(*cells)
    n_days = p.subjects[-1].exam_day - 1

    def matrix(values):
        hours = np.zeros((3, n_days))
        hours[subjects, days] = values
        return hours

    def objective(values):
        # SLSQP минимизирует. Считаем минус средний балл напрямую.
        scores = []
        for s, hours in zip(p.subjects, matrix(values)):
            q = 1 - s.rate
            if mode == "F":
                factors = 0.2*q**(0.5*hours) + 0.6*q**hours + 0.2*q**(1.25*hours)
                gap = (101 - s.initial_score) * np.prod(factors)
            else:
                gap = (110 - s.initial_score) * q**(0.5 * sum(hours))
            scores.append(100 - gap)
        return -np.mean(scores)

    limit = {"type": "ineq", "fun": lambda x: p.hours - matrix(x).sum(axis=0)}
    result = minimize(objective, np.zeros(len(cells)), method="SLSQP",
                      bounds=[(0, p.hours)] * len(cells), constraints=limit,
                      options={"ftol": 1e-11, "maxiter": 500})
    if not result.success:
        raise ArithmeticError(result.message)
    validate_schedule(p, matrix(result.x).T.tolist())
    return -result.fun


def compare(rows):
    for mode in ("F", "G"):
        control = reference(mode)
        for name in (mode, f"{mode} / шаг 0,125"):
            diff = abs(rows[name][mode] - control)
            print(f"{name:18} SLSQP = {control:.8f}    Расхождение = {diff:.8f}")
            if diff > 0.01:
                raise ArithmeticError(f"Расхождение для {name} превысило 0,01 балла.")


def label(x):
    return f"{x:.2f}".replace(".", ",")


def draw(rows, folder):
    folder.mkdir(exist_ok=True)
    navy, teal, ochre = "#163954", "#08776F", "#F2B45B"
    grey = "#4F6575"
    fig = Figure(figsize=(11, 4.1), dpi=160)
    fig.text(.04, .89, "Распределение 60 часов между экзаменами",
             fontsize=18, weight="bold", color=navy)
    ax = fig.add_axes([.19, .16, .77, .57])
    names = ("Исходный", "F", "G")
    left = np.zeros(3)
    for i, (title, color) in enumerate(zip(
        ("Методы оптимизации", "Теория вероятностей и матстатистика", "Базы данных"),
        (navy, teal, ochre)
    ), start=1):
        hours = [rows[k][f"hours{i}"] for k in names]
        bars = ax.barh([2, 1, 0], hours, left=left, height=.64, color=color, label=title)
        ax.bar_label(bars, labels=[label(x) for x in hours], label_type="center",
                     color=navy if i == 3 else "white", weight="bold", fontsize=12)
        left += hours
    ax.set(yticks=[2, 1, 0], yticklabels=["Исходный", "План F", "План G"], xlim=(0, 60))
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(.40, .99),
              frameon=False, labelcolor=navy, fontsize=10)
    ax.spines[:].set_visible(False)
    ax.tick_params(axis="both", length=0, labelsize=11, colors=grey, pad=8)
    fig.text(.96, .034, "Часы за десять дней", ha="right", color=grey, fontsize=10)
    fig.savefig(folder / "05_hours.png")

    fig = Figure(figsize=(11, 4.9), dpi=160)
    fig.text(.04, .89, "Как меняется ожидаемый средний балл",
             fontsize=18, weight="bold", color=navy)
    fig.text(.04, .81, "Для каждой точки расписание рассчитано заново. Исходный вариант выделен тёмным.",
             fontsize=11, color=grey)
    for j, (title, ticks, keys) in enumerate([
        ("Темп освоения первого предмета", ["9 %", "10 %", "11 %"],
         ["Темп 9 %", "F", "Темп 11 %"]),
        ("Дневной лимит времени", ["5 ч", "6 ч", "7 ч"],
         ["Лимит 5 ч", "F", "Лимит 7 ч"]),
    ]):
        ax = fig.add_axes([.08 + .485*j, .16, .385, .51])
        ax.set_title(title, loc="left", color=navy, fontsize=12, weight="bold", pad=12)
        y = [rows[k]["F"] for k in keys]
        ax.plot(range(3), y, color=teal, lw=2.4)
        ax.scatter(range(3), y, color=[teal, navy, teal], s=[58, 100, 58], zorder=3)
        for i, value in enumerate(y):
            ax.annotate(label(value), (i, value), xytext=(0, 10),
                        textcoords="offset points", ha="center", color=navy, weight="bold")
        ax.set(xticks=range(3), xticklabels=ticks, xlim=(-.3, 2.3), ylim=(85.5, 93),
               yticks=[86, 88, 90, 92])
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#DFE8EE")
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=8, colors=grey, labelsize=11)
    fig.savefig(folder / "05_sensitivity.png")
