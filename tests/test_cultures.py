from focus_tree.cultures import TREE_CULTURES, WEEKLY_CULTURE_LADDER, weekly_culture_progress


def test_six_cultures_have_the_requested_weekly_focus_levels() -> None:
    assert [culture.weekly_level_hours for culture in WEEKLY_CULTURE_LADDER] == [
        4, 8, 12, 16, 20, 24
    ]
    assert [culture.label for culture in WEEKLY_CULTURE_LADDER] == [
        "Дуб", "Сосна", "Ель", "Яблоня", "Груша", "Вишня"
    ]


def test_each_culture_has_a_distinct_fruit_interval_and_score() -> None:
    assert TREE_CULTURES["oak"].fruit_interval_seconds == 30 * 60
    assert TREE_CULTURES["apple"].fruit_interval_seconds == 2 * 60 * 60
    assert TREE_CULTURES["cherry"].fruit_interval_seconds == 16 * 60 * 60

    assert TREE_CULTURES["oak"].points_per_fruit == 1
    assert TREE_CULTURES["apple"].points_per_fruit == 20
    assert TREE_CULTURES["cherry"].fruits_per_harvest == 13
    assert TREE_CULTURES["cherry"].points_per_fruit == 70


def test_harvest_payouts_grow_superlinearly_at_weekly_levels() -> None:
    expected = {
        "oak": (8, 8),
        "pine": (8, 32),
        "spruce": (6, 60),
        "apple": (8, 160),
        "pear": (5, 240),
        "cherry": (13, 910),
    }
    for species, hours in zip(
        ("oak", "pine", "spruce", "apple", "pear", "cherry"),
        (4, 8, 12, 16, 20, 24),
    ):
        culture = TREE_CULTURES[species]
        assert culture.harvest_for_week(hours * 60 * 60) == expected[species]


def test_longest_crop_beats_any_single_shorter_crop_at_the_same_24_hours() -> None:
    cherry = TREE_CULTURES["cherry"].harvest_for_week(24 * 60 * 60)[1]
    shorter_payouts = [
        TREE_CULTURES[species].harvest_for_week(24 * 60 * 60)[1]
        for species in ("oak", "pine", "spruce", "apple", "pear")
    ]
    # Pear is the best shorter crop at 24 hours: 6 x 48 = 288 points.
    assert max(shorter_payouts) == 288
    assert cherry == 910
    assert cherry > max(shorter_payouts)


def test_cherry_also_beats_a_20_hour_pear_plus_four_hour_oak_mix() -> None:
    pear = TREE_CULTURES["pear"].harvest_for_week(20 * 60 * 60)[1]
    oak = TREE_CULTURES["oak"].harvest_for_week(4 * 60 * 60)[1]
    cherry = TREE_CULTURES["cherry"].harvest_for_week(24 * 60 * 60)[1]
    assert pear + oak == 248
    assert cherry > pear + oak


def test_culture_weekly_gate_holds_early_fruit_until_target_is_reached() -> None:
    apple = TREE_CULTURES["apple"]
    assert apple.harvest_for_week(15 * 60 * 60) == (0, 0)
    assert apple.harvest_for_week(16 * 60 * 60) == (8, 160)


def test_weekly_culture_progress_reports_the_next_milestone() -> None:
    progress = weekly_culture_progress(17 * 60 * 60)
    assert progress["level"] == 4
    assert progress["maximum"] == 6
    assert progress["current"].species == "apple"
    assert progress["next"].species == "pear"
    assert progress["remaining_seconds"] == 3 * 60 * 60


def test_weekly_culture_progress_caps_at_six_levels() -> None:
    progress = weekly_culture_progress(40 * 60 * 60)
    assert progress["level"] == 6
    assert progress["current"].species == "cherry"
    assert progress["next"] is None
    assert progress["remaining_seconds"] == 0



def test_cherry_beats_one_tree_of_each_shorter_crop_combined_at_24_hours() -> None:
    focus = 24 * 60 * 60
    shorter_total = sum(
        TREE_CULTURES[species].harvest_for_week(focus)[1]
        for species in ("oak", "pine", "spruce", "apple", "pear")
    )
    cherry = TREE_CULTURES["cherry"].harvest_for_week(focus)[1]

    assert shorter_total == 792
    assert cherry == 910
    assert cherry > shorter_total
