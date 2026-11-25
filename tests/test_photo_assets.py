from pathlib import Path

import pytest
from PIL import Image

from focus_tree.photo_assets import (
    TREE_PHOTO_SOURCES,
    load_cached_tree_photo,
    photo_path,
)


def test_all_six_species_have_openly_licensed_photo_sources() -> None:
    assert set(TREE_PHOTO_SOURCES) == {
        "oak", "pine", "spruce", "apple", "pear", "cherry"
    }
    assert all(source["url"].startswith("https://upload.wikimedia.org/") for source in TREE_PHOTO_SOURCES.values())
    assert all(source["source"].startswith("https://commons.wikimedia.org/") for source in TREE_PHOTO_SOURCES.values())
    assert {source["license"] for source in TREE_PHOTO_SOURCES.values()} <= {
        "CC0 1.0", "Public domain"
    }
    assert {source["license"] for source in TREE_PHOTO_SOURCES.values()} <= {
        "CC0 1.0", "Public domain"
    }


def test_cached_photo_is_loaded_and_normalized(tmp_path: Path) -> None:
    path = photo_path(tmp_path, "oak")
    Image.new("RGB", (800, 400), "#658B62").save(path, format="JPEG")

    loaded = load_cached_tree_photo(tmp_path, "oak")

    assert loaded is not None
    assert loaded.mode == "RGB"
    assert loaded.size == (800, 400)


def test_missing_cached_photo_returns_none(tmp_path: Path) -> None:
    assert load_cached_tree_photo(tmp_path, "spruce") is None


def test_unknown_species_is_rejected_by_photo_path(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        photo_path(tmp_path, "maple")



def test_photo_cache_filename_tracks_source_revision(tmp_path: Path) -> None:
    assert photo_path(tmp_path, "oak").name == "oak_v2.jpg"
