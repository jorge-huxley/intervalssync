"""Non-secret GUI settings persisted as JSON.

Secrets never live here — they go to the OS vault via ``secrets.py``. This
file holds the iGPSPORT account identifier, the sync window and the dynamic
activity/workout link maps.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from platformdirs import user_config_dir, user_downloads_dir

APP_NAME = "intervalssync"

CONFIG_DIR = Path(user_config_dir(APP_NAME, appauthor=False))
CONFIG_PATH = CONFIG_DIR / "config.json"


def _default_download_dir() -> str:
    return str(Path(user_downloads_dir()) / "intervalssync-fit")


@dataclass
class AppConfig:
    igp_user: str = ""
    igp_region: str = "international"
    max_activities: int = 5
    download_dir: str = field(default_factory=_default_download_dir)
    # Internal sync behavior kept for compatibility with existing installs.
    # These advanced options are intentionally not shown in the minimal UI.
    delete_after_upload: bool = True
    # Re-download/re-upload activities even if already on intervals.icu.
    force_resync: bool = False
    activity_type: str = ""
    step_list_activities: bool = True
    step_get_download_url: bool = True
    step_download_fit: bool = True
    step_upload_intervals: bool = True
    # iGPSPORT ride id (decimal string) → intervals.icu activity id.
    uploaded_activities: dict[str, str] = field(default_factory=dict)
    # Planned workouts: intervals.icu event id → iGPSPORT workoutId.
    uploaded_workouts: dict[str, int] = field(default_factory=dict)
    # How many calendar days of planned workouts to upload (1 = today only).
    workout_days_ahead: int = 1


def load() -> AppConfig:
    """Load config from disk, falling back to defaults."""
    data: dict = {}
    if CONFIG_PATH.exists():
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    # Removed integrations and obsolete options remain accepted in old files
    # and are ignored here. They are preserved on save so upgrading never
    # destroys a user's existing configuration.
    return AppConfig(
        **{key: value for key, value in data.items() if key in AppConfig.__annotations__}
    )


def save(config: AppConfig) -> None:
    """Save current settings while retaining unknown legacy fields."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    data: dict = {}
    if CONFIG_PATH.exists():
        try:
            existing = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            existing = {}
        if isinstance(existing, dict):
            data.update(existing)
    data.update(asdict(config))
    CONFIG_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
