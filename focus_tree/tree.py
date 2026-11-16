"""Pure tree-growth progression helpers shared by the UI and tests."""

TREE_GROWTH_SECONDS = 8 * 60 * 60
TREE_MAX_SPLITS = 6


def tree_split_depth(growth_seconds: int) -> int:
    """Map the eight-hour growth cycle to zero through six branch splits."""
    ratio = max(0.0, min(1.0, int(growth_seconds) / TREE_GROWTH_SECONDS))
    return min(TREE_MAX_SPLITS, int(ratio * (TREE_MAX_SPLITS + 1)))
