"""Контрольные расчёты из этапов «б»–«г» и граничные случаи."""

import unittest
from dataclasses import replace
from statistics import mean

from app.src import Problem, evaluate, solve, validate_schedule
from app.src.bellman import first_period_options
from app.src.broken_lines import maximize


def fifth_day(hours):
    """В этом примере занятия разрешены только в пятый день."""
    return ((0, 0, 0),) * 4 + (hours,) + ((0, 0, 0),) * 5


class ModelTests(unittest.TestCase):
    def test_hand_calculation(self):
        plan = fifth_day((0, 4, 2))
        self.assertAlmostEqual(mean(evaluate(Problem(), plan, "F")), 55.0844, places=4)
        self.assertAlmostEqual(mean(evaluate(Problem(), plan, "G")), 44.072)

    def test_constraints(self):
        for code, row in [("О1", (0, -1, 2)), ("О2", (0, 5, 2)), ("О3", (1, 3, 2))]:
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, code):
                validate_schedule(Problem(), fifth_day(row))

    def test_zero_hours(self):
        for mode, target in (("F", 49), ("G", 40)):
            result = solve(Problem(hours=0), mode)
            self.assertEqual(result.average, target)
            self.assertEqual(result.iterations, 0)
            self.assertEqual(result.pairs, 1)

    def test_other_calendar(self):
        subjects = tuple(replace(s, exam_day=d)
                         for s, d in zip(Problem().subjects, (3, 5, 7)))
        problem = Problem(subjects=subjects, hours=3, step=0.5)
        result = solve(problem)
        self.assertEqual(len(result.schedule), 6)
        self.assertEqual(result.schedule[-1], (0, 0, 3))
        validate_schedule(problem, result.schedule)


class MethodTests(unittest.TestCase):
    def test_known_interior_maximum(self):
        answer = maximize(lambda x: 10 - abs(x - 2.5), 0, 6, 1, 0.001)
        self.assertAlmostEqual(answer.point, 2.5)
        self.assertAlmostEqual(answer.value, 10)
        self.assertLessEqual(answer.upper_bound - answer.value, 0.001)

    def test_constant_function(self):
        answer = maximize(lambda x: 12, 0, 6, 0, 0.001)
        self.assertEqual((answer.point, answer.value, answer.iterations), (0, 12, 0))

    def test_known_boundary_maximum(self):
        # Для одного дня лучшим является правый конец отрезка.
        def score(z):
            return mean(evaluate(Problem(), fifth_day((0, z, 6 - z)), "F"))

        answer = maximize(score, 0, 6, 2, 0.001)
        self.assertEqual(answer.point, 6)
        self.assertAlmostEqual(answer.value, 55.3484, places=4)

    def test_grid(self):
        grid = list(first_period_options(Problem()))
        self.assertEqual(len(grid), 325)
        self.assertEqual(len(set(grid)), 325)
        self.assertEqual(grid[314], (5, 1, 0))

    def test_both_modes(self):
        problem = Problem()
        for mode, expected in (("F", 89.3371), ("G", 74.4460)):
            with self.subTest(mode=mode):
                result = solve(problem, mode)
                self.assertAlmostEqual(result.average, expected, places=4)
                self.assertEqual(result.pairs, 325)
                self.assertGreaterEqual(result.grid_upper_bound, result.average)
                self.assertLessEqual(result.grid_upper_bound - result.average, problem.epsilon)
                validate_schedule(problem, result.schedule)
                for row in result.schedule:
                    self.assertAlmostEqual(sum(row), problem.hours)
