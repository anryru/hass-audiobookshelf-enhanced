"""Turn Audiobookshelf playback sessions into dashboard-friendly attributes."""

from typing import Any

from aioaudiobookshelf.schema.session import PlaybackSession


def format_time(seconds: float) -> str:
    """Format a duration as HH:MM:SS."""
    clamped = max(seconds, 0)
    hours = int(clamped // 3600)
    minutes = int((clamped % 3600) // 60)
    remaining_seconds = int(clamped % 60)
    return f"{hours:02d}:{minutes:02d}:{remaining_seconds:02d}"


def build_session_summary(
    session: PlaybackSession,
    username: str,
    cover_url: str | None,
) -> dict[str, Any]:
    """Build one entry for the current-sessions sensor attributes."""
    metadata = session.media_metadata
    narrators: list[str] = getattr(metadata, "narrators", None) or []
    series_objects: list[Any] = getattr(metadata, "series", None) or []
    series = series_objects[0].name if series_objects else ""

    duration = max(session.duration, 0)
    current_time = max(session.current_time, 0)
    progress_percentage = (
        round(current_time / duration * 100, 2) if duration > 0 else 0.0
    )
    device = session.device_info
    device_info = {
        "device_id": device.device_id,
        "client_name": device.client_name,
        "client_version": device.client_version,
        "manufacturer": device.manufacturer,
        "model": device.model,
    }

    return {
        "id": session.id_,
        "user_id": session.user_id,
        "username": username,
        "title": session.display_title,
        "author": session.display_author,
        "narrator": ", ".join(narrators) if narrators else "Unknown",
        "series": series,
        "cover_url": cover_url,
        "media_type": session.media_type,
        "library_item_id": session.library_item_id,
        "library_id": session.library_id,
        "current_time_seconds": current_time,
        "current_time_formatted": format_time(current_time),
        "total_duration_seconds": duration,
        "total_duration_formatted": format_time(duration),
        "progress_percentage": progress_percentage,
        "progress_minutes": round(current_time / 60),
        "started_at": session.started_at,
        "last_update": session.updated_at,
        "device": device.model or device.client_name,
        "device_info": device_info,
        "media_player": session.media_player,
        "play_method": session.play_method.value,
    }
