"""Tkinter interface for Focus Tree: calm focus timer and weekly insights."""

from __future__ import annotations

import logging
import math
import os
import random
import sys
import tkinter as tk
import tkinter.font as tkfont
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import messagebox

from focus_tree.storage import FocusStorage
from focus_tree.timer import FocusTimer


BACKGROUND = "#F2F5EE"
SURFACE = "#FFFFFF"
TEXT = "#2D4032"
MUTED = "#7D897B"
GREEN = "#557B5E"
GREEN_HOVER = "#47694F"
GREEN_SOFT = "#E4EDE1"
GREEN_MID = "#8EAD8F"
BORDER = "#E1E8DE"
BAR_BACKGROUND = "#EAF0E7"
BAR_FILL = "#7FA886"
BUTTON_TEXT = "#F0F5EC"

QUOTES = (
    ("Потерянное время никогда не вернёшь.", "Бенджамин Франклин"),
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
    ("Великие дела совершаются не силой, а настойчивостью.", "Сэмюэл Джонсон"),
)

MONTHS_RU = (
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
)
WEEKDAYS_SHORT = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")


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
    """Format a running session as HH:MM:SS."""
    seconds = max(0, int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def format_short_duration(seconds: int) -> str:
    """Format recorded focus naturally, omitting empty hour/minute units."""
    seconds = max(0, int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes = remainder // 60
    if hours and minutes:
        return f"{hours} ч {minutes} мин"
    if hours:
        return f"{hours} ч"
    return f"{minutes} мин"


def format_day(value: date) -> str:
    return value.strftime("%d.%m.%Y")


def format_streak(days: int) -> str:
    if days % 10 == 1 and days % 100 != 11:
        word = "день"
    elif 2 <= days % 10 <= 4 and not 12 <= days % 100 <= 14:
        word = "дня"
    else:
        word = "дней"
    return f"{days} {word}"


def rounded_points(x1: float, y1: float, x2: float, y2: float, radius: float) -> list[float]:
    """Create a smooth polygon for a rounded rectangle on a Tk canvas."""
    width, height = max(1.0, x2 - x1), max(1.0, y2 - y1)
    radius = max(1.0, min(radius, width / 2, height / 2))
    points: list[float] = []
    corners = (
        (x2 - radius, y1 + radius, -90, 0),
        (x2 - radius, y2 - radius, 0, 90),
        (x1 + radius, y2 - radius, 90, 180),
        (x1 + radius, y1 + radius, 180, 270),
    )
    for cx, cy, start, end in corners:
        for step in range(9):
            angle = math.radians(start + (end - start) * step / 8)
            points.extend((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


def draw_pill(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    fill: str,
    tags: str = "shape",
) -> None:
    if x2 <= x1 or y2 <= y1:
        return
    canvas.create_polygon(
        rounded_points(x1, y1, x2, y2, (y2 - y1) / 2),
        smooth=True,
        splinesteps=20,
        fill=fill,
        outline="",
        tags=tags,
    )


class RoundedButton(tk.Canvas):
    """A lightweight rounded button drawn on Canvas for a consistent style."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        command,
        *,
        width: int = 138,
        height: int = 40,
        fill: str = GREEN,
        hover_fill: str = GREEN_HOVER,
        foreground: str = BUTTON_TEXT,
        font: tuple = ("Helvetica", 11),
        outline: str = "",
    ) -> None:
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=parent.cget("bg"),
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.label = text
        self.command = command
        self.button_width = width
        self.button_height = height
        self.fill = fill
        self.hover_fill = hover_fill
        self.foreground = foreground
        self.font_spec = font
        self.outline = outline
        self.state = "normal"
        self.hovered = False
        self.bind("<Configure>", self._draw)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)
        self._draw()

    def _draw(self, _event: tk.Event | None = None) -> None:
        self.delete("button")
        width = max(2, self.winfo_width())
        height = max(2, self.winfo_height())
        color = self.fill if self.state == "normal" else GREEN_SOFT
        if self.state == "normal" and self.hovered:
            color = self.hover_fill
        fg = self.foreground if self.state == "normal" else MUTED
        self.create_polygon(
            rounded_points(1, 1, width - 1, height - 1, height / 2),
            smooth=True,
            splinesteps=20,
            fill=color,
            outline=self.outline or color,
            tags="button",
        )
        self.create_text(
            width / 2,
            height / 2,
            text=self.label,
            fill=fg,
            font=self.font_spec,
            tags="button",
        )
        self.configure(cursor="hand2" if self.state == "normal" else "arrow")

    def _on_enter(self, _event: tk.Event) -> None:
        self.hovered = True
        self._draw()

    def _on_leave(self, _event: tk.Event) -> None:
        self.hovered = False
        self._draw()

    def _on_click(self, _event: tk.Event) -> None:
        if self.state == "normal":
            self.command()

    def set_text(self, text: str) -> None:
        self.label = text
        self._draw()

    def set_state(self, state: str) -> None:
        self.state = "disabled" if state == "disabled" else "normal"
        self._draw()


class RoundedEntry(tk.Canvas):
    """A small entry with a rounded canvas background."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        width: int = 76,
        height: int = 36,
        value: str = "",
        justify: str = "center",
    ) -> None:
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=parent.cget("bg"),
            highlightthickness=0,
            bd=0,
        )
        self.entry = tk.Entry(
            self,
            relief="flat",
            bd=0,
            highlightthickness=0,
            bg="#F8FAF6",
            fg=TEXT,
            insertbackground=GREEN,
            font=("Helvetica", 11),
            justify=justify,
        )
        self.create_polygon(
            rounded_points(1, 1, width - 1, height - 1, height / 2),
            smooth=True,
            splinesteps=20,
            fill="#F8FAF6",
            outline=BORDER,
            width=1,
        )
        self.create_window(
            width / 2,
            height / 2,
            window=self.entry,
            width=width - 20,
            height=height - 12,
        )
        if value:
            self.entry.insert(0, value)

    def get(self) -> str:
        return self.entry.get()

    def set_value(self, value: str) -> None:
        self.entry.delete(0, "end")
        self.entry.insert(0, value)

    def focus_set(self) -> None:
        self.entry.focus_set()



class RoundedPanel(tk.Canvas):
    """Rounded container whose child frame is inset inside the painted surface."""

    def __init__(
        self,
        parent: tk.Widget,
        *,
        fill: str = SURFACE,
        height: int = 104,
        padding: int = 12,
    ) -> None:
        super().__init__(
            parent,
            height=height,
            bg=parent.cget("bg"),
            highlightthickness=0,
            bd=0,
        )
        self.fill = fill
        self.padding = padding
        self.content = tk.Frame(self, bg=fill, padx=padding, pady=padding)
        self.window = self.create_window(
            padding, padding, anchor="nw", window=self.content
        )
        self.bind("<Configure>", self._draw)

    def _draw(self, event: tk.Event) -> None:
        self.delete("panel_background")
        self.create_polygon(
            rounded_points(
                1, 1, max(2, event.width - 1), max(2, event.height - 1),
                min(18, event.height / 2),
            ),
            smooth=True,
            splinesteps=20,
            fill=self.fill,
            outline=BORDER,
            width=1,
            tags="panel_background",
        )
        self.tag_lower("panel_background")
        self.itemconfigure(
            self.window, width=max(1, event.width - 2 * self.padding)
        )


class FocusTreeApp:
    """Application controller and calm, nature-inspired Tkinter interface."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Focus Tree")
        self.root.geometry("520x700")
        self.root.minsize(380, 420)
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

        self.daily_goal_entry_value = str(self.storage.daily_goal_seconds() // 60)
        self._status_override: str | None = None
        self._quote = self._next_quote()
        self._goal_fill_ratio = 0.0
        self._shimmer_active = False
        self._stats_window: tk.Toplevel | None = None
        self._collection_window: tk.Toplevel | None = None
        self._displayed_date = date.today()

        self._build_interface()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        if sys.platform == "darwin":
            self.root.createcommand("tk::mac::Quit", self.on_close)
        self.root.bind("<Configure>", self._on_window_resize)

        self._refresh_view()
        self._tick()
        self._schedule_checkpoint()
        self.root.after(18000, self._schedule_subtle_animation)

    def _next_quote(self) -> tuple[str, str]:
        previous = self.storage.get_setting("last_quote_index", "")
        choices = [index for index in range(len(QUOTES)) if str(index) != previous]
        selected = random.choice(choices or list(range(len(QUOTES))))
        self.storage.set_setting("last_quote_index", str(selected))
        return QUOTES[selected]

    def _build_interface(self) -> None:
        outer = tk.Frame(self.root, bg=BACKGROUND, padx=12, pady=10)
        outer.pack(fill="both", expand=True)

        # Sticky header: statistics remain available even in a compact window.
        topbar = tk.Frame(outer, bg=BACKGROUND)
        topbar.pack(fill="x", pady=(0, 6))
        self.title_canvas = tk.Canvas(
            topbar, height=48, bg=BACKGROUND, highlightthickness=0, bd=0
        )
        self.title_canvas.pack(side="left", fill="x", expand=True)
        self.title_font = tkfont.Font(
            root=self.root, family="Helvetica", size=22, weight="bold"
        )
        self.title_canvas.bind("<Configure>", self._draw_title)
        self.statistics_button = RoundedButton(
            topbar,
            "Статистика",
            self.open_statistics,
            width=112,
            height=36,
            fill=GREEN_SOFT,
            hover_fill="#D7E4D3",
            foreground=TEXT,
            outline=BORDER,
            font=("Helvetica", 10),
        )
        self.statistics_button.pack(side="right", padx=(8, 0))

        # Scrollable main surface; the scrollbar is always visible.
        scroll_shell = tk.Frame(outer, bg=BACKGROUND)
        scroll_shell.pack(fill="both", expand=True)
        self.main_scrollbar = tk.Scrollbar(
            scroll_shell, orient="vertical", command=self.main_scroll_canvas_yview
        )
        self.main_scrollbar.pack(side="right", fill="y")
        self.main_scroll_canvas = tk.Canvas(
            scroll_shell,
            bg=BACKGROUND,
            highlightthickness=0,
            bd=0,
            yscrollcommand=self.main_scrollbar.set,
        )
        self.main_scroll_canvas.pack(side="left", fill="both", expand=True)
        self.main_content = tk.Frame(self.main_scroll_canvas, bg=BACKGROUND)
        self.main_content_window = self.main_scroll_canvas.create_window(
            0, 0, anchor="nw", window=self.main_content
        )
        self.main_content.bind("<Configure>", self._update_main_scrollregion)
        self.main_scroll_canvas.bind("<Configure>", self._resize_main_scroll_content)
        self.main_scroll_canvas.bind_all("<MouseWheel>", self._on_main_mousewheel)
        self.main_scroll_canvas.bind_all("<Button-4>", self._on_main_mousewheel)
        self.main_scroll_canvas.bind_all("<Button-5>", self._on_main_mousewheel)

        quote_text, quote_author = self._quote
        self.quote_label = tk.Label(
            self.main_content,
            text=f"«  {quote_text}  »",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Helvetica", 11, "italic"),
            justify="center",
            wraplength=500,
            padx=16,
        )
        self.quote_label.pack(fill="x", pady=(4, 0))
        tk.Label(
            self.main_content,
            text=f"— {quote_author}",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Helvetica", 9),
        ).pack(pady=(3, 10))

        self.card_canvas = tk.Canvas(
            self.main_content, height=650, bg=BACKGROUND,
            highlightthickness=0, bd=0
        )
        self.card_canvas.pack(fill="x")
        self.card_content = tk.Frame(
            self.card_canvas, bg=SURFACE, padx=16, pady=16
        )
        self.card_window = self.card_canvas.create_window(
            16, 16, anchor="nw", window=self.card_content
        )
        self.card_canvas.bind("<Configure>", self._draw_card)

        self.sections_container = tk.Frame(self.card_content, bg=SURFACE)
        self.sections_container.pack(fill="x", expand=True)
        self._section_order = self._load_section_order()
        self._section_frames: dict[str, tk.Frame] = {}
        self._section_handles: dict[str, tk.Label] = {}
        builders = {
            "goal": self._build_goal_section,
            "tree": self._build_tree_section,
            "timer": self._build_timer_section,
            "today": self._build_totals_section,
        }
        for name in self._section_order:
            self._create_reorderable_section(name, builders[name])
        self._update_card_height()
        self.root.after_idle(self._update_main_scrollregion)

    def main_scroll_canvas_yview(self, *args) -> None:
        self.main_scroll_canvas.yview(*args)

    def _update_main_scrollregion(self, _event: tk.Event | None = None) -> None:
        if hasattr(self, "main_scroll_canvas"):
            self.main_scroll_canvas.configure(
                scrollregion=self.main_scroll_canvas.bbox("all")
            )

    def _resize_main_scroll_content(self, event: tk.Event) -> None:
        self.main_scroll_canvas.itemconfigure(
            self.main_content_window, width=event.width
        )

    def _on_main_mousewheel(self, event: tk.Event) -> None:
        widget = event.widget
        is_main_area = False
        while widget is not None:
            if widget == self.main_scroll_canvas:
                is_main_area = True
                break
            widget = getattr(widget, "master", None)
        if not is_main_area:
            return
        if getattr(event, "num", None) == 4:
            delta = -1
        elif getattr(event, "num", None) == 5:
            delta = 1
        else:
            delta = -1 if event.delta > 0 else 1
        self.main_scroll_canvas.yview_scroll(delta, "units")

    def _load_section_order(self) -> list[str]:
        default_order = ["goal", "tree", "timer", "today"]
        saved = self.storage.get_setting("main_section_order", "")
        try:
            order = [item for item in saved.split(",") if item]
        except AttributeError:
            order = []
        if len(order) != len(default_order) or set(order) != set(default_order):
            return default_order
        return order

    def _create_reorderable_section(self, name: str, builder) -> None:
        section = tk.Frame(self.sections_container, bg=SURFACE)
        self._section_frames[name] = section
        section.pack(fill="x")

        grip_row = tk.Frame(section, bg=SURFACE, height=15)
        grip_row.pack(fill="x")
        grip = tk.Label(
            grip_row,
            text="↕  Переместить",
            bg=SURFACE,
            fg="#A0AE9E",
            font=("Helvetica", 11, "bold"),
            cursor="fleur",
        )
        grip.pack(side="right", padx=(0, 2))
        grip.bind("<ButtonPress-1>", lambda event, key=name: self._begin_section_drag(key, event))
        grip.bind("<ButtonRelease-1>", lambda event, key=name: self._finish_section_drag(key, event))
        self._section_handles[name] = grip

        self._section_parent = section
        builder()
        tk.Frame(section, bg=BORDER, height=1).pack(fill="x", pady=(14, 12))

    def _begin_section_drag(self, name: str, _event: tk.Event) -> None:
        self._dragging_section = name
        self._section_handles[name].configure(fg=GREEN)
        return None

    def _finish_section_drag(self, name: str, _event: tk.Event) -> None:
        if getattr(self, "_dragging_section", None) != name:
            return
        self._section_handles[name].configure(fg="#A0AE9E")
        pointer_y = self.root.winfo_pointery()
        remaining = [key for key in self._section_order if key != name]
        insert_at = len(remaining)
        for index, key in enumerate(remaining):
            frame = self._section_frames[key]
            midpoint = frame.winfo_rooty() + max(1, frame.winfo_height()) / 2
            if pointer_y < midpoint:
                insert_at = index
                break
        remaining.insert(insert_at, name)
        self._section_order = remaining
        self.storage.set_setting("main_section_order", ",".join(remaining))
        for key in self._section_order:
            self._section_frames[key].pack_forget()
            self._section_frames[key].pack(fill="x")
        self._dragging_section = None
        self.root.after_idle(self._update_card_height)
        self.root.after_idle(self._update_main_scrollregion)
        return None

    def _draw_title(self, _event: tk.Event | None = None) -> None:
        self.title_canvas.delete("all")
        width = max(1, self.title_canvas.winfo_width())
        height = max(1, self.title_canvas.winfo_height())
        title_id = self.title_canvas.create_text(
            width / 2,
            height / 2 + 1,
            text="focus tree",
            fill=TEXT,
            font=self.title_font,
            anchor="center",
        )
        bbox = self.title_canvas.bbox(title_id)
        if not bbox:
            return
        x = width / 2 - self.title_font.measure("focus tree") / 2
        t_center = x + self.title_font.measure("focus ") + self.title_font.measure("t") * 0.55
        stem_top = bbox[1] + 2
        # A tiny sprout grows from the top of the letter "t".
        self.title_canvas.create_line(
            t_center, stem_top + 7, t_center + 1, stem_top - 3,
            fill=GREEN, width=1.8, capstyle="round",
        )
        self.title_canvas.create_line(
            t_center + 1, stem_top + 2, t_center - 5, stem_top - 3,
            fill=GREEN, width=1.4, capstyle="round",
        )
        self.title_canvas.create_line(
            t_center + 1, stem_top, t_center + 6, stem_top - 5,
            fill=GREEN, width=1.4, capstyle="round",
        )
        self.title_canvas.create_oval(
            t_center - 9, stem_top - 7, t_center - 3, stem_top - 1,
            fill=GREEN_MID, outline="",
        )
        self.title_canvas.create_oval(
            t_center + 4, stem_top - 9, t_center + 10, stem_top - 3,
            fill=GREEN_MID, outline="",
        )
        self.title_canvas.create_oval(
            t_center - 1, stem_top - 6, t_center + 4, stem_top - 1,
            fill=GREEN, outline="",
        )

    def _build_goal_section(self) -> None:
        parent = self._section_parent
        heading = tk.Frame(parent, bg=SURFACE)
        heading.pack(fill="x")
        self.goal_heading = heading
        self.goal_title_label = tk.Label(
            heading,
            text="ЦЕЛЬ НА СЕГОДНЯ",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9, "bold"),
        )
        self.goal_title_label.pack(side="left", anchor="center")

        goal_controls = tk.Frame(heading, bg=SURFACE)
        self.goal_controls = goal_controls
        goal_controls.pack(side="right", anchor="center")
        heading.bind("<Configure>", self._arrange_goal_header)
        today = date.today()
        self.date_label = tk.Label(
            goal_controls,
            text=format_day(today),
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9, "bold"),
        )
        self.date_label.pack(side="left", padx=(0, 9))
        self.daily_goal_entry = RoundedEntry(
            goal_controls, width=68, value=self.daily_goal_entry_value
        )
        self.daily_goal_entry.pack(side="left")
        tk.Label(
            goal_controls,
            text="мин",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9),
        ).pack(side="left", padx=(4, 8))
        self.save_goal_button = RoundedButton(
            goal_controls,
            "Сохранить",
            self.save_daily_goal,
            width=94,
            height=34,
            fill=GREEN_SOFT,
            hover_fill="#D7E4D3",
            foreground=TEXT,
            font=("Helvetica", 10),
            outline=BORDER,
        )
        self.save_goal_button.pack(side="left")

        self.goal_percent_label = tk.Label(
            parent,
            text="0%",
            bg=SURFACE,
            fg=GREEN,
            font=("Helvetica", 13, "bold"),
            anchor="e",
        )
        self.goal_percent_label.pack(fill="x", pady=(7, 0))

        self.goal_bar = tk.Canvas(
            parent, height=14, bg=SURFACE, highlightthickness=0, bd=0
        )
        self.goal_bar.pack(fill="x", pady=(7, 4))
        self.goal_bar.bind("<Configure>", self._draw_goal_progress)

    def _arrange_goal_header(self, event: tk.Event) -> None:
        if not hasattr(self, "goal_controls"):
            return
        mode = "stacked" if event.width < 520 else "inline"
        if getattr(self, "_goal_header_mode", None) == mode:
            return
        self._goal_header_mode = mode
        self.goal_title_label.pack_forget()
        self.goal_controls.pack_forget()
        if mode == "stacked":
            self.goal_title_label.pack(side="top", anchor="w")
            self.goal_controls.pack(side="top", anchor="w", pady=(6, 0))
        else:
            self.goal_title_label.pack(side="left", anchor="center")
            self.goal_controls.pack(side="right", anchor="center")

    def _arrange_timer_buttons(self, event: tk.Event) -> None:
        if not hasattr(self, "start_button"):
            return
        mode = "stacked" if event.width < 470 else "inline"
        if getattr(self, "_timer_button_mode", None) == mode:
            return
        self._timer_button_mode = mode
        buttons = (self.start_button, self.pause_button, self.finish_button)
        for button in buttons:
            button.pack_forget()
        if mode == "stacked":
            for button in buttons:
                button.pack(side="top", pady=4)
        else:
            for button in buttons:
                button.pack(side="left", padx=5)

    def _build_tree_section(self) -> None:
        parent = self._section_parent
        header = tk.Frame(parent, bg=SURFACE)
        header.pack(fill="x", pady=(0, 8))
        tk.Label(
            header,
            text="ТВОЁ ДЕРЕВО",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9, "bold"),
        ).pack(side="left")
        self.tree_stage_label = tk.Label(
            header,
            text="Росток",
            bg=SURFACE,
            fg=GREEN,
            font=("Helvetica", 10, "bold"),
        )
        self.tree_stage_label.pack(side="right")

        self.tree_canvas = tk.Canvas(
            parent,
            height=134,
            bg=SURFACE,
            highlightthickness=0,
            bd=0,
        )
        self.tree_canvas.pack(fill="x")
        self.tree_canvas.bind("<Configure>", self._draw_tree)

        self.tree_progress_bar = tk.Canvas(
            parent,
            height=9,
            bg=SURFACE,
            highlightthickness=0,
            bd=0,
        )
        self.tree_progress_bar.pack(fill="x", pady=(6, 5))
        self.tree_progress_label = tk.Label(
            parent,
            text="Рост дерева: 0 мин из 8 ч",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9),
        )
        self.tree_progress_label.pack()

        actions = tk.Frame(parent, bg=SURFACE)
        actions.pack(pady=(10, 0))
        self.collect_tree_button = RoundedButton(
            actions,
            "Забрать дерево",
            self.collect_tree,
            width=142,
            height=36,
            fill=GREEN,
            hover_fill=GREEN_HOVER,
            font=("Helvetica", 10),
        )
        self.collect_tree_button.pack(side="left", padx=5)
        self.collection_button = RoundedButton(
            actions,
            "Коллекция",
            self.open_tree_collection,
            width=112,
            height=36,
            fill=GREEN_SOFT,
            hover_fill="#D7E4D3",
            foreground=TEXT,
            font=("Helvetica", 10),
            outline=BORDER,
        )
        self.collection_button.pack(side="left", padx=5)
        self._tree_drawn_stage: str | None = None

    def _draw_tree(self, _event: tk.Event | None = None) -> None:
        if not hasattr(self, "tree_canvas"):
            return
        canvas = self.tree_canvas
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        canvas.create_polygon(
            rounded_points(1, 1, width - 1, height - 1, 16),
            smooth=True,
            splinesteps=18,
            fill="#F7FAF5",
            outline="#EDF2E9",
        )
        cx = width / 2
        ground = height - 16
        canvas.create_line(
            cx - 115, ground, cx + 115, ground,
            fill="#C7D8C4", width=2, capstyle="round"
        )
        stage = getattr(self, "_tree_display_stage", self.storage.tree_stage())
        if stage == "sprout":
            canvas.create_line(
                cx, ground - 2, cx + 1, ground - 38,
                fill="#7A6847", width=4, capstyle="round"
            )
            canvas.create_oval(
                cx - 24, ground - 48, cx - 1, ground - 31,
                fill="#8EAD8F", outline=""
            )
            canvas.create_oval(
                cx + 1, ground - 58, cx + 25, ground - 39,
                fill="#719978", outline=""
            )
            canvas.create_oval(
                cx - 4, ground - 39, cx + 5, ground - 30,
                fill="#557B5E", outline=""
            )
        elif stage == "young":
            canvas.create_polygon(
                cx - 5, ground, cx - 4, ground - 68,
                cx + 5, ground - 68, cx + 7, ground,
                fill="#866E4C", outline=""
            )
            canvas.create_line(
                cx, ground - 44, cx - 25, ground - 70,
                fill="#866E4C", width=5, capstyle="round"
            )
            canvas.create_line(
                cx + 1, ground - 48, cx + 26, ground - 75,
                fill="#866E4C", width=5, capstyle="round"
            )
            for dx, dy, radius, color in (
                (-32, -77, 25, "#8EAD8F"),
                (0, -94, 30, "#719978"),
                (31, -78, 25, "#9BB89A"),
                (-2, -66, 25, "#83A985"),
            ):
                canvas.create_oval(
                    cx + dx - radius, ground + dy - radius,
                    cx + dx + radius, ground + dy + radius,
                    fill=color, outline=""
                )
        else:
            canvas.create_polygon(
                cx - 9, ground, cx - 7, ground - 70,
                cx - 2, ground - 84, cx + 5, ground - 84,
                cx + 8, ground - 69, cx + 11, ground,
                fill="#806849", outline=""
            )
            canvas.create_line(
                cx, ground - 45, cx - 39, ground - 68,
                fill="#806849", width=8, capstyle="round"
            )
            canvas.create_line(
                cx + 2, ground - 50, cx + 40, ground - 73,
                fill="#806849", width=8, capstyle="round"
            )
            canvas.create_line(
                cx, ground - 64, cx - 21, ground - 88,
                fill="#806849", width=6, capstyle="round"
            )
            canvas.create_line(
                cx + 3, ground - 66, cx + 24, ground - 90,
                fill="#806849", width=6, capstyle="round"
            )
            for dx, dy, radius, color in (
                (-45, -58, 24, "#8EAD8F"),
                (-25, -81, 25, "#719978"),
                (0, -91, 27, "#82A883"),
                (28, -81, 26, "#9BB89A"),
                (48, -58, 23, "#789C79"),
                (-7, -62, 29, "#6F9675"),
                (24, -61, 27, "#88A984"),
            ):
                canvas.create_oval(
                    cx + dx - radius, ground + dy - radius,
                    cx + dx + radius, ground + dy + radius,
                    fill=color, outline=""
                )

    def _refresh_tree(self) -> None:
        growth = self.storage.tree_growth_seconds()
        if self.session_id is not None and self.timer.is_running:
            growth += max(0, self.timer.elapsed_seconds() - self.session_saved_seconds)
        growth = min(8 * 60 * 60, growth)
        stage = (
            "mature" if growth >= 8 * 60 * 60
            else "young" if growth >= 2 * 60 * 60
            else "sprout"
        )
        self._tree_display_stage = stage
        stage_names = {
            "sprout": "Росток",
            "young": "Молодое дерево",
            "mature": "Взрослое дерево",
        }
        self.tree_stage_label.configure(text=stage_names[stage])
        self.tree_progress_label.configure(
            text=f"Рост дерева: {format_short_duration(growth)} из 8 ч"
        )
        self._tree_fill_ratio = min(1.0, growth / (8 * 60 * 60))
        self._draw_tree_progress()
        if stage != self._tree_drawn_stage:
            self._tree_drawn_stage = stage
            self._draw_tree()
        self.collect_tree_button.set_state(
            "normal" if stage == "mature" else "disabled"
        )
        collection_text = f"Коллекция · {len(self.storage.tree_collection())}"
        if self.collection_button.label != collection_text:
            self.collection_button.set_text(collection_text)

    def _draw_tree_progress(self, _event: tk.Event | None = None) -> None:
        width = max(1, self.tree_progress_bar.winfo_width())
        height = max(1, self.tree_progress_bar.winfo_height())
        self.tree_progress_bar.delete("all")
        # Paint a rounded track, then keep the moving fill inset inside it.
        inset = 1
        draw_pill(
            self.tree_progress_bar,
            inset,
            inset,
            max(inset + 1, width - inset),
            max(inset + 1, height - inset),
            BAR_BACKGROUND,
        )
        ratio = max(0.0, min(1.0, getattr(self, "_tree_fill_ratio", 0.0)))
        inner_width = max(0.0, width - 2 * inset)
        progress_width = inner_width * ratio
        if progress_width <= 0:
            return

        inner_height = max(1.0, height - 2 * inset)
        # At the very beginning use a rounded dot instead of a flat hairline.
        progress_width = min(inner_width, max(inner_height, progress_width))
        right = inset + progress_width
        draw_pill(
            self.tree_progress_bar,
            inset,
            inset,
            right,
            height - inset,
            BAR_FILL,
            "tree_progress_fill",
        )

    def collect_tree(self) -> None:
        tree_id = self.storage.collect_mature_tree()
        if tree_id is None:
            return
        self._status_override = "Дерево добавлено в коллекцию!"
        self._refresh_view()
        if self._collection_window is not None and self._collection_window.winfo_exists():
            self._refresh_tree_collection()

    def open_tree_collection(self) -> None:
        if getattr(self, "_collection_window", None) is not None:
            if self._collection_window.winfo_exists():
                self._collection_window.lift()
                self._refresh_tree_collection()
                return

        window = tk.Toplevel(self.root)
        self._collection_window = window
        window.title("Focus Tree — коллекция")
        window.geometry("560x620")
        window.minsize(460, 440)
        window.configure(bg=BACKGROUND)
        window.protocol("WM_DELETE_WINDOW", lambda: self._close_tree_collection())

        outer = tk.Frame(window, bg=BACKGROUND, padx=22, pady=18)
        outer.pack(fill="both", expand=True)
        tk.Label(
            outer, text="Коллекция деревьев", bg=BACKGROUND, fg=TEXT,
            font=("Helvetica", 20, "bold"),
        ).pack(pady=(0, 5))
        self.collection_count_label = tk.Label(
            outer, text="", bg=BACKGROUND, fg=MUTED,
            font=("Helvetica", 10),
        )
        self.collection_count_label.pack(pady=(0, 12))

        list_shell = tk.Frame(outer, bg=BACKGROUND)
        list_shell.pack(fill="both", expand=True)
        self.collection_canvas = tk.Canvas(
            list_shell, bg=BACKGROUND, highlightthickness=0, bd=0
        )
        scrollbar = tk.Scrollbar(
            list_shell, orient="vertical", command=self.collection_canvas.yview
        )
        self.collection_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.collection_canvas.pack(side="left", fill="both", expand=True)
        self.collection_items_frame = tk.Frame(
            self.collection_canvas, bg=BACKGROUND
        )
        self.collection_window_id = self.collection_canvas.create_window(
            0, 0, anchor="nw", window=self.collection_items_frame
        )
        self.collection_items_frame.bind(
            "<Configure>",
            lambda _event: self.collection_canvas.configure(
                scrollregion=self.collection_canvas.bbox("all")
            ),
        )
        self.collection_canvas.bind(
            "<Configure>",
            lambda event: self.collection_canvas.itemconfigure(
                self.collection_window_id, width=event.width
            ),
        )
        self._refresh_tree_collection()

    def _refresh_tree_collection(self) -> None:
        if getattr(self, "_collection_window", None) is None:
            return
        if not self._collection_window.winfo_exists():
            return
        for child in self.collection_items_frame.winfo_children():
            child.destroy()
        items = self.storage.tree_collection()
        self.collection_count_label.configure(
            text=f"Собрано деревьев: {len(items)}"
        )
        if not items:
            tk.Label(
                self.collection_items_frame,
                text="Здесь пока пусто. Вырасти дерево за 8 часов фокуса.",
                bg=BACKGROUND,
                fg=MUTED,
                font=("Helvetica", 10),
                wraplength=390,
                justify="center",
            ).pack(fill="x", pady=28)
            return
        for item in items:
            collected_at = datetime.fromisoformat(str(item["collected_at"]))
            card = RoundedPanel(
                self.collection_items_frame, fill=GREEN_SOFT, height=76, padding=11
            )
            card.pack(fill="x", pady=5)
            tk.Label(
                card.content,
                text=f"Дерево №{item['id']}",
                bg=GREEN_SOFT,
                fg=TEXT,
                font=("Helvetica", 11, "bold"),
            ).pack(anchor="w")
            tk.Label(
                card.content,
                text=f"Добавлено {collected_at.strftime('%d.%m.%Y')} · 8 ч фокуса",
                bg=GREEN_SOFT,
                fg=MUTED,
                font=("Helvetica", 9),
            ).pack(anchor="w", pady=(3, 0))

    def _close_tree_collection(self) -> None:
        if getattr(self, "_collection_window", None) is not None:
            self._collection_window.destroy()
        self._collection_window = None

    def _build_timer_section(self) -> None:
        parent = self._section_parent
        tk.Label(
            parent,
            text="ТЕКУЩАЯ СЕССИЯ",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9, "bold"),
        ).pack(pady=(0, 8))
        self.timer_label = tk.Label(
            parent,
            text="00:00:00",
            bg=SURFACE,
            fg=TEXT,
            font=("Helvetica", 46, "bold"),
        )
        self.timer_label.pack()
        self.status_label = tk.Label(
            parent,
            text="Готовы начать?",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 11),
            wraplength=510,
            justify="center",
        )
        self.status_label.pack(pady=(7, 17))

        buttons = tk.Frame(parent, bg=SURFACE)
        buttons.pack(fill="x")
        self.timer_buttons = buttons
        buttons.bind("<Configure>", self._arrange_timer_buttons)
        self.start_button = RoundedButton(
            buttons, "Начать фокус", self.start_or_resume, width=150, height=42
        )
        self.start_button.pack(side="left", padx=5)
        self.pause_button = RoundedButton(
            buttons,
            "Пауза",
            self.pause,
            width=104,
            height=42,
            fill="#78977D",
            hover_fill="#66866C",
        )
        self.pause_button.pack(side="left", padx=5)
        self.finish_button = RoundedButton(
            buttons,
            "Завершить",
            self.finish_session,
            width=126,
            height=42,
            fill=GREEN_SOFT,
            hover_fill="#D7E4D3",
            foreground=TEXT,
            outline=BORDER,
        )
        self.finish_button.pack(side="left", padx=5)

    def _build_totals_section(self) -> None:
        parent = self._section_parent
        today_frame = tk.Frame(parent, bg=SURFACE)
        today_frame.pack(fill="x")
        tk.Label(
            today_frame,
            text="ФОКУС ЗА СЕГОДНЯ",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9, "bold"),
        ).pack()
        self.today_focus_label = tk.Label(
            today_frame,
            text="0 мин",
            bg=SURFACE,
            fg=TEXT,
            font=("Helvetica", 20, "bold"),
        )
        self.today_focus_label.pack(pady=(5, 0))

    def _draw_card(self, event: tk.Event) -> None:
        width = max(1, int(event.width))
        height = max(1, int(event.height))
        self.card_canvas.delete("card_background")
        self.card_canvas.create_polygon(
            rounded_points(1, 1, width - 1, height - 1, 24),
            smooth=True,
            splinesteps=24,
            fill=SURFACE,
            outline=BORDER,
            width=1,
            tags="card_background",
        )
        self.card_canvas.tag_lower("card_background")
        self.card_canvas.itemconfigure(self.card_window, width=max(1, width - 32))

    def _update_card_height(self) -> None:
        self.card_content.update_idletasks()
        self.card_canvas.configure(height=self.card_content.winfo_reqheight() + 34)
        if hasattr(self, "main_scroll_canvas"):
            self.root.after_idle(self._update_main_scrollregion)

    def _on_window_resize(self, event: tk.Event) -> None:
        if event.widget is self.root and hasattr(self, "quote_label"):
            self.quote_label.configure(wraplength=max(220, event.width - 70))
            if hasattr(self, "status_label"):
                self.status_label.configure(wraplength=max(220, event.width - 90))

    def save_daily_goal(self) -> None:
        try:
            minutes = int(self.daily_goal_entry.get().strip())
            if minutes < 1 or minutes > 1440:
                raise ValueError("Введите цель от 1 до 1440 минут.")
            self.storage.set_daily_goal_seconds(minutes * 60)
            self.daily_goal_entry.entry.selection_clear()
            self.root.focus_set()
            self._status_override = "Цель на сегодня сохранена."
            self._refresh_view()
        except ValueError as exc:
            messagebox.showwarning("Цель на сегодня", str(exc))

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

    def clear_total_focus(self) -> None:
        confirmed = messagebox.askyesno(
            "Очистить общий фокус",
            "Удалить все записанные сессии и дневные итоги? "
            "Текущее дерево вернётся к ростку, коллекция сохранится. "
            "Настройки целей также сохранятся.",
            icon="warning",
            parent=self._stats_window if self._stats_window is not None else self.root,
        )
        if not confirmed:
            return
        try:
            self.storage.clear_all_focus_time()
            self.session_id = None
            self.session_saved_seconds = 0
            self.timer.reset()
            self._status_override = "Записанное время фокуса очищено."
            self._refresh_view()
            self._refresh_statistics()
        except Exception as exc:
            logging.exception("Could not clear focus history")
            messagebox.showerror("Focus Tree", f"Не удалось очистить историю:\n{exc}")

    def _today_seconds(self, elapsed: int) -> int:
        value = self.storage.daily_focus_seconds()
        if self.session_id is not None and self.timer.is_running:
            value += max(0, elapsed - self.session_saved_seconds)
        return value

    def _refresh_goal(self, elapsed: int) -> None:
        goal_seconds = self.storage.daily_goal_seconds()
        today_seconds = self._today_seconds(elapsed)
        percent = int(today_seconds * 100 / goal_seconds) if goal_seconds else 0
        self.goal_percent_label.configure(text=f"{percent}%")
        self._goal_fill_ratio = min(1.0, today_seconds / goal_seconds) if goal_seconds else 0
        self._draw_goal_progress()

    def _draw_goal_progress(self, _event: tk.Event | None = None) -> None:
        width = max(1, self.goal_bar.winfo_width())
        height = max(1, self.goal_bar.winfo_height())
        self.goal_bar.delete("progress")
        self.goal_bar.delete("shimmer")
        draw_pill(self.goal_bar, 0, 0, width, height, BAR_BACKGROUND, "progress")
        fill_width = width * getattr(self, "_goal_fill_ratio", 0.0)
        if fill_width > 0:
            draw_pill(
                self.goal_bar, 0, 0, max(min(height, fill_width), fill_width),
                height, BAR_FILL, "progress"
            )

    def _draw_shimmer(self, step: int) -> None:
        if not self.root.winfo_exists():
            return
        self._draw_goal_progress()
        width = max(1, self.goal_bar.winfo_width())
        height = max(1, self.goal_bar.winfo_height())
        fill_width = width * self._goal_fill_ratio
        if fill_width >= height * 1.5:
            segment_width = max(5, height * 0.75)
            travel = max(0.0, fill_width - segment_width)
            x = travel * step / 7
            draw_pill(
                self.goal_bar,
                x,
                2,
                min(fill_width, x + segment_width),
                height - 2,
                "#A9C3A6",
                "shimmer",
            )
        if step < 7:
            self.root.after(95, lambda: self._draw_shimmer(step + 1))
        else:
            self._shimmer_active = False
            self.root.after(16000, self._schedule_subtle_animation)

    def _schedule_subtle_animation(self) -> None:
        if not self.root.winfo_exists() or self._shimmer_active:
            return
        self._shimmer_active = True
        self._draw_shimmer(0)

    def _refresh_view(self) -> None:
        elapsed = self.timer.elapsed_seconds()
        self.timer_label.configure(text=format_duration(elapsed))
        current_date = date.today()
        self.date_label.configure(text=format_day(current_date))
        if current_date != self._displayed_date:
            self._displayed_date = current_date
            self.daily_goal_entry_value = str(self.storage.daily_goal_seconds() // 60)
            self.daily_goal_entry.set_value(self.daily_goal_entry_value)
        self._refresh_goal(elapsed)
        self._refresh_tree()

        if self._status_override:
            status = self._status_override
        elif self.timer.is_running:
            status = "Фокус продолжается. Вы справляетесь."
        elif self.session_id is not None and elapsed > 0:
            status = "Сессия на паузе. Можно продолжить в любой момент."
        else:
            status = "Готовы начать?"
        self.status_label.configure(text=status)

        self.start_button.set_text(
            "Продолжить" if self.session_id is not None else "Начать фокус"
        )
        self.start_button.set_state("disabled" if self.timer.is_running else "normal")
        self.pause_button.set_state("normal" if self.timer.is_running else "disabled")
        self.finish_button.set_state("normal" if self.session_id is not None else "disabled")

        live_delta = 0
        if self.session_id is not None and self.timer.is_running:
            live_delta = max(0, elapsed - self.session_saved_seconds)
        today_seconds = self.storage.daily_focus_seconds() + live_delta
        self.today_focus_label.configure(text=format_short_duration(today_seconds))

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

    def open_statistics(self) -> None:
        if self._stats_window is not None and self._stats_window.winfo_exists():
            self._stats_window.lift()
            self._refresh_statistics()
            return

        window = tk.Toplevel(self.root)
        self._stats_window = window
        window.title("Focus Tree — статистика")
        window.geometry("860x900")
        window.minsize(760, 820)
        window.configure(bg=BACKGROUND)
        self.stats_week_start = self.storage.week_start()
        window.protocol("WM_DELETE_WINDOW", self._close_statistics)

        outer = tk.Frame(window, bg=BACKGROUND, padx=22, pady=18)
        outer.pack(fill="both", expand=True)
        tk.Label(
            outer,
            text="Статистика",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Helvetica", 22, "bold"),
        ).pack(pady=(0, 10))

        week_nav = tk.Frame(outer, bg=BACKGROUND)
        week_nav.pack(fill="x", pady=(0, 12))
        self.previous_week_button = RoundedButton(
            week_nav, "‹", lambda: self._change_stats_week(-1),
            width=42, height=34, fill=GREEN_SOFT, hover_fill="#D7E4D3",
            foreground=TEXT, outline=BORDER, font=("Helvetica", 17),
        )
        self.previous_week_button.pack(side="left")
        self.stats_week_label = tk.Label(
            week_nav, text="", bg=BACKGROUND, fg=TEXT,
            font=("Helvetica", 11, "bold"),
        )
        self.stats_week_label.pack(side="left", expand=True)
        self.next_week_button = RoundedButton(
            week_nav, "›", lambda: self._change_stats_week(1),
            width=42, height=34, fill=GREEN_SOFT, hover_fill="#D7E4D3",
            foreground=TEXT, outline=BORDER, font=("Helvetica", 17),
        )
        self.next_week_button.pack(side="right")

        panel_shell = tk.Canvas(
            outer, height=700, bg=BACKGROUND, highlightthickness=0, bd=0
        )
        panel_shell.pack(fill="both", expand=True)
        panel = tk.Frame(panel_shell, bg=SURFACE, padx=18, pady=16)
        panel_window = panel_shell.create_window(
            14, 14, anchor="nw", window=panel
        )

        def draw_panel(event: tk.Event) -> None:
            panel_shell.delete("panel_background")
            panel_shell.create_polygon(
                rounded_points(1, 1, event.width - 1, event.height - 1, 22),
                smooth=True, splinesteps=22, fill=SURFACE, outline=BORDER,
                width=1, tags="panel_background",
            )
            panel_shell.tag_lower("panel_background")
            panel_shell.itemconfigure(panel_window, width=max(1, event.width - 28))

        panel_shell.bind("<Configure>", draw_panel)

        goal_row = tk.Frame(panel, bg=SURFACE)
        goal_row.pack(fill="x")
        tk.Label(
            goal_row, text="Цель на неделю, мин", bg=SURFACE, fg=MUTED,
            font=("Helvetica", 10),
        ).pack(side="left")
        self.weekly_goal_entry = RoundedEntry(
            goal_row, width=92, value=str(self.storage.weekly_goal_seconds() // 60)
        )
        self.weekly_goal_entry.pack(side="left", padx=(9, 8))
        self.save_weekly_goal_button = RoundedButton(
            goal_row, "Сохранить", self.save_weekly_goal, width=106, height=34,
            fill=GREEN_SOFT, hover_fill="#D7E4D3", foreground=TEXT,
            outline=BORDER, font=("Helvetica", 10),
        )
        self.save_weekly_goal_button.pack(side="left")

        summary = tk.Frame(panel, bg=SURFACE)
        summary.pack(fill="x", pady=(17, 12))
        streak_frame = RoundedPanel(summary, fill=GREEN_SOFT, height=116)
        streak_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
        weekly_frame = RoundedPanel(summary, fill="#F0F4ED", height=116)
        weekly_frame.pack(side="left", fill="both", expand=True, padx=5)
        lifetime_frame = RoundedPanel(summary, fill="#EAF1E8", height=116)
        lifetime_frame.pack(side="left", fill="both", expand=True, padx=(5, 0))

        tk.Label(
            streak_frame.content, text="ТЕКУЩАЯ СЕРИЯ",
            bg=GREEN_SOFT, fg=MUTED, font=("Helvetica", 8, "bold"),
        ).pack(anchor="w")
        self.streak_value_label = tk.Label(
            streak_frame.content, text="0 дней", bg=GREEN_SOFT, fg=TEXT,
            font=("Helvetica", 18, "bold"),
        )
        self.streak_value_label.pack(anchor="w", pady=(4, 0))

        tk.Label(
            weekly_frame.content, text="ФОКУС ЗА НЕДЕЛЮ",
            bg="#F0F4ED", fg=MUTED, font=("Helvetica", 8, "bold"),
        ).pack(anchor="w")
        self.weekly_total_label = tk.Label(
            weekly_frame.content, text="0 мин", bg="#F0F4ED", fg=TEXT,
            font=("Helvetica", 18, "bold"),
        )
        self.weekly_total_label.pack(anchor="w", pady=(4, 0))

        tk.Label(
            lifetime_frame.content, text="ВСЕГО ФОКУСА",
            bg="#EAF1E8", fg=MUTED, font=("Helvetica", 8, "bold"),
        ).pack(anchor="w")
        self.total_focus_label = tk.Label(
            lifetime_frame.content, text="0 мин", bg="#EAF1E8", fg=TEXT,
            font=("Helvetica", 16, "bold"),
        )
        self.total_focus_label.pack(anchor="w", pady=(3, 0))
        self.clear_total_button = RoundedButton(
            lifetime_frame.content,
            "Очистить",
            self.clear_total_focus,
            width=88,
            height=28,
            fill="#F0F3ED",
            hover_fill="#E7EDE3",
            foreground=MUTED,
            font=("Helvetica", 9),
            outline=BORDER,
        )
        self.clear_total_button.pack(anchor="w", pady=(4, 0))

        self.weekly_goal_progress = tk.Canvas(
            panel, height=12, bg=SURFACE, highlightthickness=0, bd=0
        )
        self.weekly_goal_progress.pack(fill="x", pady=(0, 5))
        self.weekly_progress_label = tk.Label(
            panel, text="", bg=SURFACE, fg=MUTED, font=("Helvetica", 9)
        )
        self.weekly_progress_label.pack(anchor="w")

        tk.Label(
            panel, text="Фокус по дням", bg=SURFACE, fg=TEXT,
            font=("Helvetica", 11, "bold"),
        ).pack(anchor="w", pady=(16, 5))
        self.week_chart = tk.Canvas(
            panel, height=245, bg="#FBFCF9", highlightthickness=0, bd=0
        )
        self.week_chart.pack(fill="x")
        self.week_chart.bind("<Configure>", lambda _event: self._draw_week_chart())

        legend = tk.Frame(panel, bg=SURFACE)
        legend.pack(fill="x", pady=(8, 14))
        self._legend_item(legend, GREEN_SOFT, "Цель")
        self._legend_item(legend, GREEN, "Фокус")
        tk.Label(
            legend, text="— линия фактического фокуса", bg=SURFACE, fg=MUTED,
            font=("Helvetica", 9),
        ).pack(side="left", padx=(14, 0))

        stability_row = tk.Frame(panel, bg=SURFACE)
        stability_row.pack(fill="x")
        tk.Label(
            stability_row, text="Стабильность будней", bg=SURFACE, fg=TEXT,
            font=("Helvetica", 10, "bold"),
        ).pack(side="left")
        self.stability_value_label = tk.Label(
            stability_row, text="—", bg=SURFACE, fg=GREEN,
            font=("Helvetica", 11, "bold"),
        )
        self.stability_value_label.pack(side="right")
        self.stability_bar = tk.Canvas(
            panel, height=10, bg=SURFACE, highlightthickness=0, bd=0
        )
        self.stability_bar.pack(fill="x", pady=(7, 0))
        self.stability_note_label = tk.Label(
            panel, text="", bg=SURFACE, fg=MUTED,
            font=("Helvetica", 9), justify="left", wraplength=700,
        )
        self.stability_note_label.pack(anchor="w", pady=(7, 0))

        self._refresh_statistics()

    def _legend_item(self, parent: tk.Widget, color: str, label: str) -> None:
        swatch = tk.Canvas(parent, width=12, height=12, bg=SURFACE, highlightthickness=0)
        swatch.pack(side="left", padx=(0, 5))
        swatch.create_oval(1, 1, 11, 11, fill=color, outline="")
        tk.Label(
            parent, text=label, bg=SURFACE, fg=MUTED, font=("Helvetica", 9)
        ).pack(side="left", padx=(0, 12))

    def _close_statistics(self) -> None:
        if self._stats_window is not None:
            self._stats_window.destroy()
        self._stats_window = None

    def _change_stats_week(self, delta: int) -> None:
        self.stats_week_start += timedelta(days=7 * delta)
        self._refresh_statistics()

    def save_weekly_goal(self) -> None:
        try:
            minutes = int(self.weekly_goal_entry.get().strip())
            if minutes < 1 or minutes > 10080:
                raise ValueError("Введите цель от 1 до 10080 минут.")
            self.storage.set_weekly_goal_seconds(minutes * 60)
            self.weekly_goal_entry.entry.selection_clear()
            if self._stats_window is not None:
                self._stats_window.focus_set()
            self._refresh_statistics()
        except ValueError as exc:
            messagebox.showwarning("Цель на неделю", str(exc), parent=self._stats_window)

    def _refresh_statistics(self) -> None:
        if self._stats_window is None or not self._stats_window.winfo_exists():
            return
        start = self.stats_week_start
        end = start + timedelta(days=6)
        self.stats_week_label.configure(
            text=f"{start.strftime('%d.%m.%Y')} — {end.strftime('%d.%m.%Y')}"
        )
        days = self.storage.weekly_stats(start)
        total = sum(int(item["focus_seconds"]) for item in days)
        goal = self.storage.weekly_goal_seconds()
        percent = int(total * 100 / goal) if goal else 0
        self.streak_value_label.configure(
            text=format_streak(self.storage.current_streak())
        )
        self.weekly_total_label.configure(text=format_short_duration(total))
        live_delta = 0
        if self.session_id is not None and self.timer.is_running:
            live_delta = max(0, self.timer.elapsed_seconds() - self.session_saved_seconds)
        self.total_focus_label.configure(
            text=format_short_duration(
                self.storage.all_recorded_focus_seconds() + live_delta
            )
        )
        self.weekly_progress_label.configure(
            text=f"{format_short_duration(total)} из {format_short_duration(goal)} · {percent}%"
        )
        self.weekly_goal_ratio = min(1.0, total / goal) if goal else 0.0
        self._draw_weekly_progress()
        stability = self.storage.weekday_stability(start)
        if stability is None:
            self.stability_value_label.configure(text="—")
            self.stability_note_label.configure(
                text="Оценка появится, когда в выбранной неделе пройдут хотя бы два будних дня."
            )
            self.stability_ratio = 0.0
        else:
            self.stability_value_label.configure(text=f"{stability}%")
            self.stability_note_label.configure(
                text="Чем ближе ежедневное время фокуса по будням, тем выше стабильность. "
                     "Дни без фокуса учитываются как ноль."
            )
            self.stability_ratio = stability / 100
        self._draw_stability_progress()
        self._draw_week_chart()

    def _draw_weekly_progress(self) -> None:
        if not hasattr(self, "weekly_goal_progress"):
            return
        width = max(1, self.weekly_goal_progress.winfo_width())
        height = max(1, self.weekly_goal_progress.winfo_height())
        self.weekly_goal_progress.delete("all")
        draw_pill(self.weekly_goal_progress, 0, 0, width, height, BAR_BACKGROUND)
        fill_width = width * getattr(self, "weekly_goal_ratio", 0.0)
        if fill_width > 0:
            draw_pill(self.weekly_goal_progress, 0, 0, fill_width, height, BAR_FILL)

    def _draw_stability_progress(self) -> None:
        if not hasattr(self, "stability_bar"):
            return
        width = max(1, self.stability_bar.winfo_width())
        height = max(1, self.stability_bar.winfo_height())
        self.stability_bar.delete("all")
        draw_pill(self.stability_bar, 0, 0, width, height, BAR_BACKGROUND)
        fill_width = width * getattr(self, "stability_ratio", 0.0)
        if fill_width > 0:
            draw_pill(self.stability_bar, 0, 0, fill_width, height, BAR_FILL)

    def _draw_week_chart(self) -> None:
        if not hasattr(self, "week_chart") or not self.week_chart.winfo_exists():
            return
        canvas = self.week_chart
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        canvas.create_polygon(
            rounded_points(1, 1, width - 1, height - 1, 12),
            smooth=True, splinesteps=18, fill="#FBFCF9", outline=BORDER,
            width=1, tags="chart_background",
        )
        days = self.storage.weekly_stats(self.stats_week_start)
        max_value = max(
            [int(d["goal_seconds"]) for d in days]
            + [int(d["focus_seconds"]) for d in days]
            + [60]
        )
        max_value = max(3600, math.ceil(max_value / 3600) * 3600)
        left, right, top, bottom = 42, 16, 18, 48
        chart_height = max(20, height - top - bottom)
        chart_width = max(20, width - left - right)
        for fraction in (0.25, 0.5, 0.75, 1.0):
            y = top + chart_height * (1 - fraction)
            canvas.create_line(left, y, width - right, y, fill="#E9EEE6", width=1)
            tick = format_short_duration(int(max_value * fraction))
            canvas.create_text(
                left - 7, y, text=tick, anchor="e",
                fill=MUTED, font=("Helvetica", 7),
            )

        slot = chart_width / 7
        bar_width = min(17, slot * 0.24)
        points: list[tuple[float, float]] = []
        for index, item in enumerate(days):
            center = left + slot * (index + 0.5)
            goal_seconds = int(item["goal_seconds"])
            focus_seconds = int(item["focus_seconds"])
            goal_h = chart_height * goal_seconds / max_value
            focus_h = chart_height * focus_seconds / max_value
            base_y = top + chart_height
            draw_pill(
                canvas,
                center - bar_width - 2,
                base_y - goal_h,
                center - 2,
                base_y,
                GREEN_SOFT,
                "chart",
            )
            draw_pill(
                canvas,
                center + 2,
                base_y - focus_h,
                center + bar_width + 2,
                base_y,
                GREEN,
                "chart",
            )
            points.append((center + bar_width / 2 + 1, base_y - focus_h))
            selected = item["date"]
            canvas.create_text(
                center, height - 31,
                text=WEEKDAYS_SHORT[index],
                fill=TEXT if selected == date.today() else MUTED,
                font=("Helvetica", 9, "bold" if selected == date.today() else "normal"),
            )
            focus_text = format_short_duration(focus_seconds)
            goal_text = format_short_duration(goal_seconds)
            compact = f"{focus_text} / {goal_text}"
            canvas.create_text(
                center, height - 14,
                text=compact,
                fill=MUTED,
                font=("Helvetica", 6),
            )
        if points:
            canvas.create_line(
                *[coordinate for point in points for coordinate in point],
                fill="#3E6346",
                width=2,
                smooth=True,
            )
            for px, py in points:
                canvas.create_oval(
                    px - 3, py - 3, px + 3, py + 3,
                    fill="#3E6346", outline="#FBFCF9", width=1,
                )

    def on_close(self) -> None:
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


if __name__ == "__main__":
    main()
