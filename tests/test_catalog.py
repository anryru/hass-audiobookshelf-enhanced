"""Tests for grouping books into author and series sensors."""

import json
from types import SimpleNamespace
from typing import Any, cast

from aioaudiobookshelf.schema.calls_library import LibraryItemsMinifiedResponse
from aioaudiobookshelf.schema.library import (
    LibraryItemMinifiedBook,
    LibraryMediaType,
)

from custom_components.audiobookshelf_enhanced.catalog import (
    NO_SERIES,
    UNKNOWN_AUTHOR,
    build_catalog,
)


def _book(  # noqa: PLR0913
    item_id: str,
    author: str = "Frank Herbert",
    series: str = "Dune #1",
    *,
    title: str = "Dune",
    narrator: str = "Scott Brick",
    duration: float = 3600,
    cover: str | None = "/metadata/items/item-1/cover.jpg",
) -> Any:
    """Build the minimal shape build_catalog reads from a library item."""
    return SimpleNamespace(
        id_=item_id,
        mediaType=LibraryMediaType.BOOK,
        media=SimpleNamespace(
            cover_path=cover,
            duration=duration,
            metadata=SimpleNamespace(
                title=title,
                title_ignore_prefix=title,
                author_name=author,
                narrator_name=narrator,
                series_name=series,
            ),
        ),
    )


def _cover_url(cover_path: str | None) -> str | None:
    """Return a predictable local URL for a cover path."""
    return f"/local/covers/{cover_path}" if cover_path else None


def test_multi_author_and_multi_series_books_are_split() -> None:
    """Audiobookshelf joins both fields with commas; each name gets a sensor."""
    items = [
        cast(
            "LibraryItemMinifiedBook",
            _book(
                "item-1",
                author="Frank Herbert, Kevin J. Anderson",
                series="Dune #1, Prelude to Dune #2",
                duration=3660,
            ),
        ),
        cast(
            "LibraryItemMinifiedBook",
            _book("item-2", series="", title="Standalone"),
        ),
    ]

    catalog = build_catalog(items, {"item-1": 1800}, _cover_url)

    assert set(catalog.authors) == {
        "Frank Herbert",
        "Kevin J. Anderson",
    }
    assert len(catalog.authors["Frank Herbert"]) == 2
    assert len(catalog.authors["Kevin J. Anderson"]) == 1
    summary = catalog.authors["Frank Herbert"][0]
    assert summary.title == "Dune"
    assert summary.narrator == "Scott Brick"
    assert summary.series == "Dune, Prelude to Dune"
    assert summary.cover_url == "/local/covers//metadata/items/item-1/cover.jpg"
    assert summary.duration_minutes == 61
    assert summary.progress_minutes == 30

    assert set(catalog.series) == {"Dune", "Prelude to Dune", NO_SERIES}
    assert catalog.series["Dune"][0].series == "Dune"
    assert catalog.series["Prelude to Dune"][0].series == "Prelude to Dune"
    assert catalog.series[NO_SERIES][0].title == "Standalone"
    assert set(catalog.by_id) == {"item-1", "item-2"}


def test_unknown_author_and_no_cover_stay_addressable() -> None:
    """Empty metadata still produces a sensor and a book-list entry."""
    item = _book("item-1", author="", series="", cover=None)
    catalog = build_catalog([cast("LibraryItemMinifiedBook", item)], {}, _cover_url)

    assert UNKNOWN_AUTHOR in catalog.authors
    assert catalog.series[NO_SERIES][0].cover_url is None
    assert catalog.by_id["item-1"].author == UNKNOWN_AUTHOR


def test_podcast_items_are_ignored() -> None:
    """Author and series sensors are book metadata, not podcast metadata."""
    item = SimpleNamespace(mediaType=LibraryMediaType.PODCAST)
    catalog = build_catalog([cast("LibraryItemMinifiedBook", item)], {}, _cover_url)

    assert catalog.authors == {}
    assert catalog.series == {}
    assert catalog.by_id == {}


def test_response_payload_parses_into_a_catalog() -> None:
    """The exact minified item shape the API returns must still group."""
    payload = {
        "total": 1,
        "limit": 0,
        "page": 0,
        "results": [
            {
                "id": "item-1",
                "ino": "1",
                "libraryId": "lib-1",
                "folderId": "folder-1",
                "path": "/books/dune",
                "relPath": "dune",
                "isFile": True,
                "mtimeMs": 1,
                "ctimeMs": 1,
                "birthtimeMs": 1,
                "addedAt": 1,
                "updatedAt": 1,
                "isMissing": False,
                "isInvalid": False,
                "numFiles": 1,
                "size": 100,
                "mediaType": "book",
                "media": {
                    "coverPath": "/metadata/items/item-1/cover.jpg",
                    "metadata": {
                        "title": "Dune",
                        "subtitle": None,
                        "genres": [],
                        "publishedYear": None,
                        "publishedDate": None,
                        "publisher": None,
                        "description": None,
                        "isbn": None,
                        "asin": None,
                        "language": None,
                        "explicit": False,
                        "titleIgnorePrefix": "Dune",
                        "authorName": "Frank Herbert",
                        "authorNameLF": "Herbert, Frank",
                        "narratorName": "Scott Brick",
                        "seriesName": "Dune #1",
                    },
                    "numTracks": 1,
                    "numAudioFiles": 1,
                    "numChapters": 1,
                    "duration": 3600,
                    "size": 100,
                },
            }
        ],
    }
    parsed = LibraryItemsMinifiedResponse.from_json(json.dumps(payload).encode())
    item = cast("LibraryItemMinifiedBook", parsed.results[0])

    catalog = build_catalog([item], {"item-1": 60}, _cover_url)

    assert catalog.authors["Frank Herbert"][0].title == "Dune"
    assert catalog.series["Dune"][0].progress_minutes == 1
