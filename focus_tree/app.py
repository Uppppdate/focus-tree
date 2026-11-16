"""Tkinter user interface for Focus Tree phase 1."""

from __future__ import annotations

import logging
import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from focus_tree.storage import FocusStorage
from focus_tree.timer import FocusTimer


BACKGROUND = "#F4F3ED"
SURFACE = "#FFFFFF"
TEXT = "#26372B"
MUTED = "#788579"
GREEN = "#557B5E"
GREEN_HOVER = "#45684E"
BORDER = "#E4E7DE"


def data_directory() -> Path:
    """Return the per-user application data directory."""
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "FocusTree"


def format_duration(seconds: int) -> str:
    seconds = max(0, int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


class FocusTreeApp:
    """Application controller and minimal Tkinter window."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Focus Tree")
        self.root.geometry("560x620")
        self.root.minsize(460, 540)
        self.root.configure(bg=BACKGROUND)

        database_path = data_directory() / "focus_tree.sqlite3"
        self.storage = FocusStorage(database_path)
        saved_session = self.storage.get_open_session()

        self.session_id: int | None = None
        if saved_session is not None:
            self.session_id = int(saved_session["id"])
            self.timer = FocusTimer(int(saved_session["duration_seconds"]))
        else:
            self.timer = FocusTimer()

        self._status_override: str | None = None

        self._build_interface()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        if sys.platform == "darwin":
            self.root.createcommand("tk::mac::Quit", self.on_close)
        self._refresh_view()
        self._tick()
        self._schedule_checkpoint()

    def _build_interface(self) -> None:
        outer = tk.Frame(self.root, bg=BACKGROUND, padx=34, pady=28)
        outer.pack(fill="both", expand=True)

        header = tk.Frame(outer, bg=BACKGROUND)
        header.pack(fill="x")

        tk.Label(
            header,
            text="focus tree",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Helvetica", 19, "bold"),
        ).pack(side="left")
        tk.Label(
            header,
            text="FOCUS TIMER",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Helvetica", 9, "bold"),
        ).pack(side="right", pady=(7, 0))

        tk.Frame(outer, bg=BORDER, height=1).pack(fill="x", pady=(22, 0))

        intro = tk.Frame(outer, bg=BACKGROUND)
        intro.pack(fill="x", pady=(34, 0))
        tk.Label(
            intro,
            text="Время для важного.",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Helvetica", 22, "bold"),
        ).pack()
        tk.Label(
            intro,
            text="Сосредоточьтесь на одном деле за раз.",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Helvetica", 11),
        ).pack(pady=(8, 0))

        timer_card = tk.Frame(
            outer, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER
        )
        timer_card.pack(fill="both", expand=True, pady=(30, 0))

        tk.Label(
            timer_card,
            text="ТЕКУЩАЯ СЕССИЯ",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9, "bold"),
        ).pack(pady=(42, 12))

        self.timer_label = tk.Label(
            timer_card,
            text="00:00:00",
            bg=SURFACE,
            fg=TEXT,
            font=("Helvetica", 48, "bold"),
        )
        self.timer_label.pack()

        self.status_label = tk.Label(
            timer_card,
            text="Готовы начать?",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 11),
        )
        self.status_label.pack(pady=(12, 30))

        button_row = tk.Frame(timer_card, bg=SURFACE)
        button_row.pack(pady=(0, 34))

        self.start_button = tk.Button(
            button_row,
            text="Начать фокус",
            command=self.start_or_resume,
            bg=GREEN,
            fg="#FFFFFF",
            activebackground=GREEN_HOVER,
            activeforeground="#FFFFFF",
            disabledforeground="#E8EDE7",
            relief="flat",
            bd=0,
            padx=25,
            pady=12,
            font=("Helvetica", 11, "bold"),
            cursor="hand2",
        )
        self.start_button.pack(side="left", padx=6)

        self.pause_button = tk.Button(
            button_row,
            text="Пауза",
            command=self.pause,
            bg="#EEF0E9",
            fg=TEXT,
            activebackground="#E2E7DD",
            activeforeground=TEXT,
            disabledforeground="#A5ADA3",
            relief="flat",
            bd=0,
            padx=25,
            pady=12,
            font=("Helvetica", 11, "bold"),
            cursor="hand2",
        )
        self.pause_button.pack(side="left", padx=6)

        self.finish_button = tk.Button(
            timer_card,
            text="Завершить сессию",
            command=self.finish_session,
            bg=SURFACE,
            fg=MUTED,
            activebackground=SURFACE,
            activeforeground=TEXT,
            relief="flat",
            bd=0,
            padx=12,
            pady=5,
            font=("Helvetica", 10),
            cursor="hand2",
        )
        self.finish_button.pack()

        summary = tk.Frame(outer, bg=BACKGROUND)
        summary.pack(fill="x", pady=(24, 0))
        tk.Label(
            summary,
            text="ВСЕГО ЗАПИСАННОГО ФОКУСА",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Helvetica", 9, "bold"),
        ).pack()
        self.total_label = tk.Label(
            summary,
            text="00:00:00",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Helvetica", 18, "bold"),
        )
        self.total_label.pack(pady=(5, 0))

        tk.Label(
            outer,
            text="Прогресс сохраняется на этом Mac автоматически.",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Helvetica", 9),
        ).pack(pady=(20, 0))

    def start_or_resume(self) -> None:
        try:
            if self.session_id is None:
                self.session_id = self.storage.create_session()
                self.timer.reset()

            self.timer.start()
            self.storage.save_progress(
                self.session_id, self.timer.elapsed_seconds(), "active"
            )
            self._status_override = None
            self._refresh_view()
        except Exception as exc:
            logging.exception("Could not start focus session")
            messagebox.showerror("Focus Tree", f"Не удалось запустить таймер:\n{exc}")

    def pause(self) -> None:
        if not self.timer.is_running or self.session_id is None:
            return
        try:
            elapsed = self.timer.pause()
            self.storage.save_progress(self.session_id, elapsed, "paused")
            self._status_override = None
            self._refresh_view()
        except Exception as exc:
            logging.exception("Could not pause focus session")
            messagebox.showerror("Focus Tree", f"Не удалось сохранить паузу:\n{exc}")

    def finish_session(self) -> None:
        if self.session_id is None:
            return
        try:
            elapsed = self.timer.pause()
            if elapsed > 0:
                self.storage.complete_session(self.session_id, elapsed)
            else:
                self.storage.discard_empty_session(self.session_id)
            self.session_id = None
            self.timer.reset()
            self._status_override = "Сессия завершена. Хорошая работа!"
            self._refresh_view()
        except Exception as exc:
            logging.exception("Could not finish focus session")
            messagebox.showerror("Focus Tree", f"Не удалось завершить сессию:\n{exc}")

    def _refresh_view(self) -> None:
        elapsed = self.timer.elapsed_seconds()
        self.timer_label.configure(text=format_duration(elapsed))

        if self._status_override:
            status = self._status_override
        elif self.timer.is_running:
            status = "Фокус продолжается. Вы справляетесь."
        elif self.session_id is not None and elapsed > 0:
            status = "Сессия на паузе. Можно продолжить в любой момент."
        else:
            status = "Готовы начать?"
        self.status_label.configure(text=status)

        self.start_button.configure(
            text="Продолжить" if self.session_id is not None else "Начать фокус",
            state="disabled" if self.timer.is_running else "normal",
        )
        self.pause_button.configure(
            state="normal" if self.timer.is_running else "disabled"
        )
        self.finish_button.configure(
            state="normal" if self.session_id is not None else "disabled"
        )

        completed = self.storage.completed_focus_seconds()
        total = completed + (elapsed if self.session_id is not None else 0)
        self.total_label.configure(text=format_duration(total))

    def _tick(self) -> None:
        self._refresh_view()
        self.root.after(250, self._tick)

    def _schedule_checkpoint(self) -> None:
        self._checkpoint()
        self.root.after(5000, self._schedule_checkpoint)

    def _checkpoint(self) -> None:
        if self.timer.is_running and self.session_id is not None:
            try:
                self.storage.save_progress(
                    self.session_id, self.timer.elapsed_seconds(), "active"
                )
            except Exception:
                logging.exception("Automatic focus checkpoint failed")
                self._status_override = (
                    "Не удалось сохранить прогресс. Проверьте место на диске."
                )

    def on_close(self) -> None:
        """Persist the latest elapsed time and always close the database."""
        try:
            if self.session_id is not None:
                elapsed = self.timer.pause()
                self.storage.save_progress(self.session_id, elapsed, "paused")
        except Exception:
            logging.exception("Could not save focus session while closing")
            messagebox.showerror(
                "Focus Tree",
                "Не удалось сохранить последнюю сессию. "
                "Ранее сохранённые данные останутся на месте.",
            )
        finally:
            self.storage.close()
            self.root.destroy()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    root = tk.Tk()
    FocusTreeApp(root)
    root.mainloop()
