"""Offline tests for the ordered one-click sync controller."""

from __future__ import annotations

import pytest

from intervalssync.gui import config as config_module
from intervalssync.gui import sync_tasks
from intervalssync.igpsport.core import SyncError, SyncResult
from intervalssync.igpsport.workout import WorkoutUploadResult


@pytest.fixture
def saved_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "config.json")
    config = config_module.AppConfig(
        igp_user="tester",
        max_activities=7,
        download_dir=str(tmp_path),
        stats_seeded=True,
    )
    config_module.save(config)
    return config


def test_one_click_runs_activity_then_workout_and_collects_real_counts(
    saved_config,
):
    events: list[str] = []
    stages: list[str] = []

    def activity_sync(sync_config, *, progress=None, on_activity_map=None):
        events.append("activity-start")
        assert sync_config.uploaded_activities == {}
        assert sync_config.max_activities == 7
        if progress:
            progress("Found 2 activities.")
        if on_activity_map:
            on_activity_map(SyncResult(activity_map={"1": "existing-1"}))
        events.append("activity-end")
        return SyncResult(
            uploaded=2,
            linked=1,
            skipped=1,
            failed=0,
            activity_map={"1": "existing-1", "2": "new-2"},
        )

    def workout_upload(upload_config, *, progress=None):
        events.append("workout-start")
        assert upload_config.uploaded_workouts == {}
        if progress:
            progress("Found 2 planned workouts.")
        events.append("workout-end")
        return WorkoutUploadResult(
            uploaded=3,
            skipped=1,
            no_steps=1,
            failed=0,
            uploaded_map={"evt-1": 101},
        )

    result = sync_tasks.run_bidirectional_sync(
        saved_config,
        igp_password="secret",
        intervals_api_key="key",
        progress=lambda _message: None,
        on_stage=stages.append,
        activity_sync_function=activity_sync,
        workout_upload_function=workout_upload,
    )

    assert [event for event in events if event.endswith(("-start", "-end"))] == [
        "activity-start",
        "activity-end",
        "workout-start",
        "workout-end",
    ]
    assert stages == [
        sync_tasks.STAGE_ACTIVITY,
        sync_tasks.STAGE_WORKOUT,
        sync_tasks.STAGE_DONE,
    ]
    assert result.activity_error is None
    assert result.workout_error is None
    assert result.activities is not None
    assert result.workouts is not None
    assert result.activity_uploaded == 2
    assert result.activity_skipped == 2
    assert result.activity_failed == 0
    assert result.workout_uploaded == 3
    assert result.workout_skipped == 2
    assert result.workout_failed == 0
    assert result.success_count == 5
    assert result.failure_count == 0

    # The persistent maps merge the partial checkpoint and final sync result.
    assert saved_config.uploaded_activities == {
        "1": "existing-1",
        "2": "new-2",
    }
    assert saved_config.uploaded_workouts == {"evt-1": 101}
    saved = config_module.load()
    assert saved.uploaded_activities == {"1": "existing-1", "2": "new-2"}
    assert saved.uploaded_workouts == {"evt-1": 101}


def test_activity_stage_exception_stops_before_workout_stage(saved_config):
    called: list[str] = []
    stages: list[str] = []

    def activity_sync(*_args, **_kwargs):
        raise SyncError("iGPSPORT login failed: Password error")

    def workout_upload(*_args, **_kwargs):
        called.append("workout")
        return WorkoutUploadResult(uploaded=99)

    result = sync_tasks.run_bidirectional_sync(
        saved_config,
        igp_password="secret",
        intervals_api_key="key",
        on_stage=stages.append,
        activity_sync_function=activity_sync,
        workout_upload_function=workout_upload,
    )

    assert result.activities is None
    assert result.workouts is None
    assert "Password error" in (result.activity_error or "")
    assert result.workout_error is None
    assert result.stopped_after_activity_error is True
    assert result.failure_count == 1
    assert result.success_count == 0
    assert called == []
    assert stages == [sync_tasks.STAGE_ACTIVITY]


def test_activity_item_failures_do_not_stop_workout_stage(saved_config):
    called: list[str] = []

    def activity_sync(*_args, **_kwargs):
        return SyncResult(failed=2)

    def workout_upload(*_args, **_kwargs):
        called.append("workout")
        return WorkoutUploadResult(uploaded=1)

    result = sync_tasks.run_bidirectional_sync(
        saved_config,
        igp_password="secret",
        intervals_api_key="key",
        activity_sync_function=activity_sync,
        workout_upload_function=workout_upload,
    )

    assert called == ["workout"]
    assert result.activities is not None
    assert result.workouts is not None
    assert result.activity_failed == 2
    assert result.workout_uploaded == 1
    assert result.success_count == 1
    assert result.failure_count == 2


def test_workout_network_error_preserves_activity_result(saved_config):
    stages: list[str] = []

    def activity_sync(*_args, **_kwargs):
        return SyncResult(uploaded=1)

    def workout_upload(*_args, **_kwargs):
        raise ConnectionError("network down")

    result = sync_tasks.run_bidirectional_sync(
        saved_config,
        igp_password="secret",
        intervals_api_key="key",
        on_stage=stages.append,
        activity_sync_function=activity_sync,
        workout_upload_function=workout_upload,
    )

    assert result.activities is not None
    assert result.workouts is None
    assert result.activity_uploaded == 1
    assert "network down" in (result.workout_error or "")
    assert result.stopped_after_activity_error is False
    assert result.success_count == 1
    assert result.failure_count == 1
    assert stages == [
        sync_tasks.STAGE_ACTIVITY,
        sync_tasks.STAGE_WORKOUT,
        sync_tasks.STAGE_DONE,
    ]


def test_network_error_in_activity_stage_is_fatal(saved_config):
    called: list[str] = []

    def activity_sync(*_args, **_kwargs):
        raise ConnectionError("offline")

    def workout_upload(*_args, **_kwargs):
        called.append("workout")
        return WorkoutUploadResult(uploaded=1)

    result = sync_tasks.run_bidirectional_sync(
        saved_config,
        igp_password="secret",
        intervals_api_key="key",
        activity_sync_function=activity_sync,
        workout_upload_function=workout_upload,
    )

    assert called == []
    assert result.activities is None
    assert result.stopped_after_activity_error is True
    assert "offline" in (result.activity_error or "")
    assert result.failure_count == 1
