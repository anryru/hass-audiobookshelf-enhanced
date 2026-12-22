"""Cache Audiobookshelf cover images under Home Assistant's www directory."""

import asyncio
import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from http import HTTPStatus
from logging import getLogger
from pathlib import Path
from urllib.parse import quote

from aiohttp import ClientError
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import REQUEST_TIMEOUT

_LOGGER = getLogger(__name__)

COVER_URL_PREFIX = "/local/images/abs_covers"
MAX_CONCURRENT_DOWNLOADS = 5
_ALLOWED_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".gif", ".webp"})


def cover_filename(cover_path: str) -> str:
    """Return a stable filename for one Audiobookshelf cover path."""
    extension = Path(cover_path).suffix.lower()
    if extension not in _ALLOWED_EXTENSIONS:
        extension = ".jpg"
    # The hash is only used to build a filesystem-safe cache key. It is not a
    # security boundary, so MD5 is deliberate: it matches the cache naming the
    # original Enhanced fork used, which keeps its existing covers reusable.
    digest = hashlib.md5(cover_path.encode(), usedforsecurity=False).hexdigest()
    return f"{digest}{extension}"


@dataclass(frozen=True, slots=True)
class CoverRequest:
    """A cover that needs to exist in the local cache."""

    item_id: str
    cover_path: str

    @property
    def filename(self) -> str:
        """Return the cache filename for this cover."""
        return cover_filename(self.cover_path)


class CoverCache:
    """Download each cover once and reuse it on subsequent polls."""

    def __init__(
        self, hass: HomeAssistant, *, root: Path, base_url: str, token: str
    ) -> None:
        """Initialize the cache."""
        self._hass = hass
        self._root = root
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._known: set[str] | None = None
        self._lock = asyncio.Lock()

    def local_url(self, cover_path: str | None) -> str | None:
        """Return the dashboard URL for a cover, without downloading it."""
        if not cover_path:
            return None
        return f"{COVER_URL_PREFIX}/{cover_filename(cover_path)}"

    async def ensure_cached(self, requests: Iterable[CoverRequest]) -> None:
        """Download covers that are not already present on disk."""
        # Several books can point at the same image. Deduplicate before
        # checking the cache so a shared cover is never fetched twice.
        unique = {
            request.filename: request for request in requests if request.cover_path
        }
        if not unique:
            return

        async with self._lock:
            known = await self._load_known()
            pending = [
                request for filename, request in unique.items() if filename not in known
            ]
            if not pending:
                return

            semaphore = asyncio.Semaphore(MAX_CONCURRENT_DOWNLOADS)

            async def download(request: CoverRequest) -> None:
                async with semaphore:
                    await self._download(request, known)

            await asyncio.gather(*(download(request) for request in pending))

    async def _load_known(self) -> set[str]:
        """Scan the cache directory once per cache instance."""
        if self._known is None:
            try:
                self._known = await self._hass.async_add_executor_job(
                    self._scan_directory
                )
            except OSError:
                # A missing or unwritable www directory must not take the
                # integration's polling down; covers just stay uncached.
                _LOGGER.exception("Could not read cover cache directory %s", self._root)
                self._known = set()
        return self._known

    def _scan_directory(self) -> set[str]:
        """Create the cache directory and list its files."""
        self._root.mkdir(parents=True, exist_ok=True)
        return {entry.name for entry in self._root.iterdir() if entry.is_file()}

    async def _download(self, request: CoverRequest, known: set[str]) -> None:
        """Download one cover into the cache."""
        url = f"{self._base_url}/api/items/{quote(request.item_id, safe='')}/cover"
        session = async_get_clientsession(self._hass)
        try:
            async with session.get(
                url,
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=REQUEST_TIMEOUT,
            ) as response:
                if response.status != HTTPStatus.OK:
                    _LOGGER.warning(
                        "Could not download cover for %s: HTTP %s",
                        request.item_id,
                        response.status,
                    )
                    return
                data = await response.read()
        except (ClientError, TimeoutError) as err:
            _LOGGER.warning("Could not download cover for %s: %s", request.item_id, err)
            return

        if not data:
            _LOGGER.warning("Cover for %s was empty", request.item_id)
            return

        target = self._root / request.filename
        try:
            await self._hass.async_add_executor_job(self._write_file, target, data)
        except OSError:
            _LOGGER.exception("Could not write cover cache file %s", target)
            return

        known.add(request.filename)

    def _write_file(self, target: Path, data: bytes) -> None:
        """Write a cover atomically so a poll never sees a partial image."""
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.tmp")
        temporary.write_bytes(data)
        temporary.replace(target)
