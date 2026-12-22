"""Tests for how sensors read values out of the coordinator's data."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Literal, cast
from unittest.mock import MagicMock, patch

from homeassistant.helpers.device_registry import DeviceEntryType

from custom_components.audiobookshelf_enhanced import sensor as sensor_module
from custom_components.audiobookshelf_enhanced.catalog import BookSummary
from custom_components.audiobookshelf_enhanced.const import DOMAIN
from custom_components.audiobookshelf_enhanced.sensor import (
    SENSOR_DESCRIPTIONS,
    AudiobookShelfCatalogSensor,
    AudiobookShelfCurrentSessionsSensor,
    AudiobookShelfSensor,
    AudiobookShelfSensorEntityDescription,
)

if TYPE_CHECKING:
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

# Built per library at runtime, so they are not in SENSOR_DESCRIPTIONS.
LIBRARY_TRANSLATION_KEYS = ("library_size", "library_items", "library_duration")
CATALOG_TRANSLATION_KEYS = ("author_books", "series_books")

LIBRARY_SENSOR = AudiobookShelfSensorEntityDescription(
    key="library_stats",
    key_context="lib-1",
    key_context_method="total_items",
    name="Audiobookshelf Books Items",
)
GLOBAL_SENSOR = AudiobookShelfSensorEntityDescription(key="count_users")


def _sensor(
    description: AudiobookShelfSensorEntityDescription, data: dict[str, Any]
) -> AudiobookShelfSensor:
    """Build a sensor over a coordinator holding the given data."""
    coordinator = MagicMock()
    coordinator.data = data
    coordinator.last_update_success = True
    with patch.object(AudiobookShelfSensor, "__init__", return_value=None):
        sensor = AudiobookShelfSensor(coordinator, description)  # type: ignore[call-arg]
    sensor.coordinator = coordinator
    sensor.entity_description = description
    return sensor


def test_library_sensor_reads_its_stat() -> None:
    """A present library reports the requested stat."""
    data = {"library_stats": {"lib-1": SimpleNamespace(total_items=12)}}
    sensor = _sensor(LIBRARY_SENSOR, data)
    assert sensor.native_value == 12
    assert sensor.available is True


def test_library_removed_server_side_does_not_raise() -> None:
    """A library deleted on the server leaves entities behind that must not raise."""
    data: dict[str, Any] = {"library_stats": {"lib-2": SimpleNamespace(total_items=3)}}
    sensor = _sensor(LIBRARY_SENSOR, data)
    assert sensor.native_value is None
    assert sensor.available is False


def test_missing_stat_field_does_not_raise() -> None:
    """A stat dropped from the API response reads as unknown, not an error."""
    data = {"library_stats": {"lib-1": SimpleNamespace()}}
    sensor = _sensor(LIBRARY_SENSOR, data)
    assert sensor.native_value is None


def test_global_sensor_is_unaffected_by_library_stats() -> None:
    """Sensors without a key context ignore the library availability check."""
    sensor = _sensor(GLOBAL_SENSOR, {"count_users": 4, "library_stats": {}})
    assert sensor.native_value == 4
    assert sensor.available is True


def test_identity_is_keyed_on_the_entry_not_the_url() -> None:
    """The URL is user-editable, so identity derived from it orphans entities."""
    coordinator = MagicMock()
    coordinator.api_url = "http://abs.local:13378"
    coordinator.server_version = "2.36.0"
    entry = MagicMock()
    entry.entry_id = "entry-1"

    sensor = AudiobookShelfSensor(coordinator, entry, LIBRARY_SENSOR)

    assert sensor.unique_id == "entry-1_library_stats_lib-1_total_items"
    assert sensor.device_info is not None
    assert sensor.device_info["identifiers"] == {(DOMAIN, "entry-1")}
    assert sensor.device_info["entry_type"] is DeviceEntryType.SERVICE
    assert sensor.has_entity_name is True


def test_sw_version_reports_the_server_not_the_integration() -> None:
    """It used to report the integration's own VERSION constant."""
    coordinator = MagicMock()
    coordinator.api_url = "http://abs.local:13378"
    coordinator.server_version = "2.36.0"
    entry = MagicMock()
    entry.entry_id = "entry-1"

    sensor = AudiobookShelfSensor(coordinator, entry, LIBRARY_SENSOR)

    assert sensor.device_info is not None
    assert sensor.device_info["sw_version"] == "2.36.0"


def test_sw_version_absent_before_the_first_client_is_built() -> None:
    """A server too old to report it must not break entity creation."""
    coordinator = MagicMock()
    coordinator.api_url = "http://abs.local:13378"
    coordinator.server_version = None
    entry = MagicMock()
    entry.entry_id = "entry-1"

    sensor = AudiobookShelfSensor(coordinator, entry, LIBRARY_SENSOR)

    assert sensor.device_info is not None
    assert sensor.device_info["sw_version"] is None


def _setup_platform(
    libraries: list[Any], data: dict[str, Any] | None = None
) -> tuple[Any, list[Any], list[Any]]:
    """Run the platform setup and return the coordinator, listeners and entities."""
    listeners: list[Any] = []
    entities: list[Any] = []

    def _add_listener(callback_fn: Any, context: Any = None) -> Any:  # noqa: ARG001
        """Record the listener the way DataUpdateCoordinator would."""
        listeners.append(callback_fn)
        return lambda: None

    coordinator = MagicMock()
    coordinator.api_url = "http://abs.local:13378"
    coordinator.libraries = libraries
    coordinator.data = data if data is not None else {}
    coordinator.async_add_listener = _add_listener

    entry = MagicMock()
    entry.entry_id = "entry-1"
    entry.data = {}
    entry.runtime_data = coordinator

    asyncio.run(
        sensor_module.async_setup_entry(
            MagicMock(), entry, cast("AddEntitiesCallback", entities.extend)
        )
    )
    return coordinator, listeners, entities


def test_libraries_present_at_setup_get_sensors() -> None:
    """Six global sensors plus current sessions and three for the library."""
    _, _, entities = _setup_platform([SimpleNamespace(id_="lib-1", name="Books")])

    assert len(entities) == len(SENSOR_DESCRIPTIONS) + 3 + 1


def test_library_added_later_does_not_need_a_reload() -> None:
    """count_libraries counted a new library while it had no sensors of its own."""
    coordinator, listeners, entities = _setup_platform(
        [SimpleNamespace(id_="lib-1", name="Books")]
    )
    before = len(entities)

    coordinator.libraries.append(SimpleNamespace(id_="lib-2", name="Podcasts"))
    for listener in listeners:
        listener()

    assert len(entities) == before + 3
    new_ids = {e.unique_id for e in entities[before:]}
    assert new_ids == {
        "entry-1_library_stats_lib-2_total_size",
        "entry-1_library_stats_lib-2_total_items",
        "entry-1_library_stats_lib-2_total_duration",
    }


def test_unchanged_libraries_are_not_added_twice() -> None:
    """The listener runs on every poll, so it has to be idempotent."""
    _, listeners, entities = _setup_platform(
        [SimpleNamespace(id_="lib-1", name="Books")]
    )
    before = len(entities)

    for _ in range(3):
        for listener in listeners:
            listener()

    assert len(entities) == before


def _entity_translations() -> dict[str, Any]:
    """Load the sensor entity names shipped in en.json."""
    path = Path(sensor_module.__file__).parent / "translations" / "en.json"
    names: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))["entity"][
        "sensor"
    ]
    return names


def test_every_translation_key_has_a_name() -> None:
    """A key with no entry silently yields an entity with no name."""
    names = _entity_translations()
    keys = [d.translation_key for d in SENSOR_DESCRIPTIONS]

    assert all(key is not None for key in keys)
    assert set(keys) <= set(names)
    assert set(LIBRARY_TRANSLATION_KEYS) <= set(names)
    assert set(CATALOG_TRANSLATION_KEYS) <= set(names)
    assert "current_sessions" in names


def test_library_names_carry_the_placeholder() -> None:
    """Without {library} every library's sensors would share one name."""
    names = _entity_translations()

    for key in LIBRARY_TRANSLATION_KEYS:
        assert "{library}" in names[key]["name"]


def test_catalog_names_carry_their_placeholders() -> None:
    """Author and series names must be unique per sensor."""
    names = _entity_translations()

    assert "{author}" in names["author_books"]["name"]
    assert "{series}" in names["series_books"]["name"]


def test_none_value_stays_none() -> None:
    """count_auth_sessions is None on pre-2.36.0 servers and must stay unknown."""
    sensor = _sensor(
        AudiobookShelfSensorEntityDescription(key="count_auth_sessions"),
        {"count_auth_sessions": None},
    )
    assert sensor.native_value is None


BOOK = BookSummary(
    book_id="item-1",
    title="Dune",
    author="Frank Herbert",
    narrator="Scott Brick",
    series="Dune",
    cover_url="/local/images/abs_covers/dune.jpg",
    duration_minutes=60,
    progress_minutes=30,
)


def _catalog_sensor(
    kind: Literal["author", "series"], data: dict[str, Any]
) -> AudiobookShelfCatalogSensor:
    """Build an author or series sensor over a coordinator's data."""
    coordinator = MagicMock()
    coordinator.data = data
    coordinator.last_update_success = True
    entry = MagicMock()
    entry.entry_id = "entry-1"
    return AudiobookShelfCatalogSensor(
        coordinator, entry, kind=kind, name="Frank Herbert"
    )


def test_author_sensor_exposes_its_books() -> None:
    """The state is a count and the attributes carry the book list."""
    data = {"authors": {"Frank Herbert": [BOOK]}}
    sensor = _catalog_sensor("author", data)

    assert sensor.native_value == 1
    assert sensor.unique_id == "entry-1_author_frank_herbert"
    assert sensor.translation_key == "author_books"
    attributes = sensor.extra_state_attributes
    assert attributes is not None
    assert attributes["author_name"] == "Frank Herbert"
    assert attributes["books"] == [BOOK.as_dict()]


def test_removed_author_becomes_unavailable() -> None:
    """Deleting a book can remove an author without removing the entity."""
    data = {"authors": {"Frank Herbert": [BOOK]}}
    sensor = _catalog_sensor("author", data)
    assert sensor.available is True

    del data["authors"]["Frank Herbert"]

    assert sensor.available is False
    assert sensor.native_value is None
    assert sensor.extra_state_attributes is None


def test_authors_and_series_present_at_setup_get_sensors() -> None:
    """Each current author and series gets its own entity at platform setup."""
    data = {
        "authors": {"Frank Herbert": [BOOK]},
        "series": {"Dune": [BOOK]},
    }
    _, _, entities = _setup_platform([], data)

    catalog_entities = [
        entity for entity in entities if isinstance(entity, AudiobookShelfCatalogSensor)
    ]
    assert {entity.unique_id for entity in catalog_entities} == {
        "entry-1_author_frank_herbert",
        "entry-1_series_dune",
    }


def test_new_author_is_added_without_a_reload() -> None:
    """The listener runs after every poll and must add newly seen groups."""
    data: dict[str, Any] = {
        "authors": {"Frank Herbert": [BOOK]},
        "series": {},
    }
    coordinator, listeners, entities = _setup_platform([], data)
    before = len(entities)

    data["authors"]["Kevin J. Anderson"] = [BOOK]
    for listener in listeners:
        listener()

    assert len(entities) == before + 1
    assert entities[-1].unique_id == "entry-1_author_kevin_j__anderson"
    assert coordinator.data is data


def test_unchanged_authors_are_not_added_twice() -> None:
    """The poll listener has to remain idempotent for catalog entities too."""
    data = {"authors": {"Frank Herbert": [BOOK]}, "series": {}}
    _, listeners, entities = _setup_platform([], data)
    before = len(entities)

    for _ in range(3):
        for listener in listeners:
            listener()

    assert len(entities) == before


def test_current_sessions_sensor_exposes_its_list() -> None:
    """The sensor state is the count and attributes hold formatted sessions."""
    sessions = [
        {"username": "alice", "title": "Dune"},
        {"username": "bob", "title": "The Expanse"},
    ]
    coordinator = MagicMock()
    coordinator.data = {"current_sessions": sessions}
    coordinator.last_update_success = True
    entry = MagicMock()
    entry.entry_id = "entry-1"
    sensor = AudiobookShelfCurrentSessionsSensor(coordinator, entry)

    assert sensor.native_value == 2
    assert sensor.unique_id == "entry-1_current_sessions"
    assert sensor.translation_key == "current_sessions"
    attributes = sensor.extra_state_attributes
    assert attributes["active_sessions"] == sessions
    assert attributes["session_count"] == 2
