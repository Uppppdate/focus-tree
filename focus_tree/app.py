"""Tkinter user interface for Focus Tree phases 1 and 2."""

from __future__ import annotations

import logging
import math
import os
import random
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from focus_tree.storage import FocusStorage
from focus_tree.timer import FocusTimer


BACKGROUND = "#F3F4ED"
SURFACE = "#FFFFFF"
TEXT = "#263B2D"
MUTED = "#788579"
GREEN = "#557B5E"
GREEN_HOVER = "#45684E"
BUTTON_TEXT = "#DDF0D7"
BORDER = "#E1E7DD"
BAR_BACKGROUND = "#E8EEE5"
BAR_FILL = "#78A783"

QUOTES = (
    (
        "Потерянное время никогда не вернёшь.",
        "Бенджамин Франклин",
    ),
    (
        "Не потому у нас мало времени, что мы его мало имеем, "
        "а потому что мы много теряем.",
        "Сенека",
    ),
    (
        "Знать недостаточно, нужно применять. Желать недостаточно, нужно делать.",
        "Иоганн Вольфганг фон Гёте",
    ),
    (
        "Недостаточно быть занятым; муравьи тоже заняты. "
        "Вопрос в том, чем именно мы заняты.",
        "Генри Дэвид Торо",
    ),
    (
        "Великие дела совершаются не силой, а настойчивостью.",
        "Сэмюэл Джонсон",
    ),
)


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


def format_short_duration(seconds: int) -> str:
    seconds = max(0, int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes = remainder // 60
    if hours and minutes:
        return f"{hours} ч {minutes} мин"
    if hours:
        return f"{hours} ч"
    return f"{minutes} мин"


class FocusTreeApp:
    """Application controller and minimal responsive Tkinter window."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Focus Tree")
        self.root.geometry("620x790")
        # Enforce a practical minimum so that the complete layout stays visible.
        self.root.minsize(540, 730)
        self.root.resizable(True, True)
        self.root.configure(bg=BACKGROUND)

        database_path = data_directory() / "focus_tree.sqlite3"
        self.storage = FocusStorage(database_path)
        saved_session = self.storage.get_open_session()

        self.session_id: int | None = None
        self.session_saved_seconds = 0
        if saved_session is not None:
            self.session_id = int(saved_session["id"])
            self.session_saved_seconds = int(saved_session["duration_seconds"])
            self.timer = FocusTimer(self.session_saved_seconds)
        else:
            self.timer = FocusTimer()

        self.daily_goal_var = tk.StringVar(
            value=str(self.storage.daily_goal_seconds() // 60)
        )
        self._status_override: str | None = None
        self._quote = self._next_quote()

        self._build_interface()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        if sys.platform == "darwin":
            self.root.createcommand("tk::mac::Quit", self.on_close)

        self.root.bind("<Configure>", self._on_window_resize)
        self._refresh_view()
        self._tick()
        self._schedule_checkpoint()

    def _next_quote(self) -> tuple[str, str]:
        previous = self.storage.get_setting("last_quote_index", "")
        choices = [index for index in range(len(QUOTES)) if str(index) != previous]
        selected = random.choice(choices or list(range(len(QUOTES))))
        self.storage.set_setting("last_quote_index", str(selected))
        return QUOTES[selected]

    @staticmethod
    def _rounded_points(x1: int, y1: int, x2: int, y2: int, radius: int) -> list[int]:
        """Build a smoothed polygon approximating a rounded rectangle."""
        radius = max(4, min(radius, (x2 - x1) // 2, (y2 - y1) // 2))
        points: list[int] = []
        corners = (
            (x2 - radius, y1 + radius, -90, 0),
            (x2 - radius, y2 - radius, 0, 90),
            (x1 + radius, y2 - radius, 90, 180),
            (x1 + radius, y1 + radius, 180, 270),
        )
        for cx, cy, start_angle, end_angle in corners:
            for step in range(7):
                angle = (start_angle + (end_angle - start_angle) * step / 6)
                points.extend(
                    (
                        int(cx + radius * math.cos(math.radians(angle))),
                        int(cy + radius * math.sin(math.radians(angle))),
                    )
                )
        return points

    def _build_interface(self) -> None:
        outer = tk.Frame(self.root, bg=BACKGROUND, padx=24, pady=18)
        outer.pack(fill="both", expand=True)

        self.title_label = tk.Label(
            outer,
            text="focus tree",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Helvetica", 23, "bold"),
            anchor="center",
        )
        self.title_label.pack(fill="x", pady=(0, 14))

        quote_frame = tk.Frame(outer, bg=BACKGROUND)
        quote_frame.pack(fill="x", pady=(0, 16))
        quote_text, quote_author = self._quote
        self.quote_label = tk.Label(
            quote_frame,
            text=f"“{quote_text}”",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Helvetica", 12, "italic"),
            justify="center",
            wraplength=520,
        )
        self.quote_label.pack(fill="x")
        tk.Label(
            quote_frame,
            text=f"— {quote_author}",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Helvetica", 10),
        ).pack(pady=(5, 0))

        # The rounded card is drawn on a Canvas. Its inner frame is inset so
        # its rectangular background never covers the rounded outer corners.
        self.card_canvas = tk.Canvas(
            outer,
            height=500,
            bg=BACKGROUND,
            highlightthickness=0,
            bd=0,
        )
        self.card_canvas.pack(fill="both", expand=True)
        self.card_content = tk.Frame(self.card_canvas, bg=SURFACE, padx=20, pady=18)
        self.card_window = self.card_canvas.create_window(
            16, 16, anchor="nw", window=self.card_content
        )
        self.card_canvas.bind("<Configure>", self._draw_card)

        self._build_goal_section()
        tk.Frame(self.card_content, bg=BORDER, height=1).pack(
            fill="x", pady=(18, 18)
        )
        self._build_timer_section()
        self.root.after_idle(self._update_card_height)

    def _build_goal_section(self) -> None:
        goal_header = tk.Frame(self.card_content, bg=SURFACE)
        goal_header.pack(fill="x")

        tk.Label(
            goal_header,
            text="ЦЕЛЬ НА СЕГОДНЯ",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9, "bold"),
        ).pack(side="left")

        self.goal_percent_label = tk.Label(
            goal_header,
            text="0%",
            bg=SURFACE,
            fg=GREEN,
            font=("Helvetica", 15, "bold"),
        )
        self.goal_percent_label.pack(side="right")

        self.goal_bar = tk.Canvas(
            self.card_content,
            height=12,
            bg=SURFACE,
            highlightthickness=0,
            bd=0,
        )
        self.goal_bar.pack(fill="x", pady=(10, 9))
        self.goal_bar.bind("<Configure>", self._draw_goal_progress)

        goal_controls = tk.Frame(self.card_content, bg=SURFACE)
        goal_controls.pack(fill="x")

        self.today_focus_label = tk.Label(
            goal_controls,
            text="Сегодня: 0 мин",
            bg=SURFACE,
            fg=TEXT,
            font=("Helvetica", 10),
        )
        self.today_focus_label.pack(side="left")

        goal_editor = tk.Frame(goal_controls, bg=SURFACE)
        goal_editor.pack(side="right")
        tk.Label(
            goal_editor,
            text="Цель, мин",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9),
        ).pack(side="left", padx=(0, 6))

        self.goal_spinbox = tk.Spinbox(
            goal_editor,
            from_=30,
            to=1440,
            increment=30,
            width=5,
            textvariable=self.daily_goal_var,
            justify="center",
            relief="solid",
            bd=1,
            highlightthickness=0,
            bg="#F8FAF6",
            fg=TEXT,
            buttonbackground="#E7EEE4",
            font=("Helvetica", 10),
        )
        self.goal_spinbox.pack(side="left")

        self.goal_save_button = self._make_button(
            goal_editor, "Сохранить", self.save_daily_goal, compact=True
        )
        self.goal_save_button.pack(side="left", padx=(7, 0))

    def _build_timer_section(self) -> None:
        tk.Label(
            self.card_content,
            text="ТЕКУЩАЯ СЕССИЯ",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9, "bold"),
        ).pack(pady=(0, 10))

        self.timer_label = tk.Label(
            self.card_content,
            text="00:00:00",
            bg=SURFACE,
            fg=TEXT,
            font=("Helvetica", 48, "bold"),
        )
        self.timer_label.pack()

        self.status_label = tk.Label(
            self.card_content,
            text="Готовы начать?",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 11),
            wraplength=460,
            justify="center",
        )
        self.status_label.pack(pady=(8, 18))

        button_row = tk.Frame(self.card_content, bg=SURFACE)
        button_row.pack()

        self.start_button = self._make_button(
            button_row, "Начать фокус", self.start_or_resume
        )
        self.start_button.pack(side="left", padx=5)

        self.pause_button = self._make_button(
            button_row, "Пауза", self.pause, background="#6F9276"
        )
        self.pause_button.pack(side="left", padx=5)

        self.finish_button = self._make_button(
            self.card_content,
            "Завершить сессию",
            self.finish_session,
            background="#78977D",
            compact=True,
        )
        self.finish_button.pack(pady=(10, 14))

        tk.Label(
            self.card_content,
            text="ВСЕГО ЗАПИСАННОГО ФОКУСА",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9, "bold"),
        ).pack()
        self.total_label = tk.Label(
            self.card_content,
            text="00:00:00",
            bg=SURFACE,
            fg=TEXT,
            font=("Helvetica", 18, "bold"),
        )
        self.total_label.pack(pady=(4, 0))

    def _make_button(
        self,
        parent: tk.Widget,
        text: str,
        command,
        background: str = GREEN,
        compact: bool = False,
    ) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=background,
            fg=BUTTON_TEXT,
            activebackground=GREEN_HOVER,
            activeforeground=BUTTON_TEXT,
            disabledforeground="#BFD8BE",
            relief="flat",
            bd=0,
            padx=16 if compact else 22,
            pady=8 if compact else 11,
            font=("Helvetica", 10 if compact else 11, "bold"),
            cursor="hand2",
            highlightthickness=0,
        )

    def _draw_card(self, event: tk.Event) -> None:
        width = max(1, int(event.width))
        height = max(1, int(event.height))
        self.card_canvas.delete("card_background")
        points = self._rounded_points(1, 1, width - 1, height - 1, 22)
        self.card_canvas.create_polygon(
            points,
            smooth=True,
            splinesteps=24,
            fill=SURFACE,
            outline=BORDER,
            width=1,
            tags="card_background",
        )
        self.card_canvas.tag_lower("card_background")
        self.card_canvas.itemconfigure(
            self.card_window, width=max(1, width - 32)
        )

    def _update_card_height(self) -> None:
        self.card_content.update_idletasks()
        requested_height = self.card_content.winfo_reqheight() + 34
        self.card_canvas.configure(height=requested_height)

    def _on_window_resize(self, event: tk.Event) -> None:
        if event.widget is self.root and hasattr(self, "quote_label"):
            self.quote_label.configure(wraplength=max(300, event.width - 80))
            if hasattr(self, "status_label"):
                self.status_label.configure(wraplength=max(300, event.width - 120))

    def save_daily_goal(self) -> None:
        try:
            minutes = int(self.daily_goal_var.get().strip())
            if minutes < 30 or minutes > 1440 or minutes % 30 != 0:
                raise ValueError("Выберите от 30 до 1440 минут с шагом 30 минут.")
            self.storage.set_daily_goal_seconds(minutes * 60)
            self._status_override = "Цель на день сохранена."
            self._refresh_view()
        except ValueError as exc:
            messagebox.showwarning(
                "Цель на день",
                str(exc) or "Введите число минут от 30 до 1440 с шагом 30.",
            )

    def start_or_resume(self) -> None:
        try:
            if self.session_id is None:
                self.session_id = self.storage.create_session()
                self.session_saved_seconds = 0
                self.timer.reset()

            self.timer.start()
            elapsed = self.timer.elapsed_seconds()
            self.storage.save_progress(self.session_id, elapsed, "active")
            self.session_saved_seconds = elapsed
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
            self.session_saved_seconds = elapsed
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
            self.session_saved_seconds = 0
            self.timer.reset()
            self._status_override = "Сессия завершена. Хорошая работа!"
            self._refresh_view()
        except Exception as exc:
            logging.exception("Could not finish focus session")
            messagebox.showerror("Focus Tree", f"Не удалось завершить сессию:\n{exc}")

    def _refresh_goal(self, elapsed: int) -> None:
        goal_seconds = self.storage.daily_goal_seconds()
        today_seconds = self.storage.daily_focus_seconds()
        if self.session_id is not None and self.timer.is_running:
            today_seconds += max(0, elapsed - self.session_saved_seconds)

        percent = int(today_seconds * 100 / goal_seconds) if goal_seconds else 0
        self.goal_percent_label.configure(text=f"{percent}%")
        self.today_focus_label.configure(
            text=f"Сегодня: {format_short_duration(today_seconds)}"
        )

        self._goal_fill_ratio = min(1.0, today_seconds / goal_seconds)
        self._draw_goal_progress()

    def _draw_goal_progress(self, _event: tk.Event | None = None) -> None:
        width = max(1, self.goal_bar.winfo_width())
        height = max(1, self.goal_bar.winfo_height())
        self.goal_bar.delete("progress")
        self.goal_bar.create_rectangle(
            0, 0, width, height, fill=BAR_BACKGROUND, outline="",
            tags="progress",
        )
        fill_width = width * getattr(self, "_goal_fill_ratio", 0.0)
        if fill_width > 0:
            self.goal_bar.create_rectangle(
                0, 0, fill_width, height, fill=BAR_FILL, outline="",
                tags="progress",
            )

    def _refresh_view(self) -> None:
        elapsed = self.timer.elapsed_seconds()
        self.timer_label.configure(text=format_duration(elapsed))
        self._refresh_goal(elapsed)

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
                elapsed = self.timer.elapsed_seconds()
                self.storage.save_progress(self.session_id, elapsed, "active")
                self.session_saved_seconds = elapsed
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
