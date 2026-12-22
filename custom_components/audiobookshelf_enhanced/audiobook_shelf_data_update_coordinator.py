"""Module containing the data update coordinator the Audiobookshelf integration."""

import time
from dataclasses import dataclass
from datetime import timedelta
from logging import getLogger
from pathlib import Path
from typing import Annotated, Any

from aioaudiobookshelf import (
    AdminClient,
    SessionConfiguration,
    get_admin_client_by_token,
)
from aioaudiobookshelf.exceptions import (
    AbsAuthError,
    AbsError,
    BadUserError,
    NotFoundError,
)
from aioaudiobookshelf.schema import _BaseModel
from aioaudiobookshelf.schema.calls_library import LibraryItemsMinifiedResponse
from aioaudiobookshelf.schema.library import (
    Library,
    LibraryItemMinifiedBook,
    LibraryMediaType,
)
from aioaudiobookshelf.schema.session import PlaybackSession
from aioaudiobookshelf.schema.user import _UserBase
from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from mashumaro.types import Alias

from .catalog import Catalog, build_catalog
from .const import REQUEST_TIMEOUT
from .cover_cache import CoverCache, CoverRequest
from .sessions import build_session_summary

_LOGGER = getLogger(__name__)


@dataclass(kw_only=True)
class AllUsersResponse(_BaseModel):
    """AllUsersResponse."""

    users: list[_UserBase]


@dataclass(kw_only=True)
class UsersOnlineResponse(_BaseModel):
    """UsersOnlineResponse."""

    users_online: Annotated[list[_UserBase], Alias("usersOnline")]


@dataclass(kw_only=True)
class OpenSessionsResponse(_BaseModel):
    """OpenSessionsResponse."""

    sessions: Annotated[list[PlaybackSession], Alias("sessions")]

    def filter_active_sessions(
        self, max_idle_seconds: int = 120
    ) -> list[PlaybackSession]:
        """Filter sessions that have been updated recently."""
        # PlaybackSession carries no playing/paused flag, so how recently the
        # server last touched a session is the only signal the API offers for
        # telling active playback from a session someone left paused.
        #
        # Note this compares the Home Assistant host's clock against
        # updated_at, which the Audiobookshelf server stamps. A host running
        # more than max_idle_seconds ahead of the server sees every session as
        # idle and reports zero however many people are listening. There is no
        # server-supplied "now" anywhere in the response to compare against
        # instead, so the two clocks have to agree. A host running behind is
        # harmless: the difference goes negative and the session still counts.
        current_time_ms = int(time.time() * 1000)
        return [
            session
            for session in self.sessions
            if (current_time_ms - session.updated_at) < (max_idle_seconds * 1000)
        ]


@dataclass(kw_only=True)
class AuthSessionsResponse(_BaseModel):
    """AuthSessionsResponse."""

    total: int


@dataclass(kw_only=True)
class LibraryStats(_BaseModel):
    """LibraryStats."""

    total_authors: Annotated[int | None, Alias("totalAuthors")] = None
    total_genres: Annotated[int, Alias("totalGenres")]
    total_items: Annotated[int, Alias("totalItems")]
    total_size: Annotated[int, Alias("totalSize")]
    total_duration: Annotated[float, Alias("totalDuration")]
    total_audio_tracks: Annotated[int, Alias("numAudioTracks")]


class AudiobookShelfDataUpdateCoordinator(DataUpdateCoordinator):
    """Class to manage fetching Audiobookshelf data from the API."""

    _client: AdminClient | None = None
    _cover_cache: CoverCache | None = None
    api_url: str = ""

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        scan_interval: int,
        api_url: str,
        token: str,
    ) -> None:
        """Initialize."""
        self.api_url = api_url
        self.token = token
        self.libraries: list[Library] = []
        self.server_version: str | None = None
        self.user_names: dict[str, str] = {}
        self._cover_task: Any = None
        self._pending_cover_requests: list[CoverRequest] = []

        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name="audiobookshelf",
            update_interval=timedelta(seconds=scan_interval),
        )

    async def get_client(self) -> AdminClient:
        """Get the client to interact with the API."""
        if self._client is None:
            client_session = async_get_clientsession(self.hass)
            self._client = await get_admin_client_by_token(
                session_config=SessionConfiguration(
                    session=client_session,
                    url=self.api_url,
                    logger=_LOGGER,
                    pagination_items_per_page=30,
                    token=self.token,
                    timeout=REQUEST_TIMEOUT,
                ),
            )
            # /api/authorize is already called to build the client and its
            # response carries the server version, so this costs no extra
            # request. It is only refreshed when the client is rebuilt, which
            # is fine for something shown on the device page.
            self.server_version = self._client.server_settings.version
        return self._client

    async def async_refresh_server_version(self) -> str | None:
        """Re-read the server version by rebuilding the client."""
        # The version only arrives with /api/authorize, which is what building
        # the client does, so there is nowhere else to read it from without
        # relying on serverVersion in /status, which is undocumented. Dropping
        # the cached client is safe: anything mid-flight holds its own
        # reference, and the next call rebuilds.
        self._client = None
        await self.get_client()
        return self.server_version

    async def get_libraries(self) -> list[Library]:
        """Fetch library id list from API."""
        return await (await self.get_client()).get_all_libraries()  # type: ignore[no-any-return]

    async def count_users(self) -> int:
        """Fetch and count active users from API."""
        response_cls: type[AllUsersResponse] = AllUsersResponse
        client = await self.get_client()
        response = await client._get("api/users")  # noqa: SLF001
        users = response_cls.from_json(response).users
        # The same response also supplies usernames for the current-sessions
        # sensor. Keeping it here avoids a second /api/users call per poll.
        self.user_names = {user.id_: user.username for user in users}
        return len(users)

    async def open_sessions(self) -> OpenSessionsResponse:
        """Fetch open sessions from API."""
        # Fetched once per poll and used for both the open and recent counts.
        # Fetching twice made it possible for a session ending between the two
        # calls to report more recent sessions than open ones.
        client = await self.get_client()
        response = await client._get("api/sessions/open")  # noqa: SLF001
        return OpenSessionsResponse.from_json(response)

    async def count_auth_sessions(self) -> int | None:
        """Fetch and count auth sessions from API, None if server lacks endpoint."""
        client = await self.get_client()
        try:
            response = await client._get("api/me/sessions")  # noqa: SLF001
        except NotFoundError:  # endpoint requires Audiobookshelf v2.36.0 or newer
            return None
        return AuthSessionsResponse.from_json(response).total

    async def count_users_online(self) -> int:
        """Fetch and count users online from API."""
        client = await self.get_client()
        response = await client._get("api/users/online")  # noqa: SLF001
        users_online = UsersOnlineResponse.from_json(response).users_online
        return len(users_online)

    async def library_stats(self) -> dict[str, LibraryStats]:
        """Fetch library stats from API."""
        libraries = await self.get_libraries()
        client = await self.get_client()
        stats = {}
        for library in libraries:
            response = await client._get(f"api/libraries/{library.id_}/stats")  # noqa: SLF001
            stats[library.id_] = LibraryStats.from_json(response)
        # Kept so the sensor platform can name its entities without issuing a
        # second /api/libraries call of its own.
        self.libraries = libraries
        return stats

    @property
    def cover_cache(self) -> CoverCache:
        """Return the cover cache used by the catalog sensors."""
        if self._cover_cache is None:
            self._cover_cache = CoverCache(
                self.hass,
                root=Path(self.hass.config.path("www", "images", "abs_covers")),
                base_url=self.api_url,
                token=self.token,
            )
        return self._cover_cache

    async def library_catalog(
        self, sessions: list[PlaybackSession]
    ) -> tuple[Catalog, list[CoverRequest]]:
        """Fetch all books once and return the covers that should be cached."""
        client = await self.get_client()
        items: list[LibraryItemMinifiedBook] = []
        for library in self.libraries:
            if library.media_type is not LibraryMediaType.BOOK:
                continue
            response = await client._get(  # noqa: SLF001
                f"api/libraries/{library.id_}/items", {"minified": 1}
            )
            parsed = LibraryItemsMinifiedResponse.from_json(response)
            items.extend(
                item
                for item in parsed.results
                if isinstance(item, LibraryItemMinifiedBook)
            )

        # One /api/me response carries every progress record. The old
        # implementation asked /api/me/progress/{id} once per book, turning
        # each poll into hundreds of requests on a medium-sized library.
        user = await client.get_my_user()
        progress_seconds = {
            progress.library_item_id: progress.current_time
            for progress in user.media_progress
            if progress.episode_id is None and progress.current_time is not None
        }

        cache = self.cover_cache
        catalog = build_catalog(items, progress_seconds, cache.local_url)
        cover_requests = [
            CoverRequest(item.id_, item.media.cover_path)
            for item in items
            if item.media.cover_path
        ]
        # A book session's cover is usually the same file already requested
        # above. Only fetch a session cover separately when the item was not
        # in the book catalog, such as a podcast episode.
        catalog_cover_ids = {item.id_ for item in items if item.media.cover_path}
        cover_requests.extend(
            CoverRequest(session.library_item_id, session.cover_path)
            for session in sessions
            if session.cover_path and session.library_item_id not in catalog_cover_ids
        )
        return catalog, cover_requests

    def _queue_covers(self, cover_requests: list[CoverRequest]) -> None:
        """
        Queue cover downloads without blocking the current poll or setup.

        On the first poll a large library can have hundreds of covers. Awaiting
        them here made Home Assistant wait for the whole integration setup to
        finish before finishing startup; the sensor values do not need the
        image files to be written. The dashboard URLs stay valid either way,
        and the files appear as the background task progresses.
        """
        if not cover_requests:
            return
        self._pending_cover_requests.extend(cover_requests)
        if self._cover_task is None or self._cover_task.done():
            self._cover_task = self.hass.async_create_background_task(
                self._run_cover_downloads(), "audiobookshelf cover cache"
            )

    async def _run_cover_downloads(self) -> None:
        """Drain queued covers, including ones queued while downloading."""
        try:
            while self._pending_cover_requests:
                requests = self._pending_cover_requests
                self._pending_cover_requests = []
                await self.cover_cache.ensure_cached(requests)
        finally:
            self._cover_task = None

    def cancel_cover_downloads(self) -> None:
        """Stop the background cover task when the entry unloads."""
        if self._cover_task is not None:
            self._cover_task.cancel()
            self._cover_task = None
        self._pending_cover_requests.clear()

    def session_summaries(
        self, sessions: list[PlaybackSession], catalog: Catalog
    ) -> list[dict]:
        """Build the attributes for the current-sessions sensor."""
        summaries = []
        for session in sessions:
            book = catalog.by_id.get(session.library_item_id)
            cover_url = (
                book.cover_url
                if book is not None and book.cover_url
                else self.cover_cache.local_url(session.cover_path)
            )
            summaries.append(
                build_session_summary(
                    session,
                    self.user_names.get(session.user_id, "Unknown"),
                    cover_url,
                )
            )
        return summaries

    async def _async_update_data(self) -> dict:
        """Fetch data from API endpoint."""
        step = "users"
        try:
            count_users = await self.count_users()
            step = "users online"
            count_users_online = await self.count_users_online()
            step = "open sessions"
            open_sessions = await self.open_sessions()
            step = "auth sessions"
            count_auth_sessions = await self.count_auth_sessions()
            step = "library stats"
            library_stats = await self.library_stats()
            step = "library catalog"
            catalog, cover_requests = await self.library_catalog(open_sessions.sessions)
            self._queue_covers(cover_requests)
        except BadUserError as err:
            msg = "The Audiobookshelf API key must belong to an admin user"
            raise ConfigEntryAuthFailed(msg) from err
        except AbsAuthError as err:
            msg = "Authentication with Audiobookshelf failed"
            raise ConfigEntryAuthFailed(msg) from err
        except (AbsError, ClientError) as err:
            msg = f"Error fetching {step} from Audiobookshelf"
            raise UpdateFailed(msg) from err
        except (ValueError, LookupError) as err:
            # Every from_json call raises mashumaro's MissingField (LookupError)
            # or InvalidFieldValue (ValueError) on schema drift, and a non-JSON
            # body raises JSONDecodeError (ValueError). None of these are
            # AbsError or ClientError, so without this they escape as an
            # unhandled exception and log a traceback on every poll.
            msg = f"Unexpected response from Audiobookshelf fetching {step}"
            raise UpdateFailed(msg) from err
        else:
            data = {
                "count_users": count_users,
                "count_users_online": count_users_online,
                "count_open_sessions": len(open_sessions.sessions),
                "count_recent_sessions": len(open_sessions.filter_active_sessions()),
                "count_auth_sessions": count_auth_sessions,
                "library_stats": library_stats,
                "count_libraries": len(library_stats),
                "authors": catalog.authors,
                "series": catalog.series,
                "current_sessions": self.session_summaries(
                    open_sessions.sessions, catalog
                ),
            }
            # The catalog can hold hundreds of books; logging the whole data
            # dict here would flood the log on every poll.
            _LOGGER.debug(
                "Fetched Audiobookshelf data: users=%s, online=%s, "
                "open_sessions=%s, libraries=%s, authors=%s, series=%s",
                count_users,
                count_users_online,
                len(open_sessions.sessions),
                len(library_stats),
                len(catalog.authors),
                len(catalog.series),
            )
            return data
