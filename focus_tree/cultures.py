"""Species-specific fruit intervals and rewards for collected Focus Tree trees."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TreeCulture:
    species: str
    label: str
    fruit_singular: str
    fruit_plural: str
    fruit_interval_seconds: int
    points_per_fruit: int
    fruits_per_harvest: int = 1

    @property
    def points_per_harvest(self) -> int:
        return self.fruits_per_harvest * self.points_per_fruit

    def harvest_from_progress(
        self, progress_seconds: int, added_focus_seconds: int
    ) -> tuple[int, int, int]:
        """Return (new fruit count, points, remainder toward the next harvest)."""
        total = max(0, int(progress_seconds)) + max(0, int(added_focus_seconds))
        harvests, remainder = divmod(total, self.fruit_interval_seconds)
        fruits = harvests * self.fruits_per_harvest
        return fruits, fruits * self.points_per_fruit, remainder

    def description(self) -> str:
        minutes = self.fruit_interval_seconds // 60
        interval = (
            f"{minutes} мин" if minutes < 60
            else f"{minutes // 60} ч"
        )
        fruit_text = (
            f"{self.fruits_per_harvest} {self.fruit_plural}"
            if self.fruits_per_harvest > 1
            else f"1 {self.fruit_singular}"
        )
        if self.fruits_per_harvest > 1:
            return (
                f"{fruit_text} каждые {interval} активного фокуса · "
                f"{self.points_per_fruit} очков за плод · "
                f"{self.points_per_harvest} очков за урожай."
            )
        return (
            f"{fruit_text} каждые {interval} активного фокуса · "
            f"{self.points_per_fruit} очков за плод."
        )


TREE_CULTURES: dict[str, TreeCulture] = {
    "oak": TreeCulture(
        species="oak",
        label="Дуб",
        fruit_singular="жёлудь",
        fruit_plural="жёлудей",
        fruit_interval_seconds=30 * 60,
        points_per_fruit=1,
    ),
    "pine": TreeCulture(
        species="pine",
        label="Сосна",
        fruit_singular="сосновая шишка",
        fruit_plural="сосновых шишек",
        fruit_interval_seconds=60 * 60,
        points_per_fruit=4,
    ),
    "spruce": TreeCulture(
        species="spruce",
        label="Ель",
        fruit_singular="еловая шишка",
        fruit_plural="еловых шишек",
        fruit_interval_seconds=2 * 60 * 60,
        points_per_fruit=10,
    ),
    "apple": TreeCulture(
        species="apple",
        label="Яблоня",
        fruit_singular="яблоко",
        fruit_plural="яблок",
        fruit_interval_seconds=2 * 60 * 60,
        points_per_fruit=20,
    ),
    "pear": TreeCulture(
        species="pear",
        label="Груша",
        fruit_singular="груша",
        fruit_plural="груш",
        fruit_interval_seconds=4 * 60 * 60,
        points_per_fruit=48,
    ),
    "cherry": TreeCulture(
        species="cherry",
        label="Вишня",
        fruit_singular="вишня",
        fruit_plural="вишен",
        fruit_interval_seconds=16 * 60 * 60,
        points_per_fruit=70,
        fruits_per_harvest=13,
    ),
}

TREE_CULTURE_ORDER: tuple[TreeCulture, ...] = tuple(TREE_CULTURES.values())
