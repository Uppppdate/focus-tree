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
