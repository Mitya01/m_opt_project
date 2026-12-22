"""Проверки выбора метода, ограничений объёма и выгрузки одного плана."""

import csv
import unittest
from dataclasses import replace
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.src import METHODS, Problem, evaluate, solve, validate_schedule
from app.src.export import export_csv
from app.src.inputs import defaults, parse_form
from app.src.journal import make_record
from app.src.search import check_workload


class SearchTest(unittest.TestCase):
    def test_reference(self):
        p = Problem()
        for mode, expected in (("F", 89.33678736), ("G", 74.44596757)):
            with self.subTest(mode=mode):
                r = solve(p, mode, "grid")
                self.assertEqual(r.method, "grid")
                self.assertEqual((r.pairs, r.iterations), (325, 8125))
                self.assertAlmostEqual(r.average, expected, places=7)
                self.assertGreaterEqual(r.grid_upper_bound, r.average)
                validate_schedule(p, r.schedule)
                for row in r.schedule:
                    for x in row:
                        self.assertAlmostEqual(x / p.step, round(x / p.step))
                log = make_record(p, r, 0.1)
                self.assertIn("Равномерный перебор", log)
                self.assertIn("Проверено узлов — 8125", log)

    def test_independent_enumeration(self):
        # Сравниваем с прямым перебором троек x, y, z без вызовов шага Беллмана.
        p = Problem(hours=3, step=1)
        for mode in ("F", "G"):
            values = []
            for x in range(4):
                for y in range(4 - x):
                    for z in range(4):
                        schedule = ((x, y, 3-x-y),)*4 + ((0, z, 3-z),)*3 + ((0, 0, 3),)*3
                        values.append(mean(evaluate(p, schedule, mode)))
            self.assertAlmostEqual(solve(p, mode, "grid").average, max(values))

    def test_grid_zero_and_no_first_period(self):
        p = Problem()
        self.assertEqual(solve(Problem(hours=0), "F", "grid").average, 49)
        subjects = (replace(p.subjects[0], exam_day=1), *p.subjects[1:])
        r = solve(replace(p, subjects=subjects), "G", "grid")
        self.assertEqual((r.pairs, r.iterations), (1, 25))
        self.assertEqual(r.schedule[0][0], 0)

    def test_compatibility(self):
        p = Problem(step=2)
        self.assertEqual(solve(p), solve(p, "F", "broken_lines"))
        self.assertEqual(parse_form({**defaults(), "method": "grid", "epsilon": ""}), Problem())
        with self.assertRaises(ValueError):
            parse_form({**defaults(), "method": "other"})
        with self.assertRaises(ValueError):
            solve(p, "F", "other")

    def test_limits(self):
        self.assertEqual(check_workload(Problem(step=0.05), "grid"), 7381)
        for method in METHODS:
            with self.assertRaisesRegex(ValueError, "сетк"):
                solve(Problem(step=0.001), "F", method)
        with self.assertRaisesRegex(ValueError, "узлов"):
            solve(Problem(hours=9, step=0.05), "F", "grid")
        with self.assertRaisesRegex(ValueError, "3650"):
            solve(parse_form({**defaults(), "day2": "100000"}))
        with patch("app.src.bellman.MAX_SPLITS", 1), self.assertRaises(ArithmeticError):
            solve(Problem())


class ExportTest(unittest.TestCase):
    def test_export_both_methods(self):
        p = Problem()
        name = 'Базы; данных "А"'
        p = replace(p, subjects=(replace(p.subjects[0], name=name),
                                 replace(p.subjects[1], name="=1+1"), p.subjects[2]))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Результат.csv"
            for method in METHODS:
                r = solve(p, "F", method)
                export_csv(path, p, r, 0.123)
                self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"))
                with path.open(encoding="utf-8-sig", newline="") as f:
                    rows = list(csv.reader(f, delimiter=";"))
                self.assertTrue(all(len(row) == 5 for row in rows))
                fields = {row[0]: row[1:] for row in rows}
                self.assertIn(METHODS[method].title, fields["Метод"][0])
                self.assertEqual(fields["Критерий"][0], "F")
                self.assertEqual(fields["Название"][:2], [name, "'=1+1"])
                self.assertEqual(fields["Время расчёта, с"][0], "0,123")
                self.assertEqual(float(fields["Средний балл"][0].replace(",", ".")), r.average)
                self.assertEqual(len(rows[-10:]), len(r.schedule))
                for i, row in enumerate(rows[-10:]):
                    self.assertEqual(row[0], str(i+1))
                    hours = tuple(float(x.replace(",", ".")) for x in row[1:4])
                    self.assertEqual(hours, r.schedule[i])
                    self.assertAlmostEqual(sum(hours), p.hours)

    def test_failed_replace_keeps_previous_file(self):
        p = Problem(step=3)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "plan.csv"
            path.write_text("старый отчёт", encoding="utf-8")
            with patch.object(Path, "replace", side_effect=PermissionError), self.assertRaises(OSError):
                export_csv(path, p, solve(p), 0.1)
            self.assertEqual(path.read_text(encoding="utf-8"), "старый отчёт")
            self.assertEqual(list(path.parent.iterdir()), [path])
