"""Module containing the data update coordinator the Audiobookshelf integration."""

import json
import time
import urllib.parse
from dataclasses import dataclass
from datetime import timedelta
from logging import getLogger
from pathlib import Path
from typing import Annotated


def write_file_sync(file_path: Path, data: bytes) -> None:
    """Write file synchronously in executor job."""
    with open(file_path, "wb") as f:
        f.write(data)


from homeassistant.const import CONF_TOKEN

from .const import DOMAIN

from aioaudiobookshelf import (
    AdminClient,
    SessionConfiguration,
    get_admin_client_by_token,
)
from aioaudiobookshelf.schema import _BaseModel
from aioaudiobookshelf.schema.library import Library
from aioaudiobookshelf.schema.session import PlaybackSession
from aioaudiobookshelf.schema.user import _UserBase
from aiohttp import ClientError
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from mashumaro.types import Alias

_LOGGER = getLogger(__name__)

API_DATA_METHODS = [
    "count_users",
    "count_users_online",
    "count_open_sessions",
    "count_recent_sessions",
    "library_stats",
    "books_list",
    "authors_list",
    "series_list",
    "current_sessions",
    "users_list",
]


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
        current_time_ms = int(time.time() * 1000)
        _LOGGER.info("Current time in ms: %s", current_time_ms)
        _LOGGER.info("Sessions: %s", self.sessions)
        return [
            session
            for session in self.sessions
            if hasattr(session, "updated_at")
            and (current_time_ms - session.updated_at) < (max_idle_seconds * 1000)
        ]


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

    _client: AdminClient = None  # type: ignore[import-untyped]
    api_url: str = ""

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry,
        scan_interval: int,
        api_url: str,
        token: str,
    ) -> None:
        """Initialize."""
        self.config_entry = config_entry
        self.api_url = api_url
        self.token = token

        super().__init__(
            hass,
            _LOGGER,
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
                ),
            )
        return self._client

    async def get_libraries(self) -> list[Library]:
        """Fetch library id list from API."""
        return await (await self.get_client()).get_all_libraries()  # type: ignore[no-any-return]

    async def count_users(self) -> int:
        """Fetch and count active users from API."""
        response_cls: type[AllUsersResponse] = AllUsersResponse
        client = await self.get_client()
        response = await client._get("/api/users")  # noqa: SLF001
        users = response_cls.from_json(response).users
        return len(users)

    async def count_recent_sessions(self) -> int:
        """Fetch and count open sessions with recent update time from API."""
        client = await self.get_client()
        response = await client._get("api/sessions/open")  # noqa: SLF001
        sessions = OpenSessionsResponse.from_json(response).filter_active_sessions()
        return len(sessions)

    async def count_open_sessions(self) -> int:
        """Fetch and count open sessions from API."""
        client = await self.get_client()
        response = await client._get("api/sessions/open")  # noqa: SLF001
        sessions = OpenSessionsResponse.from_json(response).sessions
        return len(sessions)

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
            response = await client._get(
                f"api/libraries/{library.id_}/stats"
            )  # noqa: SLF001
            stats[library.id_] = LibraryStats.from_json(response)
        return stats

    async def books_list(self) -> list[dict]:
        """Fetch list of books with details from API."""
        try:
            libraries = await self.get_libraries()
            client = await self.get_client()
            books = []

            for library in libraries:
                # Get all books in the library
                try:
                    response = await client._get(
                        f"api/libraries/{library.id_}/items"
                    )  # noqa: SLF001
                    # Parse the response to extract book information
                    library_books = json.loads(response).get("results", [])

                    # Log first book structure for debugging (to avoid flooding logs)
                    if library_books:
                        _LOGGER.info(f"Sample book data structure: {library_books[0]}")
                        sample_media = library_books[0].get("media", {})
                        sample_metadata = sample_media.get("metadata", {})
                        _LOGGER.info(f"Sample metadata: {sample_metadata}")

                    for book in library_books:
                        # Extract book details with correct ABS API structure
                        media = book.get("media", {})
                        metadata = media.get("metadata", {})

                        # Extract authors from correct field
                        author_str = metadata.get("authorName", "Unknown")

                        # Extract narrators from correct field
                        narrator_str = metadata.get("narratorName", "Unknown")

                        # Extract series information from correct field
                        series_name = metadata.get("seriesName", "")

                        # For cover images, we'll download and cache them locally within the integration
                        cover_path = (
                            book.get("coverPath", "")
                            if book.get("coverPath")
                            else media.get("coverPath", "")
                        )

                        if cover_path:
                            # Generate a unique identifier for this cover based on the original path
                            import hashlib

                            cover_identifier = hashlib.md5(
                                cover_path.encode()
                            ).hexdigest()

                            # Determine file extension from the original path
                            file_extension = ".jpg"  # Default
                            if "." in cover_path:
                                ext = cover_path.split(".")[-1]
                                if ext.lower() in ["jpg", "jpeg", "png", "gif", "webp"]:
                                    file_extension = f".{ext}"

                            # Create local path for cached image using correct directory
                            cached_cover_path = f"/local/images/abs_covers/{cover_identifier}{file_extension}"

                            # Get the book ID for constructing the proper API endpoint
                            book_item_id = book.get("id", "")

                            # Schedule cover for caching
                            if not hasattr(self, "_covers_to_cache"):
                                self._covers_to_cache = []
                            self._covers_to_cache.append(
                                {
                                    "cover_path": cover_path,
                                    "cover_identifier": cover_identifier,
                                    "file_extension": file_extension,
                                    "book_id": book_item_id,  # Include the book ID for proper API endpoint
                                }
                            )
                        else:
                            cached_cover_path = "/local/images/abs_covers/default.jpg"

                        # Get the book ID
                        book_id = book.get("id", "")

                        # Create the book info dictionary
                        book_info = {
                            "title": metadata.get(
                                "title", book.get("title", "Unknown")
                            ),
                            "author": author_str,
                            "narrator": narrator_str,
                            "cover_url": cached_cover_path,
                            "series": series_name,
                            "duration_minutes": (
                                round(media.get("duration", 0) / 60)
                                if media.get("duration")
                                else 0
                            ),
                            "progress_minutes": 0,  # Will need to fetch user progress separately
                            "book_id": book_id,  # Store the book ID for potential future use
                        }

                        # Get user progress for this book if available
                        book_id = book.get("id")
                        if book_id:
                            try:
                                progress_response = await client._get(
                                    f"api/me/progress/{book_id}"
                                )  # noqa: SLF001
                                progress_data = json.loads(progress_response)
                                if progress_data and "currentTime" in progress_data:
                                    book_info["progress_minutes"] = round(
                                        progress_data["currentTime"] / 60
                                    )
                            except Exception:
                                # If progress isn't available for this book, continue without it
                                pass

                        books.append(book_info)
                except Exception as e:
                    _LOGGER.error(
                        f"Error fetching books from library {library.name}: {str(e)}"
                    )
                    continue

            return books
        except Exception as e:
            _LOGGER.error(f"Error in books_list method: {str(e)}")
            return []

    async def authors_list(self) -> dict[str, list[dict]]:
        """Fetch grouped books by authors."""
        books = await self.books_list()
        authors_dict = {}

        for book in books:
            author = book.get("author", "Unknown")
            # Handle empty author names
            if not author or author.strip() == "":
                author = "Unknown"

            # Process series name to remove everything after '#' symbol and trim trailing spaces
            raw_series = book.get("series", "No Series")
            series = raw_series.split("#")[0].strip()
            if not series:  # If the series name becomes empty after processing
                series = "No Series"

            if author not in authors_dict:
                authors_dict[author] = []
            authors_dict[author].append(
                {
                    "title": book.get("title"),
                    "narrator": book.get("narrator"),
                    "series": series,
                    "cover_url": book.get("cover_url"),
                    "duration_minutes": book.get("duration_minutes"),
                    "progress_minutes": book.get("progress_minutes"),
                }
            )

        return authors_dict

    async def series_list(self) -> dict[str, list[dict]]:
        """Fetch grouped books by series."""
        books = await self.books_list()
        series_dict = {}

        for book in books:
            raw_series = book.get("series", "No Series")
            # Remove everything after '#' symbol and trim trailing spaces
            series = raw_series.split("#")[0].strip()
            if not series:  # If the series name becomes empty after processing
                series = "No Series"

            if series not in series_dict:
                series_dict[series] = []
            series_dict[series].append(
                {
                    "title": book.get("title"),
                    "author": book.get("author"),
                    "narrator": book.get("narrator"),
                    "cover_url": book.get("cover_url"),
                    "duration_minutes": book.get("duration_minutes"),
                    "progress_minutes": book.get("progress_minutes"),
                }
            )

        return series_dict

    async def current_sessions(self) -> list[dict]:
        """Fetch current listening sessions from API."""
        try:
            client = await self.get_client()
            # Get all open sessions
            response = await client._get("api/sessions/open")  # noqa: SLF001
            sessions_data = json.loads(response)

            sessions = sessions_data.get("sessions", [])
            current_sessions = []

            # Get books list to match with session media
            books_list = await self.books_list()

            for session in sessions:
                # Extract session information
                media_metadata = session.get("mediaMetadata", {})

                # Find corresponding book to get cover information and progress
                # Use more flexible matching to handle potential differences in title formatting
                matching_book = None
                session_title = media_metadata.get("title", "").lower().strip()

                for book in books_list:
                    book_title = book.get("title", "").lower().strip()
                    # Check for exact match first
                    if book_title == session_title:
                        matching_book = book
                        break
                    # If no exact match, try partial match (in case of subtitle differences)
                    elif session_title in book_title or book_title in session_title:
                        matching_book = book
                        break

                # Extract cover URL from matching book
                cover_url = ""
                if matching_book:
                    cover_url = matching_book.get("cover_url", "")

                # Extract progress information from the matching book if available
                progress_minutes = 0
                if matching_book:
                    progress_minutes = matching_book.get("progress_minutes", 0)

                # Get user info for this session
                user_id = session.get("userId", "")
                username = self._get_username_by_id(user_id)

                # Get duration for this book from matching book
                total_duration_seconds = 0
                if matching_book:
                    total_duration_seconds = (
                        matching_book.get("duration_minutes", 0) * 60
                    )  # Convert to seconds

                # Calculate progress percentage based on session's current time vs book's total duration
                current_time_seconds = session.get("currentTime", 0)
                progress_percentage = (
                    round((current_time_seconds / total_duration_seconds) * 100, 2)
                    if total_duration_seconds > 0
                    else 0
                )

                # Format time values
                def format_time(seconds):
                    hours = int(seconds // 3600)
                    minutes = int((seconds % 3600) // 60)
                    secs = int(seconds % 60)
                    return f"{hours:02d}:{minutes:02d}:{secs:02d}"

                session_info = {
                    "id": session.get("id"),
                    "userId": session.get("userId"),
                    "username": username,
                    "deviceId": session.get("deviceId"),
                    "deviceInfo": session.get("deviceInfo", {}),
                    "mediaMetadata": media_metadata,
                    "title": media_metadata.get("title", "Unknown"),
                    "author": (
                        ", ".join(
                            [
                                author.get("name", "")
                                for author in media_metadata.get("authors", [])
                            ]
                        )
                        if media_metadata.get("authors")
                        else "Unknown"
                    ),
                    "narrator": (
                        ", ".join(media_metadata.get("narrators", []))
                        if media_metadata.get("narrators")
                        else "Unknown"
                    ),
                    "series": (
                        media_metadata.get("series", [{}])[0].get("name", "")
                        if media_metadata.get("series")
                        and len(media_metadata.get("series")) > 0
                        else ""
                    ),
                    "cover_url": cover_url,
                    "current_time_seconds": current_time_seconds,
                    "current_time_formatted": format_time(current_time_seconds),
                    "total_duration_seconds": total_duration_seconds,
                    "total_duration_formatted": format_time(total_duration_seconds),
                    "progress_percentage": progress_percentage,
                    "progress_minutes": progress_minutes,  # Include progress from book data
                    "last_update": session.get("lastUpdate", 0),
                    "is_local_playing": session.get("isLocalPlaying", False),
                    "play_method": session.get("playMethod", ""),
                    "server_synced": session.get("serverSynced", False),
                }

                current_sessions.append(session_info)

            return current_sessions
        except Exception as e:
            _LOGGER.error(f"Error in current_sessions method: {str(e)}")
            return []

    def _get_username_by_id(self, user_id: str) -> str:
        """Get username by user ID from cached users list."""
        users_list = self.data.get("users_list", []) if self.data else []
        for user in users_list:
            if user.get("id") == user_id:
                return user.get("username", "Unknown")
        return "Unknown"

    def _get_duration_by_title(self, title: str, books_list: list[dict]) -> int:
        """Get duration of a book by its title."""
        for book in books_list:
            if book.get("title") == title:
                return book.get("duration_minutes", 0) * 60  # Convert to seconds
        return 0

    def _format_time(self, seconds: int) -> str:
        """Format time in seconds to HH:MM:SS format."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def _calculate_progress_percentage(
        self, current_time: int, total_duration: int
    ) -> float:
        """Calculate progress percentage."""
        if total_duration > 0:
            return round((current_time / total_duration) * 100, 2)
        return 0.0

    async def users_list(self) -> list[dict]:
        """Fetch list of users from API."""
        try:
            client = await self.get_client()
            # Get all users
            response = await client._get("api/users")  # noqa: SLF001
            users_data = json.loads(response)

            users = users_data.get("users", [])
            users_list = []

            for user in users:
                # Extract user information
                user_info = {
                    "id": user.get("id"),
                    "username": user.get("username"),
                    "email": user.get("email"),
                    "firstName": user.get("firstName"),
                    "lastName": user.get("lastName"),
                    "type": user.get("type"),
                    "isActive": user.get("isActive"),
                    "lastSeen": user.get("lastSeen"),
                    "createdAt": user.get("createdAt"),
                }

                users_list.append(user_info)

            return users_list
        except Exception as e:
            _LOGGER.error(f"Error in users_list method: {str(e)}")
            return []

    async def _async_update_data(self) -> dict:
        """Fetch data from API endpoint."""
        data = {}
        try:
            for method in API_DATA_METHODS:
                _LOGGER.debug("Fetched %s", method)
                data[method] = await getattr(self, method)()
                _LOGGER.debug("Fetched %s", data[method])
            data["count_libraries"] = len(data["library_stats"].keys())

            # Process cover images caching after all data is fetched
            await self._cache_cover_images()

        except ClientError as err:
            msg = "Error fetching data"
            raise UpdateFailed(msg) from err
        else:
            return data

    async def _cache_cover_images(self):
        """Download and cache cover images locally."""
        if not hasattr(self, "_covers_to_cache") or not self._covers_to_cache:
            return

        import os
        from pathlib import Path
        import aiohttp

        # Create the covers directory if it doesn't exist
        covers_dir = Path(self.hass.config.path("www", "images", "abs_covers"))
        try:
            covers_dir.mkdir(parents=True, exist_ok=True)
            _LOGGER.debug("Ensured covers directory exists: %s", covers_dir)
        except Exception as e:
            _LOGGER.error(
                "Failed to create covers directory %s: %s", covers_dir, str(e)
            )
            return  # If we can't create the directory, skip caching

        # Get the API token from the coordinator's config data
        # The token should be available in the config entry data using the correct key
        from homeassistant.const import CONF_API_KEY

        api_token = self.config_entry.data.get(CONF_API_KEY)
        if not api_token:
            _LOGGER.error("Could not get ABS API token from config")
            return

        # Process each cover that needs caching
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {api_token}"}

            for cover_info in self._covers_to_cache:
                cover_path = cover_info["cover_path"]
                cover_identifier = cover_info["cover_identifier"]
                file_extension = cover_info["file_extension"]
                book_id = cover_info.get("book_id", "")  # Get the book ID if available

                # If we have a book ID, use the proper API endpoint for covers
                if book_id:
                    abs_cover_url = f"{self.api_url}/api/items/{book_id}/cover"
                else:
                    # Fallback to constructing URL from cover_path if no book ID is available
                    if cover_path.startswith("/"):
                        abs_cover_url = f"{self.api_url}{cover_path}"
                    else:
                        abs_cover_url = cover_path

                try:
                    # Download the image
                    async with session.get(abs_cover_url, headers=headers) as resp:
                        if resp.status == 200:
                            image_data = await resp.read()

                            # Save the image to the local cache using async-safe method
                            cover_file_path = (
                                covers_dir / f"{cover_identifier}{file_extension}"
                            )
                            await self.hass.async_add_executor_job(
                                write_file_sync, cover_file_path, image_data
                            )

                            _LOGGER.debug("Cached cover image: %s", cover_file_path)
                        else:
                            _LOGGER.warning(
                                "Failed to download cover %s, status: %s",
                                abs_cover_url,
                                resp.status,
                            )
                except Exception as e:
                    _LOGGER.error(
                        "Error downloading/caching cover %s: %s", abs_cover_url, str(e)
                    )

        # Clear the list after processing
        self._covers_to_cache.clear()
