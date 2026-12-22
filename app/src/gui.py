"""Окно приложения. Работа с виджетами выполняется только в основном потоке."""

import tkinter as tk
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from time import perf_counter
from tkinter import filedialog, messagebox, ttk

from .bellman import Result, solve
from .export import export_csv
from .inputs import defaults, parse_form
from .journal import LOG_PATH, append_record, make_record
from .model import MODES, Problem
from .search import METHODS, WARN_PAIRS, check_workload

NAVY = "#17364b"
TEAL = "#087568"
MUTED = "#486377"
PAPER = "#f3f6f9"


def number(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


class Planner:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Подготовка к экзаменам")
        root.geometry(f"1020x{max(630, min(720, root.winfo_screenheight() - 95))}")
        root.minsize(850, 630)
        root.configure(bg=PAPER)
        self.style = ttk.Style(root)
        self.configure_styles()

        self.variables = {k: tk.StringVar(root, v) for k, v in defaults().items()}
        self.controls = []
        self.messages = Queue()
        self.status = tk.StringVar(root, "Введены данные варианта 8. Их можно изменить.")
        self.busy = False
        self.result = None
        self.problem = None
        self.elapsed = 0.0

        header = tk.Frame(root, bg=NAVY)
        header.pack(fill="x")
        tk.Label(header, text="План подготовки к экзаменам", font=("Arial", 16, "bold"),
                 fg="white", bg=NAVY).pack(side="left", padx=20, pady=11)
        tk.Label(header, text="Методы оптимизации  /  08", font=("Arial", 10),
                 fg="#c9e7ee", bg=NAVY).pack(side="right", padx=20)
        ttk.Label(root, textvariable=self.status, foreground=MUTED,
                  padding=(18, 7)).pack(side="bottom", fill="x")

        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True, padx=16, pady=(14, 0))
        self.form = ttk.Frame(self.tabs, padding=14)
        self.output = ttk.Frame(self.tabs, padding=14)
        self.history = ttk.Frame(self.tabs, padding=12)
        self.tabs.add(self.form, text="Параметры")
        self.tabs.add(self.output, text="Расписание", state="disabled")
        self.tabs.add(self.history, text="Журнал")
        self.build_form()
        self.build_output()
        self.build_history()
        self.tabs.bind("<<NotebookTabChanged>>", self.on_tab_change)
        for var in self.variables.values():
            var.trace_add("write", self.on_edit)

    def configure_styles(self):
        style = self.style
        style.theme_use("clam")
        style.configure(".", font=("Arial", 10), background=PAPER, foreground=NAVY)
        style.configure("TNotebook.Tab", padding=(16, 7))
        style.map("TNotebook.Tab", foreground=[("selected", TEAL)])
        style.configure("Title.TLabel", font=("Arial", 11, "bold"))
        style.configure("TEntry", fieldbackground="white", padding=5)
        style.configure("TButton", padding=(12, 6))
        style.configure("Primary.TButton", background=TEAL, foreground="white",
                        font=("Arial", 10, "bold"), borderwidth=0, padding=(18, 8))
        style.map("Primary.TButton", background=[("disabled", MUTED),
                                                ("active", "#075c54")])
        style.configure("Treeview", background="white", fieldbackground="white",
                        rowheight=27, borderwidth=0)
        style.configure("Treeview.Heading", background="#dce7ee", padding=5,
                        font=("Arial", 10, "bold"))
        style.configure("Score.Horizontal.TProgressbar", background=TEAL,
                        troughcolor="#d9e5e9", borderwidth=0)

    def entry(self, parent, key, row, column, width=10):
        widget = ttk.Entry(parent, textvariable=self.variables[key], width=width)
        widget.grid(row=row, column=column, sticky="ew", padx=4, pady=3)
        self.controls.append(widget)
        return widget

    def build_form(self):
        # Панель действий остаётся доступной при изменении размера окна.
        actions = ttk.Frame(self.form)
        actions.pack(side="bottom", fill="x", pady=(8, 0))
        self.run_button = ttk.Button(actions, text="Рассчитать", style="Primary.TButton",
                                     command=self.calculate)
        self.run_button.pack(side="right")
        reset = ttk.Button(actions, text="Вернуть пример", command=self.reset)
        reset.pack(side="left")
        self.controls.extend([self.run_button, reset])

        subjects = ttk.Frame(self.form)
        subjects.pack(fill="x")
        subjects.columnconfigure(0, weight=1)
        for col, title in enumerate(("Предмет", "День экзамена", "Начальный балл", "Темп, % в час")):
            ttk.Label(subjects, text=title, style="Title.TLabel").grid(
                row=0, column=col, sticky="w", padx=4, pady=(0, 4))
        for i in range(3):
            for j, key in enumerate(("name", "day", "score", "rate")):
                self.entry(subjects, f"{key}{i}", i+1, j, 28 if j == 0 else 13)

        settings = ttk.Frame(self.form)
        settings.pack(fill="x", pady=(6, 0))
        for i, (key, title) in enumerate((("hours", "Часов в день"),
                                          ("step", "Шаг сетки, ч"),
                                          ("epsilon", "Точность, балл"))):
            settings.columnconfigure(i, weight=1, uniform="settings")
            ttk.Label(settings, text=title, style="Title.TLabel").grid(
                row=0, column=i, sticky="w", padx=4)
            widget = self.entry(settings, key, 1, i)
            if key == "epsilon":
                self.epsilon_entry = widget

        scenarios = ttk.Frame(self.form)
        scenarios.pack(fill="x", pady=(6, 4))
        for col, (key, title, labels) in enumerate((
            ("ticket", "Вероятности билетов, %", ("Лёгкий", "Обычный", "Сложный")),
            ("health", "Вероятности самочувствия, %", ("Плохое", "Нормальное", "Хорошее")),
        )):
            scenarios.columnconfigure(col, weight=1, uniform="probabilities")
            panel = ttk.Frame(scenarios)
            panel.grid(row=0, column=col, sticky="ew", padx=(0, 10) if col == 0 else (10, 0))
            ttk.Label(panel, text=title, style="Title.TLabel").grid(
                row=0, column=0, columnspan=3, sticky="w", padx=4, pady=(0, 5))
            for j, caption in enumerate(labels):
                panel.columnconfigure(j, weight=1, uniform="inputs")
                ttk.Label(panel, text=caption).grid(row=1, column=j, sticky="w", padx=4)
                self.entry(panel, f"{key}{j}", 2, j, 8)
        ttk.Label(self.form, text="В каждой группе сумма вероятностей должна равняться 100 %.",
                  foreground=MUTED).pack(anchor="w", padx=4)
        ttk.Separator(self.form).pack(fill="x", pady=6)
        choices = ttk.Frame(self.form)
        choices.pack(fill="x")
        titles = {key: option.title for key, option in METHODS.items()}
        for row, (field, label, options) in enumerate((
                ("mode", "Критерий", MODES), ("method", "Поиск во 2-м периоде", titles))):
            ttk.Label(choices, text=label, style="Title.TLabel").grid(
                row=row, column=0, sticky="w", padx=4, pady=2)
            for col, (code, title) in enumerate(options.items(), start=1):
                radio = ttk.Radiobutton(choices, variable=self.variables[field],
                                        value=code, text=title)
                radio.grid(row=row, column=col, sticky="w", padx=12)
                self.controls.append(radio)

    def build_output(self):
        self.summary = ttk.Label(self.output, font=("Arial", 15, "bold"), foreground=TEAL)
        self.summary.pack(anchor="w")
        self.forecast = ttk.Frame(self.output)
        self.forecast.pack(fill="x", pady=(10, 14))
        self.forecast.columnconfigure(0, weight=1)
        self.rows = []
        for i in range(3):
            name = ttk.Label(self.forecast, width=16)
            name.grid(row=i, column=0, sticky="ew", pady=3)
            bar = ttk.Progressbar(self.forecast, maximum=100, length=190,
                                  style="Score.Horizontal.TProgressbar")
            bar.grid(row=i, column=1, padx=14)
            score = ttk.Label(self.forecast, width=9, anchor="e", style="Title.TLabel")
            score.grid(row=i, column=2)
            self.rows.append((name, bar, score))

        self.caption = ttk.Label(self.output, style="Title.TLabel")
        self.caption.pack(anchor="w", pady=(0, 6))
        footer = ttk.Frame(self.output)
        footer.pack(side="bottom", fill="x", pady=(10, 0))
        ttk.Label(footer, text="Дни экзаменов выделены цветом.",
                  foreground=MUTED).pack(side="left")
        self.export_button = ttk.Button(footer, text="Экспорт в CSV", style="Primary.TButton",
                                        command=self.export, state="disabled")
        self.export_button.pack(side="right", padx=(8, 0))
        ttk.Button(footer, text="Изменить параметры",
                   command=lambda: self.tabs.select(self.form)).pack(side="right")

        table = ttk.Frame(self.output)
        table.pack(fill="both", expand=True)
        columns = ("day", "first", "second", "third", "total")
        self.table = ttk.Treeview(table, columns=columns, show="headings", height=8)
        for key, title in zip(columns, ("День", "Предмет 1", "Предмет 2", "Предмет 3", "Всего")):
            self.table.heading(key, text=title)
            self.table.column(key, anchor="center", width=110, minwidth=65)
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)
        self.table.tag_configure("even", background="#edf4f8")
        self.table.tag_configure("exam", background="#d5efe7")

    def build_history(self):
        ttk.Label(self.history, text="История расчётов", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self.history, text=str(LOG_PATH), foreground=MUTED).pack(
            anchor="w", pady=(3, 8))
        self.log = tk.Text(self.history, wrap="word", width=40, height=10, padx=12,
                           pady=10, relief="flat", fg=NAVY, bg="white", state="disabled")
        scroll = ttk.Scrollbar(self.history, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log.pack(fill="both", expand=True)

    def on_tab_change(self, event=None):
        if self.tabs.select() != str(self.history):
            return
        try:
            text = LOG_PATH.read_text(encoding="utf-8")
        except FileNotFoundError:
            text = "Журнал пока пуст. Выполните расчёт на вкладке «Параметры»."
        except (OSError, UnicodeError) as error:
            text = f"Не удалось прочитать журнал. {error}"
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.insert("1.0", text)
        self.log.see("end")
        self.log.configure(state="disabled")

    def update_tolerance(self):
        method = METHODS.get(self.variables["method"].get())
        enabled = method and method.uses_epsilon and not self.busy
        self.epsilon_entry.state(["!disabled" if enabled else "disabled"])

    def on_edit(self, *_):
        self.update_tolerance()
        self.result = None
        self.problem = None
        self.export_button.state(["disabled"])
        self.tabs.tab(self.output, state="disabled")
        self.status.set("Параметры изменены. Нажмите «Рассчитать».")

    def reset(self):
        for key, value in defaults().items():
            self.variables[key].set(value)
        self.status.set("Восстановлены данные варианта 8.")

    def set_busy(self, busy):
        self.busy = busy
        for control in self.controls:
            control.state(["disabled" if busy else "!disabled"])
        self.update_tolerance()
        self.export_button.state(["disabled" if busy or self.result is None else "!disabled"])
        self.run_button.configure(text="Идёт расчёт…" if busy else "Рассчитать")

    def calculate(self):
        if self.busy:
            return
        fields = {key: var.get() for key, var in self.variables.items()}
        mode = fields["mode"]
        method = fields["method"]
        try:
            problem = parse_form(fields)
            pairs = check_workload(problem, method)
        except ValueError as error:
            self.report_error(f"Ошибка ввода. {error}", mode)
            return
        if pairs > WARN_PAIRS and not messagebox.askyesno(
                "Большой объём вычислений", f"Нужно проверить {pairs} пар. "
                "Расчёт может занять много времени. Продолжить?", parent=self.root):
            self.status.set("Расчёт отменён. Для сокращения числа пар увеличьте шаг сетки.")
            return
        self.set_busy(True)
        self.status.set("Выполняется поиск лучшего расписания…")
        Thread(target=self.worker, args=(problem, mode, method), daemon=True).start()
        self.root.after(50, self.finish)

    def worker(self, problem: Problem, mode: str, method: str):
        start = perf_counter()
        try:
            answer = solve(problem, mode, method)
        except Exception as error:
            # Передаём ошибку в поток окна, чтобы вернуть доступ к форме.
            answer = error
        self.messages.put((problem, mode, answer, perf_counter() - start))

    def finish(self):
        try:
            problem, mode, answer, elapsed = self.messages.get_nowait()
        except Empty:
            self.root.after(50, self.finish)
            return
        self.set_busy(False)
        if isinstance(answer, Exception):
            self.report_error(f"Ошибка расчёта. {answer}", mode)
            return
        self.result = answer
        self.problem = problem
        self.elapsed = elapsed
        self.export_button.state(["!disabled"])
        self.show_result(problem, answer)
        self.status.set(f"Проверено пар — {answer.pairs}. "
                        f"{METHODS[answer.method].counter} — {answer.iterations}. "
                        f"Время — {number(elapsed, 3)} с. Ограничения О1–О3 выполнены.")
        self.save_log(make_record(problem, answer, elapsed))

    def export(self):
        if self.busy or self.result is None or self.problem is None:
            return
        filename = filedialog.asksaveasfilename(
            parent=self.root, title="Сохранить расписание", defaultextension=".csv",
            filetypes=[("Таблица CSV", "*.csv")],
            initialfile=f"plan_{self.result.mode}_{self.result.method}.csv")
        if not filename:
            return
        try:
            export_csv(Path(filename), self.problem, self.result, self.elapsed)
        except (OSError, UnicodeError) as error:
            messagebox.showerror("Не удалось сохранить CSV",
                                 f"Проверьте доступ к файлу или выберите другую папку. {error}",
                                 parent=self.root)
            return
        self.status.set(f"Расписание сохранено в {filename}")

    def save_log(self, text):
        try:
            append_record(text, LOG_PATH)
        except OSError as error:
            messagebox.showwarning("Журнал", f"Запись не сохранена. {error}", parent=self.root)

    def report_error(self, text, mode):
        self.on_edit()
        self.status.set("Расчёт не выполнен. Проверьте параметры.")
        method = self.variables["method"].get()
        self.save_log(f"Режим {mode}. Метод {method}. {text}")
        messagebox.showerror("Расчёт не выполнен", text, parent=self.root)

    def show_result(self, problem: Problem, result: Result):
        self.caption.configure(text=f"Занятия по дням, ч   ·   Беллман + {METHODS[result.method].title}")
        self.summary.configure(text=f"{MODES[result.mode]} за три экзамена  "
                                    f"{number(result.average, 4)} / 100")
        for i, (name, bar, score) in enumerate(self.rows):
            name.configure(text=f"{i+1}. {problem.subjects[i].name}")
            bar.configure(value=result.scores[i])
            score.configure(text=number(result.scores[i]))
        exams = {s.exam_day for s in problem.subjects}
        previous = self.table.get_children()
        if previous:
            self.table.delete(*previous)
        for day, hours in enumerate(result.schedule, 1):
            tag = "exam" if day in exams else ("even" if day % 2 == 0 else "odd")
            values = [day, *(number(x, 4) for x in hours), number(sum(hours), 4)]
            self.table.insert("", "end", values=values, tags=(tag,))
        self.tabs.tab(self.output, state="normal")
        self.tabs.select(self.output)
