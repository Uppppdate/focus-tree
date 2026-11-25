from focus_tree.cultures import TREE_CULTURES, TREE_CULTURE_ORDER


def test_six_tree_cultures_have_their_own_harvest_intervals() -> None:
    assert [culture.label for culture in TREE_CULTURE_ORDER] == [
        "Дуб", "Сосна", "Ель", "Яблоня", "Груша", "Вишня"
    ]
    assert [culture.fruit_interval_seconds for culture in TREE_CULTURE_ORDER] == [
        30 * 60,
        60 * 60,
        2 * 60 * 60,
        2 * 60 * 60,
        4 * 60 * 60,
        16 * 60 * 60,
    ]


def test_each_culture_yields_its_own_fruit_and_points() -> None:
    expected = {
        "oak": (1, 1),
        "pine": (1, 4),
        "spruce": (1, 10),
        "apple": (1, 20),
        "pear": (1, 48),
        "cherry": (13, 910),
    }
    for species, culture in TREE_CULTURES.items():
        fruits, points, remainder = culture.harvest_from_progress(
            0, culture.fruit_interval_seconds
        )
        assert (fruits, points) == expected[species]
        assert remainder == 0


def test_progress_is_carried_until_the_next_harvest() -> None:
    apple = TREE_CULTURES["apple"]
    assert apple.harvest_from_progress(0, 90 * 60) == (0, 0, 90 * 60)
    assert apple.harvest_from_progress(90 * 60, 30 * 60) == (1, 20, 0)


def test_long_focus_can_produce_multiple_harvests_at_once() -> None:
    pear = TREE_CULTURES["pear"]
    assert pear.harvest_from_progress(0, 10 * 60 * 60) == (2, 96, 2 * 60 * 60)


def test_cherry_harvest_is_a_bunch_with_thirteen_paid_berries() -> None:
    cherry = TREE_CULTURES["cherry"]
    assert cherry.fruits_per_harvest == 13
    assert cherry.points_per_fruit == 70
    assert cherry.points_per_harvest == 910
    assert cherry.harvest_from_progress(0, 16 * 60 * 60) == (13, 910, 0)


def test_help_description_explains_first_harvest_after_collection() -> None:
    assert "каждые 30 мин активного фокуса" in TREE_CULTURES["oak"].description()
    description = TREE_CULTURES["cherry"].description()
    assert "13 вишен" in description
    assert "910 очков за урожай" in description
