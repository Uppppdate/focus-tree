"""Download and cache openly licensed tree photographs from Wikimedia Commons.

Photos are downloaded once into the user's FocusTree application-support folder.
The app keeps working offline with cached files and can fall back to local artwork
when a download is unavailable.
"""

from __future__ import annotations

import io
import logging
import queue
import threading
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image, ImageOps


TREE_PHOTO_SOURCES = {
    "oak": {
        "url": (
            "https://upload.wikimedia.org/wikipedia/commons/thumb/f/f4/"
            "Tukes_Valley_Middle_School_Old_Oak_Tree.jpg/"
            "960px-Tukes_Valley_Middle_School_Old_Oak_Tree.jpg"
        ),
        "title": "Tukes Valley Middle School Old Oak Tree.jpg",
        "author": "Ryedilley",
        "license": "CC0 1.0",
        "source": "https://commons.wikimedia.org/wiki/File:Tukes_Valley_Middle_School_Old_Oak_Tree.jpg",
    },
    "pine": {
        "url": (
            "https://upload.wikimedia.org/wikipedia/commons/thumb/c/cd/"
            "Pine_Tree.JPG/960px-Pine_Tree.JPG"
        ),
        "title": "Pine Tree.JPG",
        "author": "Belinda",
        "license": "CC0 1.0",
        "source": "https://commons.wikimedia.org/wiki/File:Pine_Tree.JPG",
    },
    "spruce": {
        "url": (
            "https://upload.wikimedia.org/wikipedia/commons/2/27/"
            "Spruce_tree.jpg"
        ),
        "title": "Spruce tree.jpg",
        "author": "Rosendahl",
        "license": "Public domain",
        "source": "https://commons.wikimedia.org/wiki/File:Spruce_tree.jpg",
    },
    "apple": {
        "url": (
            "https://upload.wikimedia.org/wikipedia/commons/1/18/"
            "Apple_tree_Oulu_20040828.jpg"
        ),
        "title": "Apple tree Oulu 20040828.jpg",
        "author": "Estormiz",
        "license": "CC0 1.0",
        "source": "https://commons.wikimedia.org/wiki/File:Apple_tree_Oulu_20040828.jpg",
    },
    "pear": {
        "url": (
            "https://upload.wikimedia.org/wikipedia/commons/thumb/1/18/"
            "Ehrenbach%2C_pear_tree_top_with_fruit.jpg/"
            "1280px-Ehrenbach%2C_pear_tree_top_with_fruit.jpg"
        ),
        "title": "Ehrenbach, pear tree top with fruit.jpg",
        "author": "Gerda Arendt",
        "license": "CC0 1.0",
        "source": "https://commons.wikimedia.org/wiki/File:Ehrenbach,_pear_tree_top_with_fruit.jpg",
    },
    "cherry": {
        "url": (
            "https://upload.wikimedia.org/wikipedia/commons/thumb/7/7f/"
            "Wild_Cherry_tree.jpg/1280px-Wild_Cherry_tree.jpg"
        ),
        "title": "Wild Cherry tree.jpg",
        "author": "Iurieph",
        "license": "CC0 1.0",
        "source": "https://commons.wikimedia.org/wiki/File:Wild_Cherry_tree.jpg",
    },
}

MAX_DOWNLOAD_BYTES = 15 * 1024 * 1024
MAX_IMAGE_SIDE = 1600


def photo_path(cache_dir: Path, species: str) -> Path:
    """Return the stable cached JPEG path for a supported species."""
    if species not in TREE_PHOTO_SOURCES:
        raise ValueError(f"Unknown tree species: {species}")
    return cache_dir / f"{species}.jpg"


def load_cached_tree_photo(cache_dir: Path, species: str) -> Image.Image | None:
    """Load a cached photo, correcting orientation and returning an owned copy."""
    try:
        path = photo_path(cache_dir, species)
        if not path.is_file():
            return None
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail(
                (MAX_IMAGE_SIDE, MAX_IMAGE_SIDE),
                Image.Resampling.LANCZOS,
            )
            return image.copy()
    except (OSError, ValueError):
        logging.exception("Could not open cached %s tree photo", species)
        return None


def load_cached_tree_photos(cache_dir: Path) -> dict[str, Image.Image]:
    """Load every tree photo that is already present on this computer."""
    result: dict[str, Image.Image] = {}
    for species in TREE_PHOTO_SOURCES:
        image = load_cached_tree_photo(cache_dir, species)
        if image is not None:
            result[species] = image
    return result


def download_missing_tree_photos(
    cache_dir: Path,
    ready_queue: queue.Queue[str],
    stop_event: threading.Event,
) -> None:
    """Download missing images in a worker thread; never touches Tk widgets."""
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        logging.exception("Could not create Focus Tree photo cache")
        return

    for species, metadata in TREE_PHOTO_SOURCES.items():
        if stop_event.is_set():
            return
        destination = photo_path(cache_dir, species)
        if destination.is_file():
            continue
        request = Request(
            metadata["url"],
            headers={
                "User-Agent": "FocusTree/1.0 (personal macOS focus timer)",
                "Accept": "image/jpeg,image/png,image/*;q=0.8",
            },
        )
        temporary = destination.with_suffix(".jpg.part")
        try:
            with urlopen(request, timeout=12) as response:
                data = response.read(MAX_DOWNLOAD_BYTES + 1)
            if not data or len(data) > MAX_DOWNLOAD_BYTES:
                raise ValueError("Photo download is empty or exceeds the size limit")

            with Image.open(io.BytesIO(data)) as source:
                image = ImageOps.exif_transpose(source).convert("RGB")
                image.thumbnail(
                    (MAX_IMAGE_SIDE, MAX_IMAGE_SIDE),
                    Image.Resampling.LANCZOS,
                )
                image.save(temporary, format="JPEG", quality=88, optimize=True)

            temporary.replace(destination)
            ready_queue.put(species)
        except Exception:
            logging.warning(
                "Tree photo for %s could not be downloaded; using local artwork",
                species,
                exc_info=True,
            )
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                logging.debug("Could not remove incomplete photo download", exc_info=True)
