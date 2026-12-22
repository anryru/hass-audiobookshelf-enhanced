"""Tests for the local Audiobookshelf cover cache."""

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self, cast
from unittest.mock import patch

from custom_components.audiobookshelf_enhanced import cover_cache as cover_cache_module
from custom_components.audiobookshelf_enhanced.cover_cache import (
    COVER_URL_PREFIX,
    CoverCache,
    CoverRequest,
    cover_filename,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

COVER_PATH = "/metadata/items/item-1/cover.jpg"


class _FakeResponse:
    """Async context manager standing in for an aiohttp response."""

    def __init__(self, status: int, body: bytes) -> None:
        """Store the response the fake should return."""
        self.status = status
        self._body = body

    async def __aenter__(self) -> Self:
        """Enter the response context."""
        return self

    async def __aexit__(self, *args: object) -> None:
        """Exit the response context."""

    async def read(self) -> bytes:
        """Return the response body."""
        return self._body


class _FakeSession:
    """Record cover requests and return scripted responses."""

    def __init__(self, *statuses: int) -> None:
        """Initialize with the statuses to return in order."""
        self._statuses = list(statuses) or [200]
        self.calls: list[dict[str, Any]] = []

    def get(self, url: str, **kwargs: Any) -> _FakeResponse:
        """Return the next scripted response."""
        self.calls.append({"url": url, **kwargs})
        status = self._statuses.pop(0) if len(self._statuses) > 1 else self._statuses[0]
        return _FakeResponse(status, b"image-bytes" if status == 200 else b"")


class _FakeHass:
    """Run executor jobs inline so tests do not need Home Assistant."""

    async def async_add_executor_job(self, target: Any, *args: Any) -> Any:
        """Call the target immediately."""
        return target(*args)


def _cache(tmp_path: Path) -> CoverCache:
    """Build a cache against a temporary directory."""
    return CoverCache(
        cast("HomeAssistant", _FakeHass()),
        root=tmp_path,
        base_url="http://abs.local:13378",
        token="test-token",  # noqa: S106
    )


def test_cover_is_downloaded_once_and_reused_on_later_polls(
    tmp_path: Path,
) -> None:
    """A cache hit must not issue another HTTP request."""
    session = _FakeSession()
    request = CoverRequest("item-1", COVER_PATH)
    cache = _cache(tmp_path)

    with patch.object(
        cover_cache_module, "async_get_clientsession", return_value=session
    ):
        asyncio.run(cache.ensure_cached([request]))
        asyncio.run(cache.ensure_cached([request]))

    assert len(session.calls) == 1
    assert session.calls[0]["url"] == ("http://abs.local:13378/api/items/item-1/cover")
    assert session.calls[0]["headers"] == {"Authorization": "Bearer test-token"}
    assert (tmp_path / request.filename).read_bytes() == b"image-bytes"
    assert cache.local_url(COVER_PATH) == (f"{COVER_URL_PREFIX}/{request.filename}")


def test_existing_file_is_reused_after_a_restart(tmp_path: Path) -> None:
    """Covers left by a previous Home Assistant run are not re-downloaded."""
    request = CoverRequest("item-1", COVER_PATH)
    (tmp_path / request.filename).write_bytes(b"old-image")
    session = _FakeSession()
    cache = _cache(tmp_path)

    with patch.object(
        cover_cache_module, "async_get_clientsession", return_value=session
    ):
        asyncio.run(cache.ensure_cached([request]))

    assert session.calls == []
    assert (tmp_path / request.filename).read_bytes() == b"old-image"


def test_failed_download_is_retried_on_the_next_poll(tmp_path: Path) -> None:
    """A transient 500 must not permanently poison the cache."""
    session = _FakeSession(500, 200)
    request = CoverRequest("item-1", COVER_PATH)
    cache = _cache(tmp_path)

    with patch.object(
        cover_cache_module, "async_get_clientsession", return_value=session
    ):
        asyncio.run(cache.ensure_cached([request]))
        assert not (tmp_path / request.filename).exists()
        asyncio.run(cache.ensure_cached([request]))

    assert len(session.calls) == 2
    assert (tmp_path / request.filename).read_bytes() == b"image-bytes"


def test_shared_cover_path_is_downloaded_once(tmp_path: Path) -> None:
    """Two items referencing the same image share one cached file."""
    session = _FakeSession()
    requests = [
        CoverRequest("item-1", COVER_PATH),
        CoverRequest("item-2", COVER_PATH),
    ]
    cache = _cache(tmp_path)

    with patch.object(
        cover_cache_module, "async_get_clientsession", return_value=session
    ):
        asyncio.run(cache.ensure_cached(requests))

    assert len(session.calls) == 1


def test_missing_cover_path_has_no_url() -> None:
    """A book without a cover must not produce a dangling local URL."""
    cache = _cache(Path())
    assert cache.local_url(None) is None
    assert cache.local_url("") is None


def test_unknown_extension_falls_back_to_jpg() -> None:
    """An unexpected extension cannot escape the cache directory name."""
    assert cover_filename("/covers/image.bmp").endswith(".jpg")
    assert cover_filename("/covers/image.JPEG").endswith(".jpeg")
