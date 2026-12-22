"""Tests that the catalog is fetched without per-book requests."""

import asyncio
import json
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

from aioaudiobookshelf.schema.library import LibraryMediaType

from custom_components.audiobookshelf_enhanced.audiobook_shelf_data_update_coordinator import (  # noqa: E501
    AudiobookShelfDataUpdateCoordinator,
    OpenSessionsResponse,
)
from custom_components.audiobookshelf_enhanced.catalog import Catalog
from custom_components.audiobookshelf_enhanced.cover_cache import CoverRequest


def _items_payload(
    item_id: str,
    *,
    title: str,
    author: str,
    series: str,
    cover: str,
) -> bytes:
    """Build the minified items response for one book."""
    return json.dumps(
        {
            "total": 1,
            "limit": 0,
            "page": 0,
            "results": [
                {
                    "id": item_id,
                    "ino": "1",
                    "libraryId": "lib-1",
                    "folderId": "folder-1",
                    "path": f"/books/{item_id}",
                    "relPath": item_id,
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
                        "coverPath": cover,
                        "metadata": {
                            "title": title,
                            "genres": [],
                            "explicit": False,
                            "titleIgnorePrefix": title,
                            "authorName": author,
                            "authorNameLF": author,
                            "narratorName": "Narrator",
                            "seriesName": series,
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
    ).encode()


def _coordinator() -> AudiobookShelfDataUpdateCoordinator:
    """Build a coordinator with Home Assistant stubbed out."""
    with patch.object(
        AudiobookShelfDataUpdateCoordinator, "__init__", return_value=None
    ):
        coordinator = AudiobookShelfDataUpdateCoordinator(  # type: ignore[call-arg]
            MagicMock(), MagicMock(), 300, "http://abs", "token"
        )
    coordinator.api_url = "http://abs"
    coordinator.token = "api-key"  # noqa: S105
    coordinator.hass = MagicMock()
    cover_cache = MagicMock()
    cover_cache.local_url.side_effect = lambda path: (
        f"/local/covers/{path}" if path else None
    )
    cover_cache.ensure_cached = AsyncMock()
    coordinator._cover_cache = cover_cache  # noqa: SLF001
    coordinator._cover_task = None  # noqa: SLF001
    coordinator._pending_cover_requests = []  # noqa: SLF001
    return coordinator


def test_catalog_uses_one_items_request_per_book_library() -> None:
    """Fetch every library and progress record once, then return cover work."""
    coordinator = _coordinator()
    coordinator.libraries = cast(
        "list[Any]",
        [
            SimpleNamespace(id_="lib-1", media_type=LibraryMediaType.BOOK),
            SimpleNamespace(id_="lib-2", media_type=LibraryMediaType.BOOK),
            SimpleNamespace(id_="lib-3", media_type=LibraryMediaType.PODCAST),
        ],
    )
    responses = {
        "api/libraries/lib-1/items": _items_payload(
            "item-1",
            title="Dune",
            author="Frank Herbert",
            series="Dune #1",
            cover="/metadata/items/item-1/cover.jpg",
        ),
        "api/libraries/lib-2/items": _items_payload(
            "item-2",
            title="The Expanse",
            author="James S. A. Corey",
            series="The Expanse #1",
            cover="/metadata/items/item-2/cover.jpg",
        ),
    }
    calls: list[tuple[str, dict[str, int] | None]] = []

    async def _get(endpoint: str, params: dict[str, int] | None = None) -> bytes:
        """Record the call and return the canned items response."""
        calls.append((endpoint, params))
        return responses[endpoint]

    client = MagicMock()
    client._get = AsyncMock(side_effect=_get)  # noqa: SLF001
    client.get_my_user = AsyncMock(
        return_value=SimpleNamespace(
            media_progress=[
                SimpleNamespace(
                    library_item_id="item-1",
                    episode_id=None,
                    current_time=1800,
                )
            ]
        )
    )
    coordinator.get_client = AsyncMock(return_value=client)  # type: ignore[method-assign]

    session: Any = SimpleNamespace(
        library_item_id="session-item",
        cover_path="/session/cover.jpg",
    )
    catalog, cover_requests = asyncio.run(coordinator.library_catalog([session]))

    assert calls == [
        ("api/libraries/lib-1/items", {"minified": 1}),
        ("api/libraries/lib-2/items", {"minified": 1}),
    ]
    client.get_my_user.assert_awaited_once()
    assert set(catalog.authors) == {"Frank Herbert", "James S. A. Corey"}
    assert catalog.series["Dune"][0].progress_minutes == 30
    assert catalog.series["Dune"][0].cover_url == (
        "/local/covers//metadata/items/item-1/cover.jpg"
    )

    assert {request.cover_path for request in cover_requests} == {
        "/metadata/items/item-1/cover.jpg",
        "/metadata/items/item-2/cover.jpg",
        "/session/cover.jpg",
    }
    cover_cache = cast("MagicMock", coordinator._cover_cache)  # noqa: SLF001
    cover_cache.ensure_cached.assert_not_awaited()


def test_cover_downloads_are_scheduled_in_background() -> None:
    """Cover work must not hold the poll or Home Assistant setup open."""
    coordinator = _coordinator()
    cover_cache = cast("MagicMock", coordinator._cover_cache)  # noqa: SLF001
    hass = cast("Any", coordinator.hass)
    hass.async_create_background_task.side_effect = lambda target, _name: (
        asyncio.create_task(target)
    )

    async def _exercise() -> None:
        started = asyncio.Event()
        finish = asyncio.Event()

        async def _ensure(requests: Any) -> None:  # noqa: ARG001
            started.set()
            await finish.wait()

        cover_cache.ensure_cached = AsyncMock(side_effect=_ensure)
        coordinator._queue_covers(  # noqa: SLF001
            [CoverRequest("item-1", "/metadata/items/item-1/cover.jpg")]
        )
        await started.wait()
        assert coordinator._cover_task is not None  # noqa: SLF001
        assert not coordinator._cover_task.done()  # noqa: SLF001
        finish.set()
        await coordinator._cover_task  # noqa: SLF001

    asyncio.run(_exercise())

    assert coordinator._cover_task is None  # noqa: SLF001
    cover_cache.ensure_cached.assert_awaited_once()


def test_poll_returns_without_waiting_for_cover_downloads() -> None:
    """A first refresh that has covers to fetch still finishes immediately."""
    coordinator = _coordinator()
    coordinator.count_users = AsyncMock(  # type: ignore[method-assign]
        return_value=1
    )
    coordinator.count_users_online = AsyncMock(  # type: ignore[method-assign]
        return_value=1
    )
    coordinator.open_sessions = AsyncMock(  # type: ignore[method-assign]
        return_value=OpenSessionsResponse(sessions=[])
    )
    coordinator.count_auth_sessions = AsyncMock(  # type: ignore[method-assign]
        return_value=None
    )
    coordinator.library_stats = AsyncMock(  # type: ignore[method-assign]
        return_value={}
    )
    coordinator.library_catalog = AsyncMock(  # type: ignore[method-assign]
        return_value=(
            Catalog(authors={}, series={}, by_id={}),
            [CoverRequest("item-1", "/metadata/items/item-1/cover.jpg")],
        )
    )
    hass = cast("Any", coordinator.hass)
    hass.async_create_background_task.side_effect = lambda target, _name: (
        asyncio.create_task(target)
    )
    cover_cache = cast("MagicMock", coordinator._cover_cache)  # noqa: SLF001

    async def _exercise() -> None:
        started = asyncio.Event()
        finish = asyncio.Event()

        async def _ensure(requests: Any) -> None:  # noqa: ARG001
            started.set()
            await finish.wait()

        cover_cache.ensure_cached = AsyncMock(side_effect=_ensure)
        data = await coordinator._async_update_data()  # noqa: SLF001
        assert data["authors"] == {}
        await started.wait()
        assert coordinator._cover_task is not None  # noqa: SLF001
        assert not coordinator._cover_task.done()  # noqa: SLF001
        finish.set()
        await coordinator._cover_task  # noqa: SLF001

    asyncio.run(_exercise())
