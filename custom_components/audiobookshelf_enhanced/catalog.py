"""Build per-author and per-series data from Audiobookshelf library items."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Any

from aioaudiobookshelf.schema.library import (
    LibraryItemMinifiedBook,
    LibraryMediaType,
)

UNKNOWN_AUTHOR = "Unknown"
NO_SERIES = "No Series"


@dataclass(frozen=True, slots=True)
class BookSummary:
    """The subset of a book that the author and series sensors expose."""

    book_id: str
    title: str
    author: str
    narrator: str
    series: str
    cover_url: str | None
    duration_minutes: int
    progress_minutes: int

    def as_dict(self) -> dict[str, Any]:
        """Return the attribute shape used by the dashboard examples."""
        return {
            "title": self.title,
            "author": self.author,
            "narrator": self.narrator,
            "series": self.series,
            "cover_url": self.cover_url,
            "duration_minutes": self.duration_minutes,
            "progress_minutes": self.progress_minutes,
            "book_id": self.book_id,
        }


@dataclass(frozen=True, slots=True)
class Catalog:
    """Books grouped for the dynamic author and series sensors."""

    authors: dict[str, list[BookSummary]]
    series: dict[str, list[BookSummary]]
    by_id: dict[str, BookSummary]


def split_author_names(author_name: str) -> list[str]:
    """Split Audiobookshelf's comma-joined author list into sensor names."""
    names = [name.strip() for name in author_name.split(",") if name.strip()]
    return list(dict.fromkeys(names)) or [UNKNOWN_AUTHOR]


def split_series_names(series_name: str) -> list[str]:
    """Split Audiobookshelf's ``Name #1, Other #2`` series list."""
    names: list[str] = []
    for part in series_name.split(", "):
        # The API appends the sequence with " #"; the sequence itself can be
        # missing even when the series name is present.
        name = part.rsplit(" #", 1)[0].strip()
        if name:
            names.append(name)
    return list(dict.fromkeys(names)) or [NO_SERIES]


def build_catalog(
    items: Iterable[LibraryItemMinifiedBook],
    progress_seconds: Mapping[str, float],
    cover_url_for: Callable[[str | None], str | None],
) -> Catalog:
    """Group book summaries by author and by series."""
    authors: dict[str, list[BookSummary]] = {}
    series: dict[str, list[BookSummary]] = {}
    by_id: dict[str, BookSummary] = {}

    for item in items:
        if item.mediaType is not LibraryMediaType.BOOK:
            continue

        metadata = item.media.metadata
        author_name = metadata.author_name.strip()
        author_text = author_name or UNKNOWN_AUTHOR
        series_names = split_series_names(metadata.series_name)
        duration_seconds = item.media.duration or 0
        summary = BookSummary(
            book_id=item.id_,
            title=metadata.title or metadata.title_ignore_prefix or "Unknown",
            author=author_text,
            narrator=metadata.narrator_name or "Unknown",
            series=", ".join(series_names),
            cover_url=cover_url_for(item.media.cover_path),
            duration_minutes=round(duration_seconds / 60),
            progress_minutes=round(progress_seconds.get(item.id_, 0) / 60),
        )
        by_id[item.id_] = summary

        for author in split_author_names(author_text):
            authors.setdefault(author, []).append(summary)
        for series_name in series_names:
            series.setdefault(series_name, []).append(
                replace(summary, series=series_name)
            )

    return Catalog(
        authors={name: authors[name] for name in sorted(authors, key=str.casefold)},
        series={name: series[name] for name in sorted(series, key=str.casefold)},
        by_id=by_id,
    )
