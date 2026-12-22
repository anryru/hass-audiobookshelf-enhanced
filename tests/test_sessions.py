"""Tests for formatting playback sessions for the current-sessions sensor."""

from aioaudiobookshelf.schema.author import AuthorMinified
from aioaudiobookshelf.schema.book import BookMetadata
from aioaudiobookshelf.schema.podcast import PodcastMetadata
from aioaudiobookshelf.schema.series import SeriesSequence
from aioaudiobookshelf.schema.session import (
    DeviceInfo,
    PlaybackMethod,
    PlaybackSession,
)

from custom_components.audiobookshelf_enhanced.sessions import (
    build_session_summary,
    format_time,
)


def _session(
    *,
    metadata: BookMetadata | PodcastMetadata | None = None,
    duration: float = 3600,
    current_time: float = 1800,
) -> PlaybackSession:
    """Build a playback session with the fields the sensor reads."""
    return PlaybackSession(
        id_="session-1",
        user_id="user-1",
        library_id="lib-1",
        library_item_id="item-1",
        media_type="book",
        media_metadata=metadata
        or BookMetadata(
            title="Dune",
            genres=[],
            explicit=False,
            authors=[AuthorMinified(id_="author-1", name="Frank Herbert")],
            narrators=["Scott Brick"],
            series=[SeriesSequence(id_="series-1", name="Dune", sequence="1")],
        ),
        display_title="Dune",
        display_author="Frank Herbert",
        cover_path="/metadata/items/item-1/cover.jpg",
        duration=duration,
        play_method=PlaybackMethod.DIRECT_PLAY,
        media_player="web",
        device_info=DeviceInfo(
            device_id="device-1",
            client_name="web",
            client_version="2.36.0",
            manufacturer="Audiobookshelf",
            model="Chrome",
        ),
        server_version="2.36.0",
        date="2026-01-24",
        day_of_week="Saturday",
        time_listening=1800,
        start_time=0,
        current_time=current_time,
        started_at=1_700_000_000_000,
        updated_at=1_700_000_100_000,
    )


def test_session_summary_contains_dashboard_fields() -> None:
    """The attributes keep the names the Lovelace examples use."""
    summary = build_session_summary(_session(), "alice", "/local/cover.jpg")

    assert summary["username"] == "alice"
    assert summary["title"] == "Dune"
    assert summary["author"] == "Frank Herbert"
    assert summary["narrator"] == "Scott Brick"
    assert summary["series"] == "Dune"
    assert summary["cover_url"] == "/local/cover.jpg"
    assert summary["current_time_formatted"] == "00:30:00"
    assert summary["total_duration_formatted"] == "01:00:00"
    assert summary["progress_percentage"] == 50.0
    assert summary["progress_minutes"] == 30
    assert summary["device"] == "Chrome"
    assert summary["device_info"]["client_name"] == "web"
    assert summary["media_player"] == "web"
    assert summary["play_method"] == 0


def test_podcast_session_has_no_book_metadata() -> None:
    """Podcasts lack narrators and series, and must fall back cleanly."""
    metadata = PodcastMetadata(title="A Podcast", genres=[], explicit=False)
    summary = build_session_summary(
        _session(metadata=metadata, duration=0, current_time=0),
        "bob",
        None,
    )

    assert summary["narrator"] == "Unknown"
    assert summary["series"] == ""
    assert summary["progress_percentage"] == 0
    assert summary["cover_url"] is None


def test_format_time_handles_zero_and_negative_values() -> None:
    """A missing duration renders as 00:00:00 rather than raising."""
    assert format_time(0) == "00:00:00"
    assert format_time(3661) == "01:01:01"
    assert format_time(-5) == "00:00:00"
