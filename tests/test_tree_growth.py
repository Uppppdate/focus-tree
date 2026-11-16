from focus_tree.tree import tree_split_depth


def test_tree_progress_reaches_six_branch_splits_at_eight_hours() -> None:
    assert tree_split_depth(0) == 0
    assert tree_split_depth(1) == 0
    assert tree_split_depth(2 * 60 * 60) == 1
    assert tree_split_depth(4 * 60 * 60) == 3
    assert tree_split_depth(8 * 60 * 60) == 6


def test_tree_split_depth_is_clamped_for_negative_and_overflow_values() -> None:
    assert tree_split_depth(-60) == 0
    assert tree_split_depth(10 * 60 * 60) == 6
