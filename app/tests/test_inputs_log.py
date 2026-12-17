"""Проверки формы и файла журнала без запуска графического окна."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.src import Problem, solve
from app.src.inputs import defaults, parse_form
from app.src.journal import append_record, make_record


class InputTests(unittest.TestCase):
    def test_percentages_and_comma(self):
        data = defaults()
        data["step"] = "0,25"
        self.assertEqual(parse_form(data), Problem())
        data["rate0"] = "9,5"
        self.assertAlmostEqual(parse_form(data).subjects[0].rate, 0.095)

    def test_invalid_values(self):
        for key, value in (("day0", "5.5"), ("day1", "5"), ("rate2", "100"),
                           ("name0", " "), ("score1", "96"), ("step", "0"),
                           ("hours", "nan"), ("epsilon", "inf"), ("mode", ""),
                           ("ticket0", "-1"), ("health2", "15"), ("step", "0.7")):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                parse_form({**defaults(), key: value})

    def test_changed_probabilities(self):
        problem = parse_form({**defaults(), "ticket0": "10", "ticket2": "30"})
        self.assertEqual(problem.ticket_probs, (0.1, 0.6, 0.3))


class JournalTests(unittest.TestCase):
    def test_two_records(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "data" / "calculations.log"
            problem = Problem(step=3)
            result = solve(problem)
            append_record(make_record(problem, result, 0.123), path)
            append_record("Ошибка ввода", path)
            text = path.read_text(encoding="utf-8")
            for item in ("Критерий F", "Проверено пар — 6", "О1", "О2", "О3",
                         "0.123000", "День  10", "Разделений", "Ошибка ввода",
                         f"{result.average:.8f}", str(result.schedule[4][1])):
                self.assertIn(item, text)
