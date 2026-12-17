"""Запуск настольного приложения из корня проекта командой python app/main.py."""

if __name__ == "__main__":
    try:
        import tkinter as tk
    except ImportError:
        raise SystemExit("В этой сборке Python нет Tkinter. См. app/README.md.") from None

    from src.gui import Planner

    try:
        root = tk.Tk()
    except tk.TclError as error:
        raise SystemExit(f"Не удалось открыть окно Tkinter. Проверьте графическую "
                         f"среду и установку Tk. Подробности: {error}") from None

    Planner(root)
    root.mainloop()
