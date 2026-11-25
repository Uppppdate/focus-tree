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
from tkinter import messagebox, simpledialog, ttk

from PIL import Image, ImageChops, ImageDraw, ImageTk

from focus_tree.cultures import TREE_CULTURES, TREE_CULTURE_ORDER
from focus_tree.storage import FocusStorage
from focus_tree.artwork import render_tree_stage
from focus_tree.tree import tree_split_depth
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

TREE_SPECIES_LABELS = {
    "oak": "Дуб",
    "pine": "Сосна",
    "spruce": "Ель",
    "apple": "Яблоня",
    "pear": "Груша",
    "cherry": "Вишня",
}
TREE_SPECIES_KEYS = {label: key for key, label in TREE_SPECIES_LABELS.items()}
TREE_FRUIT_LABELS = {
    species: culture.fruit_plural
    for species, culture in TREE_CULTURES.items()
}

QUOTES = (
    "Не нужно ускорять рост дерева — достаточно возвращаться к нему каждый день.",
    "Глубокая работа начинается с одного честного часа без отвлечений.",
    "Пять спокойных будней создают больше, чем один героический рывок.",
    "Сосредоточенность — это умение оставить важному достаточно места.",
    "Сегодняшний час становится частью завтрашней уверенности.",
    "Пусть прогресс будет небольшим, но настоящим.",
    "Не сравнивай свой сегодняшний рост с чужой кроной.",
    "Большая цель становится легче, когда у неё есть следующий маленький шаг.",
    "Регулярность не требует идеальных дней. Она требует возвращения.",
    "Тишина вокруг помогает услышать собственную задачу.",
    "Лучший момент начать — тот, который ты действительно используешь.",
    "Не торопи результат: дай вниманию укорениться.",
    "Каждая завершённая сессия — ещё одно кольцо на стволе опыта.",
    "Сначала защити время, затем наполни его смыслом.",
    "Сильный ритм строится из повторяемых решений.",
    "Не обязательно сделать всё сегодня. Важно сделать своё главное.",
    "Отложенное отвлечение — уже маленькая победа внимания.",
    "Пусть список задач будет короче, а присутствие — глубже.",
    "Устойчивый темп лучше красивого, но короткого всплеска.",
    "Сосредоточенность растёт там, где у задачи есть границы.",
    "Отдых помогает фокусу, но не заменяет его.",
    "Начни с двадцати минут, а позволь им стать началом большего.",
    "Не измеряй день только количеством дел — замечай качество внимания.",
    "Каждый возвращённый к задаче взгляд укрепляет привычку.",
    "Дерево не растёт быстрее от тревоги. Твоя работа тоже.",
    "Сделай пространство для важного — и важное займёт его.",
    "План задаёт направление, а спокойная работа переносит вперёд.",
    "Не жди вдохновения, чтобы бережно отнестись к своему времени.",
    "Пусть трудность станет сигналом замедлиться, а не сдаться.",
    "Длинный путь состоит из коротких отрезков, пройденных внимательно.",
    "Хорошая неделя начинается с одного защищённого рабочего часа.",
    "Чёткий приоритет освобождает внимание от лишнего выбора.",
    "Не каждый час обязан быть продуктивным. Но выбранный час заслуживает присутствия.",
    "Пауза — часть ритма, а не поражение.",
    "Уважай собственный темп и постепенно расширяй его.",
    "Стабильность — это не отсутствие сбоев, а умение возвращаться.",
    "Пусть выходные будут приятным бонусом, а будни — надёжной опорой.",
    "Сегодня ты выращиваешь не только дерево, но и привычку.",
    "Твоё внимание — ограниченный ресурс. Отдавай его осознанно.",
    "Одна задача целиком лучше десяти задач одновременно.",
    "Не нужно побеждать весь день. Достаточно честно прожить эту сессию.",
    "Сделанное с вниманием оставляет более прочный след.",
    "Чем яснее следующий шаг, тем легче начать движение.",
    "Постоянство превращает усилие в опору.",
    "Каждая неделя — не экзамен, а возможность точнее настроить свой ритм.",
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
    *,
    outline: str | None = None,
    outline_width: float = 0,
) -> None:
    """Draw an antialiased rounded rectangle using 4x supersampling."""
    width = int(round(x2 - x1))
    height = int(round(y2 - y1))
    if width < 1 or height < 1:
        return

    scale = 4
    image = Image.new("RGBA", (width * scale, height * scale), (0, 0, 0, 0))
    painter = ImageDraw.Draw(image)
    inset = max(0, int(round(outline_width * scale / 2)))
    bounds = (
        inset,
        inset,
        max(inset, width * scale - 1 - inset),
        max(inset, height * scale - 1 - inset),
    )
    radius = max(1, min(int(round((height / 2) * scale)), width * scale // 2))
    painter.rounded_rectangle(
        bounds,
        radius=radius,
        fill=fill,
        outline=outline if outline_width > 0 else None,
        width=max(1, int(round(outline_width * scale))) if outline_width > 0 else 1,
    )
    image = image.resize((width, height), Image.Resampling.LANCZOS)
    photo = ImageTk.PhotoImage(image, master=canvas)
    if not hasattr(canvas, "_pill_images"):
        canvas._pill_images = []
    canvas._pill_images.append(photo)
    canvas.create_image(x1, y1, anchor="nw", image=photo, tags=tags)


def render_branch_artwork(
    width: int,
    height: int,
    splits: int,
    *,
    scale: int = 4,
) -> Image.Image:
    """Render a T-shaped branching tree mark with smooth rounded branch ends."""
    width = max(1, int(width))
    height = max(1, int(height))
    splits = max(0, min(6, int(splits)))
    image = Image.new("RGBA", (width * scale, height * scale), (0, 0, 0, 0))
    painter = ImageDraw.Draw(image)

    root_x = width * scale / 2
    root_y = height * scale - 2 * scale
    root_length = max(2 * scale, height * scale * 0.27)
    root_width = max(2 * scale, height * scale * 0.034)

    def branch(
        x: float,
        y: float,
        length: float,
        angle: float,
        remaining: int,
        stroke: float,
        is_trunk: bool,
    ) -> None:
        end_x = x + math.cos(angle) * length
        end_y = y + math.sin(angle) * length
        color = "#557B5E" if is_trunk or remaining >= splits - 1 else "#83A985"
        line_width = max(scale, int(round(stroke)))
        painter.line(
            (x, y, end_x, end_y),
            fill=color,
            width=line_width,
            joint="curve",
        )
        radius = line_width / 2
        painter.ellipse(
            (end_x - radius, end_y - radius, end_x + radius, end_y + radius),
            fill=color,
        )
        if remaining <= 0:
            return
        child_length = length * 0.72
        child_width = stroke * 0.76
        spread = math.radians(29)
        branch(
            end_x, end_y, child_length, angle - spread,
            remaining - 1, child_width, False,
        )
        branch(
            end_x, end_y, child_length, angle + spread,
            remaining - 1, child_width, False,
        )

    branch(
        root_x, root_y, root_length, -math.pi / 2,
        splits, root_width, True,
    )
    return image.resize((width, height), Image.Resampling.LANCZOS)


def draw_rounded_rectangle(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    fill: str,
    tags: str = "shape",
    *,
    radius: float = 16,
    outline: str | None = None,
    outline_width: float = 0,
) -> None:
    """Draw a true rounded rectangle, keeping its corners on the panel edges."""
    width = int(round(x2 - x1))
    height = int(round(y2 - y1))
    if width < 1 or height < 1:
        return
    scale = 4
    image = Image.new("RGBA", (width * scale, height * scale), (0, 0, 0, 0))
    painter = ImageDraw.Draw(image)
    inset = max(0, int(round(outline_width * scale / 2)))
    bounds = (
        inset,
        inset,
        max(inset, width * scale - 1 - inset),
        max(inset, height * scale - 1 - inset),
    )
    corner_radius = max(
        1,
        min(
            int(round(radius * scale)),
            (width * scale) // 2,
            (height * scale) // 2,
        ),
    )
    painter.rounded_rectangle(
        bounds,
        radius=corner_radius,
        fill=fill,
        outline=outline if outline_width > 0 else None,
        width=max(1, int(round(outline_width * scale))) if outline_width > 0 else 1,
    )
    image = image.resize((width, height), Image.Resampling.LANCZOS)
    photo = ImageTk.PhotoImage(image, master=canvas)
    if not hasattr(canvas, "_pill_images"):
        canvas._pill_images = []
    canvas._pill_images.append(photo)
    canvas.create_image(x1, y1, anchor="nw", image=photo, tags=tags)


def draw_clipped_shimmer(
    canvas: tk.Canvas,
    x: float,
    segment_width: float,
    clip_right: float,
    *,
    color: str = "#ADC7AA",
    inset: float = 1,
) -> None:
    """Draw a moving capsule clipped to the rounded filled portion of a bar."""
    width = max(1, canvas.winfo_width())
    height = max(1, canvas.winfo_height())
    scale = 4
    image = Image.new("RGBA", (width * scale, height * scale), (0, 0, 0, 0))
    painter = ImageDraw.Draw(image)
    capsule_height = max(
        3 * scale,
        int(round((height - 2 * inset) * scale * 0.62)),
    )
    top = (height * scale - capsule_height) // 2
    bottom = top + capsule_height
    segment_bounds = (
        int(round(x * scale)),
        top,
        int(round((x + segment_width) * scale)),
        bottom,
    )
    painter.rounded_rectangle(
        segment_bounds,
        radius=max(1, (bottom - top) // 2),
        fill=color,
    )

    mask = Image.new("L", image.size, 0)
    mask_draw = ImageDraw.Draw(mask)
    left_edge = int(round(inset * scale))
    right_edge = max(left_edge + 1, int(round(clip_right * scale)))
    mask_bounds = (
        left_edge,
        int(round(inset * scale)),
        min(width * scale - 1, right_edge),
        max(left_edge + 1, (height - inset) * scale),
    )
    mask_radius = max(
        1,
        min((height - 2 * inset) * scale // 2, (right_edge - left_edge) // 2),
    )
    mask_draw.rounded_rectangle(mask_bounds, radius=mask_radius, fill=255)
    image.putalpha(ImageChops.multiply(image.getchannel("A"), mask))
    # The artwork was drawn at 4x resolution: downsample it before Tk places
    # it in the unscaled Canvas, otherwise only the upper-left quarter is seen.
    image = image.resize((width, height), Image.Resampling.LANCZOS)
    photo = ImageTk.PhotoImage(image, master=canvas)
    canvas._goal_shimmer_photo = photo
    canvas.create_image(0, 0, anchor="nw", image=photo, tags="shimmer")


class RoundedButton(tk.Canvas):
    """A lightweight rounded button drawn on Canvas for a consistent style."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        command,
        *,
        width: int = 138,
        height: int = 32,
        fill: str = GREEN,
        hover_fill: str = GREEN_HOVER,
        foreground: str = BUTTON_TEXT,
        font: tuple = ("Helvetica", 10),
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
        self._pill_images = []
        width = max(2, self.winfo_width())
        height = max(2, self.winfo_height())
        color = self.fill if self.state == "normal" else GREEN_SOFT
        if self.state == "normal" and self.hovered:
            color = self.hover_fill
        fg = self.foreground if self.state == "normal" else MUTED
        draw_pill(
            self, 1, 1, width - 1, height - 1, color, "button",
            outline=self.outline or color,
            outline_width=1 if self.outline else 0,
        )
        self.create_text(
            width / 2,
            height / 2 - 1,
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
        height: int = 30,
        value: str = "",
        placeholder: str = "",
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
        self.placeholder = placeholder
        self.placeholder_active = False
        self.invalid = False
        self.entry = tk.Entry(
            self,
            relief="flat",
            bd=0,
            highlightthickness=0,
            bg="#F8FAF6",
            fg=TEXT,
            insertbackground=GREEN,
            font=("Helvetica", 10),
            justify=justify,
        )
        self._pill_images = []
        draw_pill(
            self, 1, 1, width - 1, height - 1, "#F8FAF6",
            "entry_background", outline=BORDER, outline_width=1,
        )
        self.create_window(
            width / 2,
            height / 2,
            window=self.entry,
            width=width - 20,
            height=max(16, height - 10),
        )
        self.entry.bind("<FocusIn>", self._on_focus_in, add="+")
        self.entry.bind("<FocusOut>", self._on_focus_out, add="+")
        self.entry.bind("<KeyRelease>", self._on_key_release, add="+")
        if value:
            self.entry.insert(0, value)
        else:
            self._show_placeholder()

    def _show_placeholder(self) -> None:
        if not self.placeholder or self.entry.get():
            return
        self.placeholder_active = True
        self.entry.configure(fg="#AAB5A8")
        self.entry.insert(0, self.placeholder)

    def _on_focus_in(self, _event: tk.Event) -> None:
        if self.placeholder_active:
            self.entry.delete(0, "end")
            self.placeholder_active = False
            self.entry.configure(fg=TEXT)
        self.entry.selection_range(0, "end")

    def _on_focus_out(self, _event: tk.Event) -> None:
        if not self.entry.get().strip():
            self.entry.delete(0, "end")
            self.invalid = False
            self._show_placeholder()

    def _on_key_release(self, _event: tk.Event) -> None:
        if self.placeholder_active:
            return
        self.invalid = False
        self.entry.configure(fg=TEXT)

    def set_invalid(self, invalid: bool) -> None:
        self.invalid = bool(invalid)
        if not self.placeholder_active:
            self.entry.configure(fg="#D98F91" if self.invalid else TEXT)

    def get(self) -> str:
        return "" if self.placeholder_active else self.entry.get()

    def set_value(self, value: str) -> None:
        self.entry.delete(0, "end")
        self.placeholder_active = False
        self.invalid = False
        self.entry.configure(fg=TEXT)
        if value:
            self.entry.insert(0, value)
        else:
            self._show_placeholder()

    def focus_set(self) -> None:
        self.entry.focus_set()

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
        self._pill_images = []
        draw_rounded_rectangle(
            self,
            0,
            0,
            max(1, event.width),
            max(1, event.height),
            self.fill,
            "panel_background",
            radius=16,
            outline=BORDER,
            outline_width=1,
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
        self.root.geometry("600x760")
        self.root.minsize(560, 520)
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
        self._shimmer_after_id: str | None = None
        self._main_scroll_bindtag = f"FocusTreeScroll{id(self)}"
        self._legacy_wheel_remainder = 0.0
        self._stats_window: tk.Frame | None = None
        self._stats_follow_current_week = True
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

    def _next_quote(self) -> tuple[str, str]:
        previous = self.storage.get_setting("last_quote_index", "")
        choices = [index for index in range(len(QUOTES)) if str(index) != previous]
        selected = random.choice(choices or list(range(len(QUOTES))))
        self.storage.set_setting("last_quote_index", str(selected))
        return QUOTES[selected], "Focus Tree"

    def _build_interface(self) -> None:
        outer = tk.Frame(self.root, bg=BACKGROUND, padx=12, pady=10)
        outer.pack(fill="both", expand=True)

        topbar = tk.Frame(outer, bg=BACKGROUND, height=56)
        topbar.pack(fill="x", pady=(0, 6))
        topbar.pack_propagate(False)
        self.title_canvas = tk.Canvas(
            topbar, height=56, bg=BACKGROUND, highlightthickness=0, bd=0
        )
        self.title_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.title_font = tkfont.Font(
            root=self.root, family="Helvetica", size=22, weight="bold"
        )
        self.title_canvas.bind("<Configure>", self._draw_title)
        self.statistics_button = RoundedButton(
            topbar,
            "Статистика",
            self.open_statistics,
            width=112,
            height=32,
            fill=GREEN_SOFT,
            hover_fill="#D7E4D3",
            foreground=TEXT,
            outline=BORDER,
            font=("Helvetica", 10),
        )
        self.statistics_button.place(relx=1.0, rely=0.5, anchor="e")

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
            yscrollincrement=1,
        )
        self.main_scroll_canvas.pack(side="left", fill="both", expand=True)
        self.main_content = tk.Frame(self.main_scroll_canvas, bg=BACKGROUND)
        self.main_content_window = self.main_scroll_canvas.create_window(
            0, 0, anchor="nw", window=self.main_content
        )
        self.main_content.bind("<Configure>", self._update_main_scrollregion)
        self.main_scroll_canvas.bind("<Configure>", self._resize_main_scroll_content)

        self.main_page = tk.Frame(self.main_content, bg=BACKGROUND)
        self.main_page.pack(fill="x")
        quote_text, quote_author = self._quote
        self.quote_label = tk.Label(
            self.main_page,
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
            self.main_page,
            text=f"— {quote_author}",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Helvetica", 9),
        ).pack(pady=(3, 10))

        self.card_canvas = tk.Canvas(
            self.main_page,
            height=650,
            bg=BACKGROUND,
            highlightthickness=0,
            bd=0,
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
        # The layout is intentionally fixed: goal, current session, then tree.
        for name, builder in (
            ("goal", self._build_goal_section),
            ("timer", self._build_timer_section),
            ("tree", self._build_tree_section),
        ):
            self._create_section(name, builder)
        self._install_main_scroll_bindings()
        self._update_card_height()
        self.root.after_idle(self._update_main_scrollregion)

    def _create_section(self, name: str, builder) -> None:
        section = tk.Frame(self.sections_container, bg=SURFACE)
        section.pack(fill="x")
        self._section_parent = section
        builder()
        if name != "tree":
            tk.Frame(section, bg=BORDER, height=1).pack(
                fill="x", pady=(14, 12)
            )

    def _install_main_scroll_bindings(self) -> None:
        """Install one early event tag on the main window and all its children."""
        tag = self._main_scroll_bindtag
        self.root.bind_class(
            tag, "<MouseWheel>", self._on_main_mousewheel, add="+"
        )
        self.root.bind_class(
            tag, "<Button-4>", self._on_main_mousewheel, add="+"
        )
        self.root.bind_class(
            tag, "<Button-5>", self._on_main_mousewheel, add="+"
        )
        try:
            self.root.bind_class(
                tag, "<TouchpadScroll>", self._on_main_touchpad_scroll, add="+"
            )
            self._touchpad_scroll_supported = True
        except tk.TclError:
            # Tk 8.6 Aqua sends trackpad gestures as MouseWheel instead.
            self._touchpad_scroll_supported = False
        self._add_main_scroll_tag(self.root)

    def _add_main_scroll_tag(self, widget: tk.Widget) -> None:
        """Put our scroll handler before widget and class bindings."""
        tags = widget.bindtags()
        if self._main_scroll_bindtag not in tags:
            widget.bindtags((self._main_scroll_bindtag, *tags))
        for child in widget.winfo_children():
            self._add_main_scroll_tag(child)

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

    def _on_main_touchpad_scroll(self, event: tk.Event):
        """Use Tk's native pixel-accurate Canvas scrolling for two-finger input."""
        try:
            delta_x, delta_y = self.root.tk.splitlist(
                self.root.tk.call("tk::PreciseScrollDeltas", event.delta)
            )
            if int(delta_x) or int(delta_y):
                self.root.tk.call(
                    "tk::ScrollByPixels",
                    self.main_scroll_canvas._w,
                    int(delta_x),
                    int(delta_y),
                )
        except (tk.TclError, TypeError, ValueError):
            logging.exception("Native touchpad scrolling failed")
        return "break"

    def _on_main_mousewheel(self, event: tk.Event):
        """Compatibility path for mouse wheels and Tk 8.6 Aqua trackpads."""
        button = getattr(event, "num", None)
        if button == 4:
            pixels = -40.0
        elif button == 5:
            pixels = 40.0
        else:
            delta = float(getattr(event, "delta", 0) or 0)
            if abs(delta) < 0.001:
                return "break"
            if sys.platform == "darwin":
                # Tk 8.6 Aqua reports one notch as +/-1.
                pixels = -delta * 14.0
            else:
                pixels = -(delta / 120.0) * 40.0

        total = pixels + self._legacy_wheel_remainder
        whole_pixels = int(total)
        self._legacy_wheel_remainder = total - whole_pixels
        if whole_pixels:
            self.main_scroll_canvas.yview_scroll(whole_pixels, "units")
        return "break"

    def _draw_title(self, _event: tk.Event | None = None) -> None:
        self.title_canvas.delete("all")
        width = max(1, self.title_canvas.winfo_width())
        height = max(1, self.title_canvas.winfo_height())
        title_id = self.title_canvas.create_text(
            width / 2,
            height / 2 + 6,
            text="focus tree",
            fill=TEXT,
            font=self.title_font,
            anchor="center",
        )
        bbox = self.title_canvas.bbox(title_id)
        if not bbox:
            return
        x = width / 2 - self.title_font.measure("focus tree") / 2
        t_width = self.title_font.measure("t")
        t_center = x + self.title_font.measure("focus ") + t_width / 2
        logo_image = render_branch_artwork(24, 22, 4)
        self._title_tree_photo = ImageTk.PhotoImage(logo_image, master=self.root)
        # Pixel inspection shows the trunk ~3 px left and ~7 px below the
        # upper centre of the t stem. Move right 3 px and up 7 px.
        self.title_canvas.create_image(
            t_center - 0.5,
            bbox[1] + 10,
            image=self._title_tree_photo,
            anchor="s",
        )

    def _build_goal_section(self) -> None:
        parent = self._section_parent
        heading = tk.Frame(parent, bg=SURFACE)
        heading.pack(fill="x")
        self.goal_heading = heading
        self.goal_title_label = tk.Label(
            heading,
            text=f"ЦЕЛЬ НА СЕГОДНЯ · {self.daily_goal_entry_value} мин",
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
            goal_controls, width=68, placeholder="1–1440"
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
            height=30,
            fill=GREEN_SOFT,
            hover_fill="#D7E4D3",
            foreground=TEXT,
            font=("Helvetica", 10),
            outline=BORDER,
        )
        self.save_goal_button.pack(side="left")

        progress_summary = tk.Frame(parent, bg=SURFACE)
        progress_summary.pack(fill="x", pady=(9, 0))
        self.goal_percent_label = tk.Label(
            progress_summary,
            text="0%",
            bg=SURFACE,
            fg=GREEN,
            font=("Helvetica", 13, "bold"),
            anchor="w",
        )
        self.goal_percent_label.pack(side="left")
        self.today_focus_label = tk.Label(
            progress_summary,
            text="0 мин",
            bg=SURFACE,
            fg=TEXT,
            font=("Helvetica", 11, "bold"),
            anchor="e",
        )
        self.today_focus_label.pack(side="right")

        self.goal_bar = tk.Canvas(
            parent, height=14, bg=SURFACE, highlightthickness=0, bd=0
        )
        self.goal_bar.pack(fill="x", pady=(7, 4))
        self.goal_bar.bind("<Configure>", self._draw_goal_progress)

    def _arrange_goal_header(self, event: tk.Event) -> None:
        if not hasattr(self, "goal_controls"):
            return
        mode = "stacked" if event.width < 410 else "inline"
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



    def _build_tree_section(self) -> None:
        self.tree_species_var = tk.StringVar(
            value=TREE_SPECIES_LABELS.get(
                self.storage.current_tree_species(), TREE_SPECIES_LABELS["oak"]
            )
        )
        parent = self._section_parent
        header = tk.Frame(parent, bg=SURFACE)
        header.pack(fill="x", pady=(0, 8))
        tk.Label(
            header,
            text="FOCUS TREE",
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
        self.tree_species_combo = ttk.Combobox(
            header,
            textvariable=self.tree_species_var,
            values=tuple(TREE_SPECIES_LABELS.values()),
            state="readonly",
            width=12,
            font=("Helvetica", 9),
        )
        self.tree_species_combo.pack(side="right", padx=(0, 10))
        self.tree_species_combo.bind(
            "<<ComboboxSelected>>", self._on_tree_species_selected
        )
        self.tree_canvas = tk.Canvas(
            parent,
            height=190,
            bg=SURFACE,
            highlightthickness=0,
            bd=0,
        )
        self.tree_canvas.pack(fill="x")
        self.tree_canvas.bind("<Configure>", self._draw_tree)

        self.tree_progress_bar = tk.Canvas(
            parent,
            height=10,
            bg=SURFACE,
            highlightthickness=0,
            bd=0,
        )
        self.tree_progress_bar.pack(fill="x", pady=(7, 5))
        self.tree_progress_label = tk.Label(
            parent,
            text="Рост дерева: 0 мин из 8 ч",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 9),
        )
        self.tree_progress_label.pack()

        actions = tk.Frame(parent, bg=SURFACE)
        actions.pack(anchor="center", pady=(11, 0))
        self.collect_tree_button = RoundedButton(
            actions,
            "Забрать дерево",
            self.collect_tree,
            width=142,
            height=30,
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
            height=30,
            fill=GREEN_SOFT,
            hover_fill="#D7E4D3",
            foreground=TEXT,
            font=("Helvetica", 10),
            outline=BORDER,
        )
        self.collection_button.pack(side="left", padx=5)
        self._tree_drawn_stage: str | None = None
        self._tree_drawn_depth: int | None = None
        self._tree_drawn_species: str | None = None

    def _on_tree_species_selected(self, _event: tk.Event | None = None) -> None:
        selected_label = self.tree_species_var.get()
        species = TREE_SPECIES_KEYS.get(selected_label, "oak")
        self.storage.set_current_tree_species(species)
        self._tree_drawn_species = None
        self._refresh_tree()

    def _draw_tree(self, _event: tk.Event | None = None) -> None:
        if not hasattr(self, "tree_canvas"):
            return
        canvas = self.tree_canvas
        canvas.delete("all")
        canvas._pill_images = []
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        draw_rounded_rectangle(
            canvas, 1, 1, width - 1, height - 1, "#F7FAF5",
            "tree_background", radius=14, outline="#EDF2E9", outline_width=1,
        )
        artwork_width = max(180, min(width - 36, 300))
        artwork_height = max(140, height - 12)
        species = getattr(self, "_tree_display_species", "oak")
        stage = getattr(self, "_tree_display_stage", "sprout")
        artwork = render_tree_stage(
            artwork_width,
            artwork_height,
            stage,
            species=species,
        )
        self._tree_artwork_image = ImageTk.PhotoImage(
            artwork, master=self.root
        )
        canvas.create_image(
            width / 2, height - 5,
            image=self._tree_artwork_image, anchor="s"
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
        self._tree_split_depth = tree_split_depth(growth)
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
        species = self.storage.current_tree_species()
        self.tree_species_var.set(
            TREE_SPECIES_LABELS.get(species, TREE_SPECIES_LABELS["oak"])
        )
        self._tree_display_species = species
        if (
            stage != self._tree_drawn_stage
            or self._tree_split_depth != self._tree_drawn_depth
            or species != self._tree_drawn_species
        ):
            self._tree_drawn_stage = stage
            self._tree_drawn_depth = self._tree_split_depth
            self._tree_drawn_species = species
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
        self.tree_progress_bar._pill_images = []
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
        next_number = len(self.storage.tree_collection()) + 1
        name = simpledialog.askstring(
            "Имя дерева",
            "Как назовём это дерево?",
            initialvalue=f"Дерево {next_number}",
            parent=self.root,
        )
        if name is None:
            return
        name = " ".join(name.split())
        if not name:
            messagebox.showwarning(
                "Имя дерева", "Имя не должно быть пустым.", parent=self.root
            )
            return
        if len(name) > 40:
            messagebox.showwarning(
                "Имя дерева", "Используй не более 40 символов.", parent=self.root
            )
            return
        tree_id = self.storage.collect_mature_tree(name)
        if tree_id is None:
            return
        self._status_override = f"«{name}» добавлено в коллекцию!"
        self.tree_species_combo.configure(state="readonly")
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
        self._collection_images: dict[int, ImageTk.PhotoImage] = {}
        self._collection_previews: dict[int, tk.Canvas] = {}
        self._collection_art_state: dict[int, tuple[int, bool]] = {}
        self._collection_status_labels: dict[int, tk.Label] = {}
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
            species = str(item.get("species") or "oak")
            species_label = TREE_SPECIES_LABELS.get(species, TREE_SPECIES_LABELS["oak"])
            card = RoundedPanel(
                self.collection_items_frame,
                fill=GREEN_SOFT,
                height=174,
                padding=10,
            )
            card.pack(fill="x", pady=6)

            row = tk.Frame(card.content, bg=GREEN_SOFT)
            row.pack(fill="both", expand=True)
            preview = tk.Canvas(
                row,
                width=112,
                height=126,
                bg=GREEN_SOFT,
                highlightthickness=0,
                bd=0,
            )
            preview.pack(side="left", padx=(0, 12))
            golden = bool(item.get("is_golden"))
            tree_id = int(item["id"])
            self._collection_previews[tree_id] = preview
            self._draw_collection_tree_model(item, preview)

            details = tk.Frame(row, bg=GREEN_SOFT)
            details.pack(side="left", fill="both", expand=True)
            name_label = tk.Label(
                details,
                text=str(item.get("name") or f"Дерево №{item['id']}"),
                bg=GREEN_SOFT,
                fg=TEXT,
                font=("Helvetica", 12, "bold"),
                anchor="w",
                justify="left",
                wraplength=250,
            )
            name_label.pack(anchor="w", pady=(9, 3))
            tk.Label(
                details,
                text=species_label,
                bg=GREEN_SOFT,
                fg=GREEN,
                font=("Helvetica", 10, "bold"),
            ).pack(anchor="w")
            tk.Label(
                details,
                text=f"Выращено {collected_at.strftime('%d.%m.%Y')} · 8 ч фокуса",
                bg=GREEN_SOFT,
                fg=MUTED,
                font=("Helvetica", 9),
            ).pack(anchor="w", pady=(4, 3))
            if golden:
                tree_status = "Золотое дерево · +1 очко за полную неделю"
            else:
                culture = TREE_CULTURES.get(species, TREE_CULTURES["oak"])
                weekly_fruits = int(item.get("weekly_fruits") or 0)
                weekly_points = int(item.get("weekly_rating_points") or 0)
                lifetime_fruits = int(item.get("lifetime_fruits") or 0)
                age_seconds = int(item.get("focus_age_seconds") or 0)
                fruit_progress = int(item.get("fruit_progress_seconds") or 0)
                remaining = max(0, 40 * 60 * 60 - age_seconds)
                to_harvest = max(0, culture.fruit_interval_seconds - fruit_progress)
                tree_status = (
                    f"За неделю: {weekly_fruits} {culture.fruit_plural} "
                    f"(+{weekly_points} очков) · Всего: {lifetime_fruits} · "
                    f"Следующий урожай через {format_short_duration(to_harvest)} · "
                    f"До золотого: {format_short_duration(remaining)}"
                )
            status_label = tk.Label(
                details,
                text=tree_status,
                bg=GREEN_SOFT,
                fg=GREEN if golden else MUTED,
                font=("Helvetica", 9, "bold" if golden else "normal"),
                wraplength=260,
                justify="left",
            )
            status_label.pack(anchor="w", pady=(0, 6))
            self._collection_status_labels[int(item["id"])] = status_label
            button_ref: dict[str, tk.Widget] = {}
            rename_button = RoundedButton(
                details,
                "Переименовать",
                lambda tree_id=int(item["id"]), old_name=str(item.get("name") or ""),
                       parent=details, title=name_label, ref=button_ref:
                    self._show_tree_rename_editor(
                        tree_id, old_name, parent, title, ref["button"]
                    ),
                width=116,
                height=27,
                fill="#F4F7F1",
                hover_fill="#E7EFE3",
                foreground=TEXT,
                outline=BORDER,
                font=("Helvetica", 9),
            )
            button_ref["button"] = rename_button
            rename_button.pack(anchor="w")

    def _draw_collection_tree_model(
        self, item: dict[str, object], preview: tk.Canvas
    ) -> None:
        tree_id = int(item["id"])
        species = str(item.get("species") or "oak")
        golden = bool(item.get("is_golden"))
        fruit_count = 0 if golden else int(item.get("weekly_fruits") or 0)
        artwork = render_tree_stage(
            112,
            126,
            "mature",
            species=species,
            golden=golden,
            fruit_count=fruit_count,
        )
        image_ref = ImageTk.PhotoImage(artwork, master=self.root)
        self._collection_images[tree_id] = image_ref
        self._collection_art_state[tree_id] = (fruit_count, golden)
        preview.delete("tree_model")
        preview.create_image(
            56, 126, image=image_ref, anchor="s", tags=("tree_model",)
        )

    def _refresh_tree_collection_statuses(self) -> None:
        if (
            self._collection_window is None
            or not self._collection_window.winfo_exists()
        ):
            return
        for item in self.storage.tree_collection():
            label = self._collection_status_labels.get(int(item["id"]))
            if label is None or not label.winfo_exists():
                continue
            golden = bool(item.get("is_golden"))
            fruit_count = 0 if golden else int(item.get("weekly_fruits") or 0)
            preview = self._collection_previews.get(int(item["id"]))
            model_state = self._collection_art_state.get(int(item["id"]))
            if preview is not None and model_state != (fruit_count, golden):
                self._draw_collection_tree_model(item, preview)
            if golden:
                label.configure(
                    text="Золотое дерево · +1 очко за полную неделю",
                    fg=GREEN,
                    font=("Helvetica", 9, "bold"),
                )
                continue
            species = str(item.get("species") or "oak")
            culture = TREE_CULTURES.get(species, TREE_CULTURES["oak"])
            weekly_fruits = int(item.get("weekly_fruits") or 0)
            weekly_points = int(item.get("weekly_rating_points") or 0)
            lifetime_fruits = int(item.get("lifetime_fruits") or 0)
            age_seconds = int(item.get("focus_age_seconds") or 0)
            fruit_progress = int(item.get("fruit_progress_seconds") or 0)
            remaining = max(0, 40 * 60 * 60 - age_seconds)
            to_harvest = max(0, culture.fruit_interval_seconds - fruit_progress)
            label.configure(
                text=(
                    f"За неделю: {weekly_fruits} {culture.fruit_plural} "
                    f"(+{weekly_points} очков) · Всего: {lifetime_fruits} · "
                    f"Следующий урожай через {format_short_duration(to_harvest)} · "
                    f"До золотого: {format_short_duration(remaining)}"
                )
            )

    def _show_tree_rename_editor(
        self,
        tree_id: int,
        current_name: str,
        parent: tk.Widget,
        name_label: tk.Widget,
        rename_button: tk.Widget,
    ) -> None:
        name_label.pack_forget()
        rename_button.pack_forget()
        editor = tk.Frame(parent, bg=GREEN_SOFT)
        editor.pack(anchor="w", fill="x", pady=(8, 0))
        entry = tk.Entry(
            editor,
            width=18,
            relief="flat",
            bd=0,
            bg="#F8FAF6",
            fg=TEXT,
            insertbackground=GREEN,
            font=("Helvetica", 10),
        )
        entry.insert(0, current_name)
        entry.pack(side="left", ipady=5, padx=(0, 6))
        entry.selection_range(0, "end")
        entry.focus_set()

        def save_name() -> None:
            name = " ".join(entry.get().split())
            if not name or len(name) > 40:
                entry.configure(fg="#D98F91")
                return
            if self.storage.rename_collected_tree(tree_id, name):
                self._refresh_tree_collection()

        def cancel_edit() -> None:
            editor.destroy()
            name_label.pack(anchor="w", pady=(9, 3))
            rename_button.pack(anchor="w")

        RoundedButton(
            editor,
            "Сохранить",
            save_name,
            width=82,
            height=27,
            fill=GREEN,
            hover_fill=GREEN_HOVER,
            font=("Helvetica", 9),
        ).pack(side="left", padx=(0, 5))
        RoundedButton(
            editor,
            "Отмена",
            cancel_edit,
            width=70,
            height=27,
            fill="#F4F7F1",
            hover_fill="#E7EFE3",
            foreground=TEXT,
            outline=BORDER,
            font=("Helvetica", 9),
        ).pack(side="left")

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
        buttons.pack(anchor="center")
        self.timer_buttons = buttons
        self.start_button = RoundedButton(
            buttons, "Начать фокус", self.start_or_resume, width=150, height=32
        )
        self.start_button.pack(side="left", padx=5)
        self.pause_button = RoundedButton(
            buttons,
            "Пауза",
            self.pause,
            width=104,
            height=30,
            fill="#78977D",
            hover_fill="#66866C",
        )
        self.pause_button.pack(side="left", padx=5)
        self.finish_button = RoundedButton(
            buttons,
            "Завершить",
            self.finish_session,
            width=126,
            height=32,
            fill=GREEN_SOFT,
            hover_fill="#D7E4D3",
            foreground=TEXT,
            outline=BORDER,
        )
        self.finish_button.pack(side="left", padx=5)



    def _draw_card(self, event: tk.Event) -> None:
        width = max(1, int(event.width))
        height = max(1, int(event.height))
        self.card_canvas.delete("card_background")
        self.card_canvas._pill_images = []
        draw_rounded_rectangle(
            self.card_canvas, 1, 1, width - 1, height - 1, SURFACE,
            "card_background", radius=18, outline=BORDER, outline_width=1,
        )
        self.card_canvas.tag_lower("card_background")
        self.card_canvas.itemconfigure(
            self.card_window, width=max(1, width - 32)
        )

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
        raw_value = self.daily_goal_entry.get().strip()
        if not raw_value.isdecimal():
            self.daily_goal_entry.set_invalid(True)
            return
        minutes = int(raw_value)
        if not 1 <= minutes <= 1440:
            self.daily_goal_entry.set_invalid(True)
            return
        try:
            self.storage.set_daily_goal_seconds(minutes * 60)
            self.daily_goal_entry.set_invalid(False)
            self.daily_goal_entry.set_value("")
            self.daily_goal_entry_value = str(minutes)
            self.goal_title_label.configure(
                text=f"ЦЕЛЬ НА СЕГОДНЯ · {minutes} мин"
            )
            self.root.focus_set()
            self._status_override = "Цель на сегодня сохранена."
            self._refresh_view()
        except Exception as exc:
            logging.exception("Could not save daily goal")
            messagebox.showerror(
                "Цель на сегодня", f"Не удалось сохранить цель: {exc}", parent=self.root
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
            self.root.after(250, self._schedule_subtle_animation)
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
            self._stop_shimmer()
            self._refresh_view()
            self._refresh_statistics()
            self._refresh_tree_collection_statuses()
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
            self._stop_shimmer()
            self._status_override = "Сессия завершена. Хорошая работа!"
            self._refresh_view()
            self._refresh_statistics()
            self._refresh_tree_collection_statuses()
        except Exception as exc:
            logging.exception("Could not finish focus session")
            messagebox.showerror("Focus Tree", f"Не удалось завершить сессию:\n{exc}")

    def clear_total_focus(self) -> None:
        confirmed = messagebox.askyesno(
            "Полностью очистить историю фокуса",
            "Удалить все сессии, дневную и недельную статистику, историю серий, "
            "текущий рост дерева и всю коллекцию деревьев? "
            "Настройки дневной и недельной целей сохранятся.",
            icon="warning",
            parent=self.root,
        )
        if not confirmed:
            return
        try:
            self.storage.clear_all_focus_time()
            self.tree_species_combo.configure(state="readonly")
            self._stop_shimmer()
            self.session_id = None
            self.session_saved_seconds = 0
            self.timer.reset()
            self._status_override = "Записанное время фокуса очищено."
            self._refresh_view()
            self._refresh_statistics()
            if self._collection_window is not None and self._collection_window.winfo_exists():
                self._refresh_tree_collection()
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
        self.today_focus_label.configure(text=format_short_duration(today_seconds))
        self._goal_fill_ratio = min(1.0, today_seconds / goal_seconds) if goal_seconds else 0
        # Keep the active shimmer uninterrupted; its frame callback redraws the bar.
        if not self._shimmer_active:
            self._draw_goal_progress()

    def _draw_goal_progress(self, _event: tk.Event | None = None) -> None:
        width = max(1, self.goal_bar.winfo_width())
        height = max(1, self.goal_bar.winfo_height())
        self.goal_bar.delete("progress")
        self.goal_bar.delete("shimmer")
        self.goal_bar._pill_images = []
        inset = 1
        draw_pill(
            self.goal_bar, inset, inset, width - inset, height - inset,
            BAR_BACKGROUND, "progress",
        )
        ratio = max(0.0, min(1.0, getattr(self, "_goal_fill_ratio", 0.0)))
        inner_width = max(0.0, width - 2 * inset)
        inner_height = max(1.0, height - 2 * inset)
        fill_width = inner_width * ratio
        if fill_width > 0:
            fill_width = min(inner_width, max(inner_height, fill_width))
            draw_pill(
                self.goal_bar,
                inset,
                inset,
                inset + fill_width,
                height - inset,
                BAR_FILL,
                "progress",
            )

    def _draw_shimmer(self, step: int) -> None:
        self._shimmer_after_id = None
        if not self.root.winfo_exists():
            self._shimmer_active = False
            return
        if not self.timer.is_running:
            self._shimmer_active = False
            self._draw_goal_progress()
            return

        self._draw_goal_progress()
        width = max(1, self.goal_bar.winfo_width())
        height = max(1, self.goal_bar.winfo_height())
        inset = 1
        inner_width = max(0.0, width - 2 * inset)
        inner_height = max(1.0, height - 2 * inset)
        ratio = max(0.0, min(1.0, self._goal_fill_ratio))
        fill_width = inner_width * ratio
        painted_width = min(inner_width, max(inner_height, fill_width))
        if fill_width > 0:
            frames = 72
            segment_width = max(18.0, height * 3.2)
            progress = step / max(1, frames - 1)
            # Move the complete capsule from outside the left edge to outside
            # the right edge. Clipping reveals and hides it gradually.
            x = -segment_width + (painted_width + segment_width) * progress
            draw_clipped_shimmer(
                self.goal_bar,
                x,
                segment_width,
                inset + painted_width,
            )

        if step < 71:
            self._shimmer_after_id = self.root.after(
                20, lambda: self._draw_shimmer(step + 1)
            )
        else:
            self._shimmer_active = False
            self._shimmer_after_id = self.root.after(
                2200, self._schedule_subtle_animation
            )

    def _schedule_subtle_animation(self) -> None:
        self._shimmer_after_id = None
        if (
            not self.root.winfo_exists()
            or self._shimmer_active
            or not self.timer.is_running
        ):
            return
        if getattr(self, "_goal_fill_ratio", 0.0) <= 0:
            self._shimmer_after_id = self.root.after(
                1200, self._schedule_subtle_animation
            )
            return
        self._shimmer_active = True
        self._draw_shimmer(0)

    def _stop_shimmer(self) -> None:
        if self._shimmer_after_id is not None:
            try:
                self.root.after_cancel(self._shimmer_after_id)
            except tk.TclError:
                pass
            self._shimmer_after_id = None
        self._shimmer_active = False
        self._draw_goal_progress()

    def _refresh_view(self) -> None:
        elapsed = self.timer.elapsed_seconds()
        self.timer_label.configure(text=format_duration(elapsed))
        current_date = date.today()
        self.date_label.configure(text=format_day(current_date))
        if current_date != self._displayed_date:
            self._displayed_date = current_date
            self.daily_goal_entry_value = str(self.storage.daily_goal_seconds() // 60)
            self.goal_title_label.configure(
                text=f"ЦЕЛЬ НА СЕГОДНЯ · {self.daily_goal_entry_value} мин"
            )
            self.daily_goal_entry.set_value("")
            if (
                self._stats_follow_current_week
                and getattr(self, "stats_week_start", None) is not None
                and self.stats_week_start != self.storage.week_start(current_date)
            ):
                self.stats_week_start = self.storage.week_start(current_date)
                if self._stats_window is not None and self._stats_window.winfo_exists():
                    self._refresh_statistics()
            if self._collection_window is not None and self._collection_window.winfo_exists():
                self._refresh_tree_collection_statuses()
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
                self._refresh_statistics()
                self._refresh_tree_collection_statuses()
            except Exception:
                logging.exception("Automatic focus checkpoint failed")
                self._status_override = (
                    "Не удалось сохранить прогресс. Проверьте место на диске."
                )

    def open_statistics(self) -> None:
        if self._stats_window is None or not self._stats_window.winfo_exists():
            self.stats_week_start = self.storage.week_start()
            self._stats_window = tk.Frame(
                self.main_content, bg=BACKGROUND, padx=22, pady=18
            )
            self._build_statistics_page()
            self._add_main_scroll_tag(self._stats_window)

        self.main_page.pack_forget()
        self._stats_window.pack(fill="x")
        self.statistics_button.set_text("На главную")
        self.statistics_button.command = self.show_main
        self.main_scroll_canvas.yview_moveto(0)
        self.root.after_idle(self._update_main_scrollregion)
        self._refresh_statistics()

    def show_main(self) -> None:
        if self._stats_window is not None and self._stats_window.winfo_exists():
            self._stats_window.pack_forget()
        self.main_page.pack(fill="x")
        self.statistics_button.set_text("Статистика")
        self.statistics_button.command = self.open_statistics
        self.main_scroll_canvas.yview_moveto(0)
        self.root.after_idle(self._update_main_scrollregion)

    def _build_statistics_page(self) -> None:
        window = self._stats_window
        if window is None:
            return
        outer = tk.Frame(window, bg=BACKGROUND, padx=0, pady=0)
        outer.pack(fill="x", expand=True)
        tk.Label(
            outer,
            text="Статистика",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Helvetica", 22, "bold"),
        ).pack(pady=(0, 10))

        week_nav = tk.Frame(outer, bg=BACKGROUND)
        week_nav.pack(fill="x", pady=(0, 12))
        self.stats_week_nav = week_nav
        self.previous_week_button = RoundedButton(
            week_nav, "‹", lambda: self._change_stats_week(-1),
            width=42, height=30, fill=GREEN_SOFT, hover_fill="#D7E4D3",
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
            width=42, height=30, fill=GREEN_SOFT, hover_fill="#D7E4D3",
            foreground=TEXT, outline=BORDER, font=("Helvetica", 17),
        )
        self.next_week_button.pack(side="right")

        self.stats_tabs = tk.Frame(outer, bg=BACKGROUND)
        self.stats_tabs.pack(fill="x", pady=(0, 10))
        self.week_tab_button = RoundedButton(
            self.stats_tabs, "Неделя", lambda: self._set_stats_mode("week"),
            width=104, height=30, fill=GREEN, hover_fill=GREEN_HOVER,
            font=("Helvetica", 9),
        )
        self.week_tab_button.pack(side="left", padx=(0, 6))
        self.report_tab_button = RoundedButton(
            self.stats_tabs, "Итоги недели", lambda: self._set_stats_mode("report"),
            width=126, height=30, fill=GREEN_SOFT, hover_fill="#D7E4D3",
            foreground=TEXT, outline=BORDER, font=("Helvetica", 9),
        )
        self.help_tab_button = RoundedButton(
            self.stats_tabs, "Помощь", lambda: self._set_stats_mode("help"),
            width=88, height=30, fill=GREEN_SOFT, hover_fill="#D7E4D3",
            foreground=TEXT, outline=BORDER, font=("Helvetica", 9),
        )

        self.stats_content = tk.Frame(outer, bg=BACKGROUND)
        self.stats_content.pack(fill="x", expand=True)
        self.stats_mode = "week"
        panel_shell = tk.Canvas(
            self.stats_content, height=700, bg=BACKGROUND,
            highlightthickness=0, bd=0
        )
        panel_shell.pack(fill="both", expand=True)
        panel = tk.Frame(panel_shell, bg=SURFACE, padx=18, pady=16)
        panel_window = panel_shell.create_window(
            14, 14, anchor="nw", window=panel
        )

        def draw_panel(event: tk.Event) -> None:
            panel_shell.delete("panel_background")
            panel_shell._pill_images = []
            draw_rounded_rectangle(
                panel_shell, 1, 1, event.width - 1, event.height - 1,
                SURFACE, "panel_background", radius=18, outline=BORDER, outline_width=1,
            )
            panel_shell.tag_lower("panel_background")
            panel_shell.itemconfigure(
                panel_window, width=max(1, event.width - 28)
            )

        panel_shell.bind("<Configure>", draw_panel)
        panel.bind(
            "<Configure>",
            lambda event: (
                panel_shell.itemconfigure(panel_window, height=event.height),
                panel_shell.configure(height=event.height + 28),
            ),
        )

        goal_row = tk.Frame(panel, bg=SURFACE)
        goal_row.pack(fill="x")
        current_weekly_goal = self.storage.weekly_goal_seconds(self.stats_week_start) // 60
        self.weekly_goal_label = tk.Label(
            goal_row,
            text=f"Цель на будни · сейчас {current_weekly_goal} мин",
            bg=SURFACE,
            fg=MUTED,
            font=("Helvetica", 10),
        )
        self.weekly_goal_label.pack(side="left")
        self.weekly_goal_entry = RoundedEntry(
            goal_row, width=92, placeholder="1–10080"
        )
        self.weekly_goal_entry.pack(side="left", padx=(9, 8))
        self.save_weekly_goal_button = RoundedButton(
            goal_row, "Сохранить", self.save_weekly_goal, width=106, height=30,
            fill=GREEN_SOFT, hover_fill="#D7E4D3", foreground=TEXT,
            outline=BORDER, font=("Helvetica", 10),
        )
        self.save_weekly_goal_button.pack(side="left")

        summary = tk.Frame(panel, bg=SURFACE)
        summary.pack(fill="x", pady=(17, 12))
        self.stats_summary_inner = tk.Frame(summary, bg=SURFACE)
        self.stats_summary_inner.pack(anchor="center")

        streak_frame = RoundedPanel(
            self.stats_summary_inner, fill=GREEN_SOFT, height=74, padding=8
        )
        streak_frame.pack(side="left", padx=4)
        tk.Label(
            streak_frame.content, text="ТЕКУЩАЯ СЕРИЯ",
            bg=GREEN_SOFT, fg=MUTED, font=("Helvetica", 8, "bold"),
        ).pack(anchor="center", pady=(1, 3))
        self.streak_value_label = tk.Label(
            streak_frame.content, text="0 дней", bg=GREEN_SOFT, fg=TEXT,
            font=("Helvetica", 16, "bold"),
        )
        self.streak_value_label.pack(anchor="center")

        weekly_frame = RoundedPanel(
            self.stats_summary_inner, fill="#F0F4ED", height=74, padding=8
        )
        weekly_frame.pack(side="left", padx=4)
        tk.Label(
            weekly_frame.content, text="ФОКУС ЗА БУДНИ",
            bg="#F0F4ED", fg=MUTED, font=("Helvetica", 8, "bold"),
        ).pack(anchor="center", pady=(1, 3))
        self.weekly_total_label = tk.Label(
            weekly_frame.content, text="0 мин", bg="#F0F4ED", fg=TEXT,
            font=("Helvetica", 16, "bold"),
        )
        self.weekly_total_label.pack(anchor="center")

        lifetime_frame = RoundedPanel(
            self.stats_summary_inner, fill="#EAF1E8", height=74, padding=8
        )
        lifetime_frame.pack(side="left", padx=4)
        tk.Label(
            lifetime_frame.content, text="ВСЕГО ФОКУСА",
            bg="#EAF1E8", fg=MUTED, font=("Helvetica", 8, "bold"),
        ).pack(anchor="center", pady=(1, 3))
        self.total_focus_label = tk.Label(
            lifetime_frame.content, text="0 мин", bg="#EAF1E8", fg=TEXT,
            font=("Helvetica", 16, "bold"),
        )
        self.total_focus_label.pack(anchor="center")
        self.clear_total_button = RoundedButton(
            lifetime_frame.content, "Очистить", self.clear_total_focus,
            width=76, height=22, fill="#F0F3ED", hover_fill="#E7EDE3",
            foreground=MUTED, font=("Helvetica", 8), outline=BORDER,
        )
        self.clear_total_button.pack(anchor="center", pady=(3, 0))

        self.weekly_goal_progress = tk.Canvas(
            panel, height=12, bg=SURFACE, highlightthickness=0, bd=0
        )
        self.weekly_goal_progress.pack(fill="x", pady=(0, 5))
        self.weekly_progress_label = tk.Label(
            panel, text="", bg=SURFACE, fg=MUTED, font=("Helvetica", 9)
        )
        self.weekly_progress_label.pack(anchor="w")
        self.weekly_rating_label = tk.Label(
            panel, text="Рейтинг недели · 0",
            bg=SURFACE, fg=GREEN, font=("Helvetica", 10, "bold"),
        )
        self.weekly_rating_label.pack(anchor="w", pady=(7, 0))
        self.weekly_fruits_label = tk.Label(
            panel, text="Урожай: пока нет плодов",
            bg=SURFACE, fg=MUTED, font=("Helvetica", 9),
            wraplength=380, justify="left",
        )
        self.weekly_fruits_label.pack(anchor="w", pady=(2, 0))

        tk.Label(
            panel,
            text="Фокус по дням · выходные считаются бонусом",
            bg=SURFACE, fg=TEXT, font=("Helvetica", 11, "bold"),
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
        stability_row.pack(fill="x", pady=(10, 0))
        tk.Label(
            stability_row, text="Стабильность будней", bg=SURFACE, fg=TEXT,
            font=("Helvetica", 10, "bold"),
        ).pack(side="left")
        self.stability_value_label = tk.Label(
            stability_row, text="—", bg=SURFACE, fg=GREEN,
            font=("Helvetica", 11, "bold"),
        )
        self.stability_value_label.pack(side="right")

        self.stats_report_page = tk.Frame(self.stats_content, bg=BACKGROUND)
        self._build_week_report_page()
        self.stats_report_page.pack_forget()
        self.stats_help_page = tk.Frame(self.stats_content, bg=BACKGROUND)
        self._build_help_page()
        self.stats_help_page.pack_forget()
        self._stats_panel_shell = panel_shell
        self._stats_summary_frame = summary
        summary.bind("<Configure>", self._resize_stats_summary)
        self.root.after_idle(self._resize_stats_summary)
        self._refresh_statistics()
        self._update_stats_tabs()

    def _resize_stats_summary(self, event: tk.Event | None = None) -> None:
        available_width = (
            event.width if event is not None
            else self._stats_summary_frame.winfo_width()
        )
        available = max(360, available_width - 16)
        widths = (
            min(154, int(available * 0.29)),
            min(194, int(available * 0.38)),
            min(154, int(available * 0.29)),
        )
        for widget, width in zip(
            self.stats_summary_inner.winfo_children(), widths
        ):
            widget.configure(width=width)
        self.stats_summary_inner.configure(
            width=sum(widths) + 24
        )

    def _week_is_complete(self, week_start: date) -> bool:
        return week_start + timedelta(days=6) < date.today()

    def _update_stats_tabs(self) -> None:
        complete = self._week_is_complete(self.stats_week_start)
        if complete:
            if not self.report_tab_button.winfo_manager():
                self.report_tab_button.pack(side="left")
        else:
            self.report_tab_button.pack_forget()
            if self.stats_mode == "report":
                self._set_stats_mode("week")
        self.week_tab_button.set_state(
            "disabled" if self.stats_mode == "week" else "normal"
        )
        self.report_tab_button.set_state(
            "disabled" if self.stats_mode == "report" else "normal"
        )
        if not self.help_tab_button.winfo_manager():
            self.help_tab_button.pack(side="left")
        self.help_tab_button.set_state(
            "disabled" if self.stats_mode == "help" else "normal"
        )

    def _set_stats_mode(self, mode: str) -> None:
        if mode == "report" and not self._week_is_complete(self.stats_week_start):
            return
        if mode not in {"week", "report", "help"}:
            return
        self.stats_mode = mode
        if mode == "help":
            self._stats_panel_shell.pack_forget()
            self.stats_report_page.pack_forget()
            self.stats_help_page.pack(fill="x", expand=True)
            self.stats_week_nav.pack_forget()
        elif mode == "report":
            self.stats_help_page.pack_forget()
            self.stats_week_nav.pack(
                fill="x", pady=(0, 12), before=self.stats_tabs
            )
            self._stats_panel_shell.pack_forget()
            self.stats_report_page.pack(fill="x", expand=True)
            self._refresh_week_report()
        else:
            self.stats_help_page.pack_forget()
            self.stats_report_page.pack_forget()
            self.stats_week_nav.pack(
                fill="x", pady=(0, 12), before=self.stats_tabs
            )
            self._stats_panel_shell.pack(fill="both", expand=True)
            self._refresh_statistics()
        self._update_stats_tabs()
        self.main_scroll_canvas.yview_moveto(0)
        self.root.after_idle(self._update_main_scrollregion)

    def _build_help_page(self) -> None:
        page = self.stats_help_page
        panel = tk.Frame(
            page, bg=SURFACE, padx=18, pady=18,
            highlightbackground=BORDER, highlightthickness=1,
        )
        panel.pack(fill="x")
        tk.Label(
            panel, text="Как работает выращивание",
            bg=SURFACE, fg=TEXT, font=("Helvetica", 17, "bold"),
        ).pack(anchor="w", pady=(0, 12))

        instructions = (
            ("1. Выбери породу",
             "Породу можно менять в любой момент, даже если дерево уже растёт. "
             "Накопленные часы не теряются. Порода закрепляется за деревом, "
             "когда ты забираешь взрослое дерево в коллекцию."),
            ("2. Вырасти дерево",
             "На одно дерево нужно 8 часов активного фокуса. Паузы и время, "
             "когда приложение закрыто, в рост не засчитываются. После 8 часов "
             "нажми «Забрать дерево» — оно появится в коллекции."),
            ("3. Получай урожай",
             "Каждое дерево в коллекции накапливает собственное время фокуса. "
             "Одна активная сессия продвигает урожай каждого собранного дерева. "
             "Когда интервал породы завершится, дерево даст урожай и очки."),
        )
        for heading, explanation in instructions:
            tk.Label(
                panel, text=heading, bg=SURFACE, fg=GREEN,
                font=("Helvetica", 10, "bold"),
            ).pack(anchor="w", pady=(4, 2))
            tk.Label(
                panel, text=explanation, bg=SURFACE, fg=MUTED,
                font=("Helvetica", 9), justify="left", anchor="w",
                wraplength=440,
            ).pack(fill="x", anchor="w", pady=(0, 4))

        tk.Label(
            panel, text="Интервалы урожая",
            bg=SURFACE, fg=TEXT, font=("Helvetica", 11, "bold"),
        ).pack(anchor="w", pady=(12, 5))
        for culture in TREE_CULTURE_ORDER:
            row = tk.Frame(panel, bg="#F7FAF5", padx=9, pady=7)
            row.pack(fill="x", pady=3)
            tk.Label(
                row, text=culture.label, bg="#F7FAF5", fg=TEXT,
                font=("Helvetica", 9, "bold"), width=9, anchor="w",
            ).pack(side="left", anchor="nw")
            tk.Label(
                row, text=culture.description(), bg="#F7FAF5", fg=MUTED,
                font=("Helvetica", 9), justify="left", anchor="w",
                wraplength=380,
            ).pack(side="left", fill="x", expand=True)

        tk.Label(
            panel,
            text="После 40 часов активного фокуса уже собранное дерево становится "
                 "золотым и перестаёт давать обычные плоды. Начиная со следующей "
                 "полной календарной недели оно приносит +1 очко за неделю. "
                 "Если в коллекции несколько деревьев, каждое из них получает "
                 "одно и то же активное время фокуса.",
            bg=SURFACE, fg=MUTED, font=("Helvetica", 9),
            justify="left", anchor="w", wraplength=440,
        ).pack(fill="x", anchor="w", pady=(12, 0))

    def _build_week_report_page(self) -> None:
        page = self.stats_report_page
        tk.Label(
            page,
            text="Итоги завершённой недели",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Helvetica", 18, "bold"),
        ).pack(anchor="w", pady=(4, 3))
        self.report_intro_label = tk.Label(
            page,
            text="Главный результат — понедельник–пятница. Суббота и воскресенье "
                 "добавляются как бонус и не влияют на выполнение основной цели.",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Helvetica", 10),
            justify="left",
            wraplength=650,
        )
        self.report_intro_label.pack(anchor="w", pady=(0, 12))
        page.bind("<Configure>", self._resize_week_report_labels)

        self.report_weekday_total = tk.Label(
            page, text="", bg=BACKGROUND, fg=TEXT,
            font=("Helvetica", 15, "bold"), justify="left",
        )
        self.report_weekday_total.pack(anchor="w", pady=3)
        self.report_weekday_average = tk.Label(
            page, text="", bg=BACKGROUND, fg=TEXT,
            font=("Helvetica", 11), justify="left",
        )
        self.report_weekday_average.pack(anchor="w", pady=3)
        self.report_variability = tk.Label(
            page, text="", bg=BACKGROUND, fg=TEXT,
            font=("Helvetica", 11), justify="left",
        )
        self.report_variability.pack(anchor="w", pady=3)
        self.report_goal = tk.Label(
            page, text="", bg=BACKGROUND, fg=TEXT,
            font=("Helvetica", 11, "bold"), justify="left",
        )
        self.report_goal.pack(anchor="w", pady=3)
        self.report_weekend = tk.Label(
            page, text="", bg=BACKGROUND, fg=GREEN,
            font=("Helvetica", 11, "bold"), justify="left",
        )
        self.report_weekend.pack(anchor="w", pady=3)

        annual = RoundedPanel(page, fill=GREEN_SOFT, height=112, padding=13)
        annual.pack(fill="x", pady=(12, 8))
        tk.Label(
            annual.content, text="ЕСЛИ ТАК ПРОХОДИТ КАЖДАЯ НЕДЕЛЯ",
            bg=GREEN_SOFT, fg=MUTED, font=("Helvetica", 8, "bold"),
        ).pack(anchor="w")
        self.report_annual = tk.Label(
            annual.content, text="", bg=GREEN_SOFT, fg=TEXT,
            font=("Helvetica", 13, "bold"), justify="left",
        )
        self.report_annual.pack(anchor="w", pady=(5, 0))

        self.report_suggested_goal = tk.Label(
            page, text="", bg=BACKGROUND, fg=TEXT,
            font=("Helvetica", 11), justify="left", wraplength=650,
        )
        self.report_suggested_goal.pack(anchor="w", pady=(8, 4))
        self.report_tree_rating = tk.Label(
            page, text="", bg=BACKGROUND, fg=GREEN,
            font=("Helvetica", 11, "bold"), justify="left", wraplength=650,
        )
        self.report_tree_rating.pack(anchor="w", pady=(6, 4))

    def _resize_week_report_labels(self, event: tk.Event) -> None:
        wrap = max(220, event.width - 20)
        for label in (
            self.report_intro_label,
            self.report_variability,
            self.report_goal,
            self.report_weekend,
            self.report_suggested_goal,
            self.report_tree_rating,
        ):
            label.configure(wraplength=wrap)

    def _refresh_week_report(self) -> None:
        if not self._week_is_complete(self.stats_week_start):
            return
        report = self.storage.completed_week_report(self.stats_week_start)
        fmt = format_short_duration
        deviation = int(report["weekday_deviation"] or 0)
        deviation_text = (
            f"+{fmt(deviation)} сверх плана" if deviation >= 0
            else f"−{fmt(abs(deviation))} до плана"
        )
        self.report_weekday_total.configure(
            text=f"Фокус по будням: {fmt(int(report['weekday_total']))}"
        )
        self.report_weekday_average.configure(
            text=f"Среднее за будний день: {fmt(int(report['weekday_average']))}"
        )
        self.report_variability.configure(
            text=f"Среднее абсолютное отклонение: {fmt(int(report['weekday_mean_deviation']))} · "
                 f"Стандартное отклонение: {fmt(int(report['weekday_stddev']))}"
        )
        self.report_goal.configure(
            text=f"{deviation_text} · {int(report['weekday_target_percent'] or 0)}% от цели"
        )
        self.report_weekend.configure(
            text=f"Бонус выходных: +{fmt(int(report['weekend_bonus']))}"
        )
        self.report_annual.configure(
            text=f"{int(report['annual_seconds']) // 3600:,} часов в год · "
                 f"{report['annual_eight_hour_days']} восьмичасовых дней · "
                 f"{report['annual_forty_hour_weeks']} рабочих недель".replace(",", " ")
        )
        suggestion = report["suggested_weekly_goal"]
        if suggestion is None:
            suggestion_text = (
                "Рекомендация по новой цели появится после накопления истории "
                "нескольких завершённых недель."
            )
        else:
            suggestion_text = (
                f"Следующая ориентировочная цель на будни: {fmt(int(suggestion))}. "
                "Она примерно на 10% выше среднего результата последних недель."
            )
        self.report_suggested_goal.configure(text=suggestion_text)
        rewards = self.storage.weekly_tree_rewards(self.stats_week_start)
        self.report_tree_rating.configure(
            text=f"Рейтинг деревьев за неделю: {rewards['rating']} "
                 f"(плоды: {rewards['fruit_points']} · золотые деревья: "
                 f"+{rewards['golden_points']})"
        )

    def _legend_item(self, parent: tk.Widget, color: str, label: str) -> None:
        swatch = tk.Canvas(parent, width=12, height=12, bg=SURFACE, highlightthickness=0)
        swatch.pack(side="left", padx=(0, 5))
        swatch.create_oval(1, 1, 11, 11, fill=color, outline="")
        tk.Label(
            parent, text=label, bg=SURFACE, fg=MUTED, font=("Helvetica", 9)
        ).pack(side="left", padx=(0, 12))

    def _close_statistics(self) -> None:
        self.show_main()

    def _change_stats_week(self, delta: int) -> None:
        current_week = self.storage.week_start()
        candidate = self.stats_week_start + timedelta(days=7 * delta)
        if candidate > current_week:
            return
        self.stats_week_start = candidate
        self._stats_follow_current_week = candidate == current_week
        self._update_stats_tabs()
        self._refresh_statistics()

    def save_weekly_goal(self) -> None:
        raw_value = self.weekly_goal_entry.get().strip()
        if not raw_value.isdecimal():
            self.weekly_goal_entry.set_invalid(True)
            return
        minutes = int(raw_value)
        if not 1 <= minutes <= 10080:
            self.weekly_goal_entry.set_invalid(True)
            return
        try:
            self.storage.set_weekly_goal_seconds(
                minutes * 60, self.stats_week_start
            )
            self.weekly_goal_entry.set_invalid(False)
            self.weekly_goal_entry.set_value("")
            self.weekly_goal_label.configure(
                text=f"Цель на будни · сейчас {minutes} мин"
            )
            self.root.focus_set()
            self._refresh_statistics()
        except Exception as exc:
            logging.exception("Could not save weekly goal")
            messagebox.showerror(
                "Цель на неделю",
                f"Не удалось сохранить цель: {exc}",
                parent=self.root,
            )

    def _refresh_statistics(self) -> None:
        if self._stats_window is None or not self._stats_window.winfo_exists():
            return
        start = self.stats_week_start
        end = start + timedelta(days=6)
        self.stats_week_label.configure(
            text=f"{start.strftime('%d.%m.%Y')} — {end.strftime('%d.%m.%Y')}"
        )
        selected_goal_minutes = self.storage.weekly_goal_seconds(start) // 60
        self.weekly_goal_label.configure(
            text=f"Цель на будни · сейчас {selected_goal_minutes} мин"
        )
        days = self.storage.weekly_stats(start)
        weekday_total = sum(int(item["focus_seconds"]) for item in days[:5])
        weekend_bonus = sum(int(item["focus_seconds"]) for item in days[5:])
        goal = self.storage.weekly_goal_seconds(start)
        percent = int(weekday_total * 100 / goal) if goal else 0

        self.streak_value_label.configure(
            text=format_streak(self.storage.current_streak())
        )
        self.weekly_total_label.configure(text=format_short_duration(weekday_total))
        live_delta = 0
        if self.session_id is not None and self.timer.is_running:
            live_delta = max(0, self.timer.elapsed_seconds() - self.session_saved_seconds)
        self.total_focus_label.configure(
            text=format_short_duration(
                self.storage.all_recorded_focus_seconds() + live_delta
            )
        )
        self.weekly_progress_label.configure(
            text=(
                f"Будни: {format_short_duration(weekday_total)} из "
                f"{format_short_duration(goal)} · {percent}%"
                f"   |   Выходные: +{format_short_duration(weekend_bonus)} бонус"
            )
        )
        self.weekly_goal_ratio = min(1.0, weekday_total / goal) if goal else 0.0
        self._draw_weekly_progress()

        rewards = self.storage.weekly_tree_rewards(start)
        self.weekly_rating_label.configure(
            text=f"Рейтинг недели · {rewards['rating']} очков"
        )
        fruit_counts = rewards["fruit_counts"]
        point_breakdown = rewards["fruit_point_breakdown"]
        if fruit_counts:
            fruit_text = " · ".join(
                f"{TREE_SPECIES_LABELS.get(kind, kind)}: {count} "
                f"{TREE_FRUIT_LABELS.get(kind, 'плодов')} "
                f"(+{int(point_breakdown.get(kind, 0))})"
                for kind, count in sorted(fruit_counts.items())
            )
        else:
            fruit_text = "Пока нет собранного урожая"
        if int(rewards["golden_points"]):
            fruit_text += f" · Золотые деревья: +{rewards['golden_points']}"
        self.weekly_fruits_label.configure(
            text=f"Урожай за неделю: {fruit_text}"
        )

        stability = self.storage.weekday_stability(start)
        self.stability_value_label.configure(
            text="—" if stability is None else f"{stability}%"
        )
        self._draw_week_chart()
        self._update_stats_tabs()
        if self.stats_mode == "report":
            self._refresh_week_report()

    def _draw_weekly_progress(self) -> None:
        if not hasattr(self, "weekly_goal_progress"):
            return
        width = max(1, self.weekly_goal_progress.winfo_width())
        height = max(1, self.weekly_goal_progress.winfo_height())
        self.weekly_goal_progress.delete("all")
        self.weekly_goal_progress._pill_images = []
        draw_pill(self.weekly_goal_progress, 0, 0, width, height, BAR_BACKGROUND)
        fill_width = width * getattr(self, "weekly_goal_ratio", 0.0)
        if fill_width > 0:
            draw_pill(self.weekly_goal_progress, 0, 0, fill_width, height, BAR_FILL)

    def _draw_week_chart(self) -> None:
        if not hasattr(self, "week_chart") or not self.week_chart.winfo_exists():
            return
        canvas = self.week_chart
        canvas.delete("all")
        canvas._pill_images = []
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        draw_rounded_rectangle(
            canvas, 1, 1, width - 1, height - 1, "#FBFCF9",
            "chart_background", radius=14, outline=BORDER, outline_width=1,
        )

        days = self.storage.weekly_stats(self.stats_week_start)
        max_value = max(
            [int(d["goal_seconds"]) for d in days[:5]]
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
            goal_seconds = int(item["goal_seconds"]) if index < 5 else 0
            focus_seconds = int(item["focus_seconds"])
            goal_h = chart_height * goal_seconds / max_value
            focus_h = chart_height * focus_seconds / max_value
            base_y = top + chart_height
            if goal_seconds:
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
            goal_text = (
                format_short_duration(goal_seconds) if index < 5 else "бонус"
            )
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
