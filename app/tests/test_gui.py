"""Интеграционная проверка настоящего окна и его кнопок при наличии дисплея."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from unittest.mock import patch


class WindowTest(unittest.TestCase):
    def test_window(self):
        try:
            import tkinter as tk
        except ImportError:
            self.skipTest("Tkinter не установлен.")
        try:
            root = tk.Tk()
        except tk.TclError as error:
            if "display" not in str(error).lower():
                raise
            self.skipTest("Нет графического дисплея.")

        self.addCleanup(root.destroy)
        root.withdraw()
        from app.src.gui import Planner

        with TemporaryDirectory() as folder, patch(
            "app.src.gui.LOG_PATH", Path(folder) / "test.log"
        ), patch("app.src.gui.messagebox.showerror") as dialog:
            window = Planner(root)
            window.variables["step"].set("0")
            window.run_button.invoke()
            dialog.assert_called_once()
            self.assertIsNone(window.result)
            window.reset()
            window.variables["mode"].set("G")
            window.run_button.invoke()
            deadline = monotonic() + 15
            while window.busy and monotonic() < deadline:
                root.update()
                sleep(0.01)
            self.assertFalse(window.busy)
            self.assertAlmostEqual(window.result.average, 74.4460, places=4)
            self.assertEqual(len(window.table.get_children()), 10)
            window.tabs.select(window.history)
            root.update()
            self.assertIn("Критерий G", window.log.get("1.0", "end"))
            window.tabs.select(window.form)
            window.variables["hours"].set("4")
            self.assertEqual(str(window.tabs.tab(window.output, "state")), "disabled")
