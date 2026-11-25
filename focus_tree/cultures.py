"""Weekly tree cultures and their focus-driven harvest economics.

A tree earns its first weekly harvest only after its culture's weekly focus
threshold is reached. Later fruits ripen at that culture's own interval.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TreeCulture:
    species: str
    label: str
    fruit_singular: str
    fruit_plural: str
    weekly_level_hours: int
    fruit_interval_seconds: int
    points_per_fruit: int
    fruits_per_harvest: int = 1

    @property
    def weekly_threshold_seconds(self) -> int:
        return self.weekly_level_hours * 60 * 60

    @property
    def initial_harvest_fruits(self) -> int:
        return (
            self.weekly_threshold_seconds // self.fruit_interval_seconds
        ) * self.fruits_per_harvest

    @property
    def initial_harvest_points(self) -> int:
        return self.initial_harvest_fruits * self.points_per_fruit

    def harvest_for_week(self, focus_seconds: int) -> tuple[int, int]:
        """Return (fruit count, rating points) for one tree this week."""
        seconds = max(0, int(focus_seconds))
        if seconds < self.weekly_threshold_seconds:
            return 0, 0
        harvests = seconds // self.fruit_interval_seconds
        fruits = harvests * self.fruits_per_harvest
        return fruits, fruits * self.points_per_fruit

    def description(self) -> str:
        interval_minutes = self.fruit_interval_seconds // 60
        if interval_minutes < 60:
            interval_text = f"{interval_minutes} мин"
        else:
            interval_hours = interval_minutes // 60
            interval_text = f"{interval_minutes // 60} ч"
        fruit_text = (
            f"{self.fruits_per_harvest} {self.fruit_plural}"
            if self.fruits_per_harvest > 1
            else f"1 {self.fruit_singular}"
        )
        points = self.points_per_fruit
        last_two = points % 100
        last_one = points % 10
        if 11 <= last_two <= 14:
            points_word = "очков"
        elif last_one == 1:
            points_word = "очко"
        elif last_one in (2, 3, 4):
            points_word = "очка"
        else:
            points_word = "очков"
        return (
            f"Первый урожай открывается после {self.weekly_level_hours} ч "
            f"фокуса за неделю · {fruit_text} каждые {interval_text} "
            f"активного фокуса · {points} {points_word} за плод. "
            f"На пороге недели: {self.initial_harvest_fruits} "
            f"{self.fruit_plural} = {self.initial_harvest_points} очков."
        )


TREE_CULTURES: dict[str, TreeCulture] = {
    "oak": TreeCulture(
        species="oak",
        label="Дуб",
        fruit_singular="жёлудь",
        fruit_plural="жёлудей",
        weekly_level_hours=4,
        fruit_interval_seconds=30 * 60,
        points_per_fruit=1,
    ),
    "pine": TreeCulture(
        species="pine",
        label="Сосна",
        fruit_singular="сосновая шишка",
        fruit_plural="сосновых шишек",
        weekly_level_hours=8,
        fruit_interval_seconds=60 * 60,
        points_per_fruit=4,
    ),
    "spruce": TreeCulture(
        species="spruce",
        label="Ель",
        fruit_singular="еловая шишка",
        fruit_plural="еловых шишек",
        weekly_level_hours=12,
        fruit_interval_seconds=2 * 60 * 60,
        points_per_fruit=10,
    ),
    "apple": TreeCulture(
        species="apple",
        label="Яблоня",
        fruit_singular="яблоко",
        fruit_plural="яблок",
        weekly_level_hours=16,
        fruit_interval_seconds=2 * 60 * 60,
        points_per_fruit=20,
    ),
    "pear": TreeCulture(
        species="pear",
        label="Груша",
        fruit_singular="груша",
        fruit_plural="груш",
        weekly_level_hours=20,
        fruit_interval_seconds=4 * 60 * 60,
        points_per_fruit=48,
    ),
    "cherry": TreeCulture(
        species="cherry",
        label="Вишня",
        fruit_singular="вишня",
        fruit_plural="вишен",
        weekly_level_hours=24,
        fruit_interval_seconds=16 * 60 * 60,
        points_per_fruit=70,
        fruits_per_harvest=13,
    ),
}

WEEKLY_CULTURE_LADDER: tuple[TreeCulture, ...] = tuple(
    sorted(TREE_CULTURES.values(), key=lambda culture: culture.weekly_level_hours)
)


def weekly_culture_progress(focus_seconds: int) -> dict[str, object]:
    """Describe the highest reached weekly culture level and the next one."""
    seconds = max(0, int(focus_seconds))
    reached = [
        culture
        for culture in WEEKLY_CULTURE_LADDER
        if seconds >= culture.weekly_threshold_seconds
    ]
    next_culture = (
        WEEKLY_CULTURE_LADDER[len(reached)]
        if len(reached) < len(WEEKLY_CULTURE_LADDER)
        else None
    )
    current = reached[-1] if reached else None
    return {
        "level": len(reached),
        "maximum": len(WEEKLY_CULTURE_LADDER),
        "current": current,
        "next": next_culture,
        "remaining_seconds": (
            max(0, next_culture.weekly_threshold_seconds - seconds)
            if next_culture is not None else 0
        ),
    }
