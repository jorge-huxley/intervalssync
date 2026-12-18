"""On-demand credential checks used by the settings page."""

from __future__ import annotations

import requests

from .. import intervals_icu
from ..igpsport import core as igpsport_core


def check_igpsport_connection(user: str, password: str, region: str) -> None:
    """Raise if the iGPSPORT account cannot log in."""
    session = requests.Session()
    igpsport_core.login(session, user, password, region)


def check_intervals_connection(api_key: str) -> None:
    """Raise if the intervals.icu API key is rejected."""
    intervals_icu.fetch_athlete_weight(api_key)
