from focus_tree.artwork import render_tree_stage


def test_each_tree_species_renders_a_mature_illustration() -> None:
    species = ("oak", "pine", "spruce", "apple", "pear", "cherry")
    images = {
        kind: render_tree_stage(144, 160, "mature", species=kind)
        for kind in species
    }

    assert all(image.size == (144, 160) for image in images.values())
    assert all(image.mode == "RGBA" for image in images.values())
    assert len({image.tobytes() for image in images.values()}) == len(species)


def test_each_tree_species_can_render_the_young_stage() -> None:
    for species in ("oak", "pine", "spruce", "apple", "pear", "cherry"):
        image = render_tree_stage(112, 128, "young", species=species)
        assert image.size == (112, 128)
        assert image.getchannel("A").getbbox() is not None


def test_unknown_species_falls_back_to_oak() -> None:
    oak = render_tree_stage(100, 120, "mature", species="oak")
    unknown = render_tree_stage(100, 120, "mature", species="unknown")
    assert oak.tobytes() == unknown.tobytes()



def test_golden_tree_uses_a_distinct_warm_tint() -> None:
    regular = render_tree_stage(120, 140, "mature", species="oak")
    golden = render_tree_stage(120, 140, "mature", species="oak", golden=True)
    assert regular.tobytes() != golden.tobytes()
    assert regular.getchannel("A").tobytes() == golden.getchannel("A").tobytes()



def test_mature_tree_models_are_narrower_than_their_height() -> None:
    for species in ("oak", "pine", "spruce", "apple", "pear", "cherry"):
        image = render_tree_stage(160, 180, "mature", species=species)
        bounds = image.getchannel("A").getbbox()
        assert bounds is not None
        model_width = bounds[2] - bounds[0]
        model_height = bounds[3] - bounds[1]
        assert model_width < model_height * 0.85


def test_fruit_appears_only_when_the_tree_has_earned_a_harvest() -> None:
    for species in ("oak", "pine", "spruce", "apple", "pear", "cherry"):
        empty = render_tree_stage(160, 180, "mature", species=species)
        harvested = render_tree_stage(
            160, 180, "mature", species=species, fruit_count=1
        )
        assert empty.tobytes() != harvested.tobytes()


def test_young_trees_do_not_show_collected_fruit_early() -> None:
    for species in ("oak", "pine", "spruce", "apple", "pear", "cherry"):
        young_empty = render_tree_stage(140, 160, "young", species=species)
        young_with_harvest = render_tree_stage(
            140, 160, "young", species=species, fruit_count=8
        )
        assert young_empty.tobytes() == young_with_harvest.tobytes()
