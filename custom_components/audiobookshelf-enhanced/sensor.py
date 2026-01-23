"""Module containing the sensor platform for the Audiobookshelf integration."""

from dataclasses import dataclass
from logging import getLogger
from typing import Any, Final

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfInformation
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from custom_components.audiobookshelf_enhanced import clean_config
from custom_components.audiobookshelf_enhanced.audiobook_shelf_data_update_coordinator import (
    AudiobookShelfDataUpdateCoordinator,
)
from custom_components.audiobookshelf_enhanced.const import DOMAIN, VERSION

_LOGGER = getLogger(__name__)


@dataclass(frozen=True)
class AudiobookShelfSensorEntityDescription(SensorEntityDescription):
    """A class that describes custom sensor entities."""

    key_context: str | None = None
    key_context_method: str | None = None


SENSOR_DESCRIPTIONS: Final[tuple[AudiobookShelfSensorEntityDescription, ...]] = (
    AudiobookShelfSensorEntityDescription(
        key="count_users",
        name="Audiobookshelf Users",
        icon="mdi:account-multiple-outline",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="users",
    ),
    AudiobookShelfSensorEntityDescription(
        key="count_users_online",
        name="Audiobookshelf Users Online",
        icon="mdi:account-multiple",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="users",
    ),
    AudiobookShelfSensorEntityDescription(
        key="count_open_sessions",
        name="Audiobookshelf Open Sessions",
        icon="mdi:account-music-outline",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="sessions",
    ),
    AudiobookShelfSensorEntityDescription(
        key="count_recent_sessions",
        name="Audiobookshelf Recent Sessions",
        icon="mdi:account-music",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="sessions",
    ),
    AudiobookShelfSensorEntityDescription(
        key="count_libraries",
        name="Audiobookshelf Libraries",
        icon="mdi:bookshelf",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="libraries",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    _LOGGER.debug("Configuration data: %s", clean_config(entry.data.copy()))

    coordinator: AudiobookShelfDataUpdateCoordinator = hass.data[DOMAIN]

    sensors_descriptions: list[AudiobookShelfSensorEntityDescription] = []
    sensors_descriptions.extend(SENSOR_DESCRIPTIONS)
    libraries = await coordinator.get_libraries()
    for library in libraries:
        sensors_descriptions.extend(
            [
                AudiobookShelfSensorEntityDescription(
                    key="library_stats",
                    key_context=library.id_,
                    key_context_method="total_size",
                    name=f"Audiobookshelf {library.name} Size",
                    icon="mdi:harddisk",
                    device_class=SensorDeviceClass.DATA_SIZE,
                    state_class=SensorStateClass.MEASUREMENT,
                    native_unit_of_measurement=UnitOfInformation.BYTES,
                    suggested_unit_of_measurement=UnitOfInformation.GIGABYTES,
                    suggested_display_precision=2,
                ),
                AudiobookShelfSensorEntityDescription(
                    key="library_stats",
                    key_context=library.id_,
                    key_context_method="total_items",
                    name=f"Audiobookshelf {library.name} Items",
                    icon="mdi:book-multiple",
                    state_class=SensorStateClass.MEASUREMENT,
                    native_unit_of_measurement="items",
                ),
                AudiobookShelfSensorEntityDescription(
                    key="library_stats",
                    key_context=library.id_,
                    key_context_method="total_duration",
                    name=f"Audiobookshelf {library.name} Duration",
                    icon="mdi:timer-outline",
                    device_class=SensorDeviceClass.DURATION,
                    state_class=SensorStateClass.MEASUREMENT,
                    native_unit_of_measurement="s",
                    suggested_unit_of_measurement="h",
                    suggested_display_precision=0,
                ),
            ]
        )

    # Create author and series sensors
    authors_data = coordinator.data.get("authors_list", {}) if coordinator.data else {}
    series_data = coordinator.data.get("series_list", {}) if coordinator.data else {}

    author_sensors = []
    series_sensors = []

    # Create sensors for each author
    for author_name in authors_data.keys():
        # Sanitize author name for use in entity ID
        sanitized_author = "".join(
            c if c.isalnum() else "_" for c in author_name.lower()
        )

        author_sensor_description = AudiobookShelfSensorEntityDescription(
            key="author_books",
            name=f"Audiobookshelf Author: {author_name}",
            icon="mdi:account",
            key_context=author_name,  # Pass the author name as context
        )
        author_sensors.append(
            AudiobookShelfAuthorSensor(coordinator, author_sensor_description)
        )

    # Create sensors for each series
    for series_name in series_data.keys():
        # Sanitize series name for use in entity ID
        sanitized_series = "".join(
            c if c.isalnum() else "_" for c in series_name.lower()
        )

        series_sensor_description = AudiobookShelfSensorEntityDescription(
            key="series_books",
            name=f"Audiobookshelf Series: {series_name}",
            icon="mdi:bookshelf",
            key_context=series_name,  # Pass the series name as context
        )
        series_sensors.append(
            AudiobookShelfSeriesSensor(coordinator, series_sensor_description)
        )

    # Create a sensor for current listening sessions
    current_sessions_sensor_description = AudiobookShelfSensorEntityDescription(
        key="current_sessions",
        name="Audiobookshelf Current Sessions",
        icon="mdi:play-circle",
    )
    current_sessions_sensor = AudiobookShelfCurrentSessionsSensor(
        coordinator, current_sessions_sensor_description
    )

    # Add all sensors
    entities = [
        AudiobookShelfSensor(coordinator, sensor_description)
        for sensor_description in sensors_descriptions
    ]
    entities.extend(author_sensors)
    entities.extend(series_sensors)
    entities.append(current_sessions_sensor)
    async_add_entities(entities)


class AudiobookShelfAuthorSensor(CoordinatorEntity, SensorEntity):
    """Representation of an author sensor."""

    coordinator: AudiobookShelfDataUpdateCoordinator

    def __init__(
        self,
        coordinator: AudiobookShelfDataUpdateCoordinator,
        sensor_description: AudiobookShelfSensorEntityDescription,
    ) -> None:
        """Initialize the author sensor."""
        self.entity_description: AudiobookShelfSensorEntityDescription = (
            sensor_description
        )
        super().__init__(coordinator, None)

    @property
    def native_value(self) -> Any | None:
        """Return the state of the sensor."""
        # For author sensors, return the number of books
        if (
            self.entity_description.key == "author_books"
            and self.entity_description.key_context
        ):
            author_name = self.entity_description.key_context
            authors_data = self.coordinator.data.get("authors_list", {})
            if author_name in authors_data:
                return len(authors_data[author_name])
        return 0

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the state attributes of the sensor."""
        # For author sensors, return all books by this author
        if (
            self.entity_description.key == "author_books"
            and self.entity_description.key_context
        ):
            author_name = self.entity_description.key_context
            authors_data = self.coordinator.data.get("authors_list", {})
            if author_name in authors_data:
                return {"books": authors_data[author_name], "author_name": author_name}
        return None

    @property
    def device_info(self) -> DeviceInfo | None:
        """Return device information about this entity."""
        return {
            "identifiers": {(DOMAIN, self.coordinator.api_url)},
            "name": "Audiobookshelf",
            "manufacturer": "advplyr",
            "sw_version": VERSION,
            "configuration_url": self.coordinator.api_url,
        }

    @property
    def unique_id(self) -> str:
        """Return a unique ID."""
        # Create unique IDs for each author sensor
        if (
            self.entity_description.key == "author_books"
            and self.entity_description.key_context
        ):
            author_name = self.entity_description.key_context
            sanitized_author = "".join(
                c if c.isalnum() else "_" for c in author_name.lower()
            )
            return f"{self.coordinator.api_url}_author_{sanitized_author}"
        else:
            url = self.coordinator.api_url
            key = self.entity_description.key
            key_context = self.entity_description.key_context
            key_context_method = self.entity_description.key_context_method
            return f"{url}_{key}_{key_context}_{key_context_method}"


class AudiobookShelfSeriesSensor(CoordinatorEntity, SensorEntity):
    """Representation of a series sensor."""

    coordinator: AudiobookShelfDataUpdateCoordinator

    def __init__(
        self,
        coordinator: AudiobookShelfDataUpdateCoordinator,
        sensor_description: AudiobookShelfSensorEntityDescription,
    ) -> None:
        """Initialize the series sensor."""
        self.entity_description: AudiobookShelfSensorEntityDescription = (
            sensor_description
        )
        super().__init__(coordinator, None)

    @property
    def native_value(self) -> Any | None:
        """Return the state of the sensor."""
        # For series sensors, return the number of books
        if (
            self.entity_description.key == "series_books"
            and self.entity_description.key_context
        ):
            series_name = self.entity_description.key_context
            series_data = self.coordinator.data.get("series_list", {})
            if series_name in series_data:
                return len(series_data[series_name])
        return 0

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the state attributes of the sensor."""
        # For series sensors, return all books in this series
        if (
            self.entity_description.key == "series_books"
            and self.entity_description.key_context
        ):
            series_name = self.entity_description.key_context
            series_data = self.coordinator.data.get("series_list", {})
            if series_name in series_data:
                return {"books": series_data[series_name], "series_name": series_name}
        return None

    @property
    def device_info(self) -> DeviceInfo | None:
        """Return device information about this entity."""
        return {
            "identifiers": {(DOMAIN, self.coordinator.api_url)},
            "name": "Audiobookshelf",
            "manufacturer": "advplyr",
            "sw_version": VERSION,
            "configuration_url": self.coordinator.api_url,
        }

    @property
    def unique_id(self) -> str:
        """Return a unique ID."""
        # Create unique IDs for each series sensor
        if (
            self.entity_description.key == "series_books"
            and self.entity_description.key_context
        ):
            series_name = self.entity_description.key_context
            sanitized_series = "".join(
                c if c.isalnum() else "_" for c in series_name.lower()
            )
            return f"{self.coordinator.api_url}_series_{sanitized_series}"
        else:
            url = self.coordinator.api_url
            key = self.entity_description.key
            key_context = self.entity_description.key_context
            key_context_method = self.entity_description.key_context_method
            return f"{url}_{key}_{key_context}_{key_context_method}"


class AudiobookShelfCurrentSessionsSensor(CoordinatorEntity, SensorEntity):
    """Representation of a current sessions sensor."""

    coordinator: AudiobookShelfDataUpdateCoordinator

    def __init__(
        self,
        coordinator: AudiobookShelfDataUpdateCoordinator,
        sensor_description: AudiobookShelfSensorEntityDescription,
    ) -> None:
        """Initialize the current sessions sensor."""
        self.entity_description: AudiobookShelfSensorEntityDescription = (
            sensor_description
        )
        super().__init__(coordinator, None)

    @property
    def native_value(self) -> Any | None:
        """Return the state of the sensor."""
        # For current sessions sensor, return the number of active sessions
        current_sessions = self.coordinator.data.get("current_sessions", [])
        return len(current_sessions)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the state attributes of the sensor."""
        # Return all current sessions with simplified details
        current_sessions = self.coordinator.data.get("current_sessions", [])
        if current_sessions:
            # Format sessions data for attributes
            formatted_sessions = []
            for session in current_sessions:
                # Use the session data directly since it already contains all the needed information
                # from the coordinator's current_sessions method
                media_metadata = session.get("mediaMetadata", {})

                # Get the duration and cover URL directly from the session data
                total_duration_seconds = session.get("total_duration_seconds", 0)
                cover_url = session.get("cover_url", "")
                current_time = session.get("current_time_seconds", 0)

                # Calculate progress percentage
                progress_percentage = session.get("progress_percentage", 0)

                formatted_session = {
                    "username": session.get("username", "Unknown"),
                    "user_id": session.get("userId", ""),
                    "title": media_metadata.get("title", "Unknown"),
                    "author": session.get("author", "Unknown"),
                    "narrator": session.get("narrator", "Unknown"),
                    "series": session.get("series", ""),
                    "cover_url": cover_url,
                    "current_time_seconds": current_time,
                    "current_time_formatted": session.get(
                        "current_time_formatted", "00:00:00"
                    ),
                    "total_duration_seconds": total_duration_seconds,
                    "total_duration_formatted": session.get(
                        "total_duration_formatted", "00:00:00"
                    ),
                    "progress_percentage": progress_percentage,
                }
                formatted_sessions.append(formatted_session)
            return {
                "active_sessions": formatted_sessions,
                "session_count": len(formatted_sessions),
            }
        return None

    @property
    def device_info(self) -> DeviceInfo | None:
        """Return device information about this entity."""
        return {
            "identifiers": {(DOMAIN, self.coordinator.api_url)},
            "name": "Audiobookshelf",
            "manufacturer": "advplyr",
            "sw_version": VERSION,
            "configuration_url": self.coordinator.api_url,
        }

    @property
    def unique_id(self) -> str:
        """Return a unique ID."""
        # Create unique ID for current sessions sensor
        return f"{self.coordinator.api_url}_current_sessions"


class AudiobookShelfSensor(CoordinatorEntity, SensorEntity):
    """Representation of a sensor."""

    coordinator: AudiobookShelfDataUpdateCoordinator

    def __init__(
        self,
        coordinator: AudiobookShelfDataUpdateCoordinator,
        sensor_description: AudiobookShelfSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        self.entity_description: AudiobookShelfSensorEntityDescription = (
            sensor_description
        )
        super().__init__(coordinator, None)

    @property
    def native_value(self) -> Any | None:
        """Return the state of the sensor."""
        native_value = self.coordinator.data.get(self.entity_description.key)
        if self.entity_description.key_context is not None and native_value is not None:
            native_value = native_value[self.entity_description.key_context]
        if self.entity_description.key_context_method is not None:
            native_value = getattr(
                native_value, self.entity_description.key_context_method
            )

        # For the books_list sensor, return the count of books instead of the list
        if self.entity_description.key == "books_list":
            if isinstance(native_value, list):
                return len(native_value)
            else:
                return 0

        return native_value

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the state attributes of the sensor."""
        # For the books_list sensor, return the books as attributes
        if self.entity_description.key == "books_list":
            books_data = self.coordinator.data.get("books_list")
            if books_data is not None:
                # Return only essential fields to stay within attribute size limits
                reduced_books_data = []
                for book in books_data:
                    reduced_book = {
                        "title": book.get("title"),
                        "author": book.get("author"),
                        "narrator": book.get("narrator"),
                        "series": book.get("series"),
                        "duration_minutes": book.get("duration_minutes"),
                        "progress_minutes": book.get("progress_minutes"),
                    }
                    # Only include cover_url if it's essential, as it might be lengthy
                    if "cover_url" in book:
                        reduced_book["cover_url"] = book.get("cover_url")
                    reduced_books_data.append(reduced_book)
                return {"books": reduced_books_data}
        return None

    @property
    def device_info(self) -> DeviceInfo | None:
        """Return device information about this entity."""
        return {
            "identifiers": {(DOMAIN, self.coordinator.api_url)},
            "name": "Audiobookshelf",
            "manufacturer": "advplyr",
            "sw_version": VERSION,
            "configuration_url": self.coordinator.api_url,
        }

    @property
    def unique_id(self) -> str:
        """Return a unique ID."""
        # Create unique IDs for each sensor that include the API URL
        url = self.coordinator.api_url
        key = self.entity_description.key
        key_context = self.entity_description.key_context
        key_context_method = self.entity_description.key_context_method
        return f"{url}_{key}_{key_context}_{key_context_method}"
