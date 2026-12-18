"""Headless sync jobs shared by the GUI.

The UI view owns buttons, logs, and progress indication. This module owns the
network work and the ordering of the one-click job, so the two directions can
run as one sequential operation without duplicating the core sync logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ..bryton.core import SyncConfig as BrytonSyncConfig
from ..bryton.core import SyncResult as BrytonSyncResult
from ..bryton.core import sync as bryton_sync
from ..bryton.workout import (
    BrytonWorkoutUploadConfig,
    BrytonWorkoutUploadResult,
    apply_uploaded_bryton_workout_map,
    upload_workouts as bryton_upload_workouts,
)
from ..igpsport.core import (
    SyncConfig as IgpSyncConfig,
    SyncResult as IgpSyncResult,
    apply_uploaded_activity_map,
    sync as igpsport_sync,
)
from ..igpsport.workout import (
    WorkoutUploadConfig,
    WorkoutUploadResult,
    apply_uploaded_workout_map,
    upload_workouts as igp_upload_workouts,
)
from . import config as config_module

Progress = Callable[[str], None]
StageCallback = Callable[[str], None]

STAGE_ACTIVITY = "activity"
STAGE_WORKOUT = "workout"
STAGE_DONE = "done"


def _noop(_message: str) -> None:
    pass


@dataclass
class BidirectionalSyncResult:
    """Results of one sequential iGPSPORT <-> intervals.icu operation."""

    activities: IgpSyncResult | None = None
    workouts: WorkoutUploadResult | None = None
    activity_error: str | None = None
    workout_error: str | None = None
    stopped_after_activity_error: bool = False

    @property
    def activity_uploaded(self) -> int:
        return self.activities.uploaded if self.activities is not None else 0

    @property
    def activity_skipped(self) -> int:
        if self.activities is None:
            return 0
        return self.activities.skipped + self.activities.linked

    @property
    def activity_failed(self) -> int:
        if self.activities is not None:
            return self.activities.failed
        return 1 if self.activity_error else 0

    @property
    def workout_uploaded(self) -> int:
        return self.workouts.uploaded if self.workouts is not None else 0

    @property
    def workout_skipped(self) -> int:
        if self.workouts is None:
            return 0
        return self.workouts.skipped + self.workouts.no_steps

    @property
    def workout_failed(self) -> int:
        if self.workouts is not None:
            return self.workouts.failed
        return 1 if self.workout_error else 0

    @property
    def success_count(self) -> int:
        return self.activity_uploaded + self.workout_uploaded

    @property
    def failure_count(self) -> int:
        return self.activity_failed + self.workout_failed


def build_igpsport_activity_config(
    config: config_module.AppConfig,
    *,
    igp_password: str,
    intervals_api_key: str | None,
    dropbox_refresh_token: str | None,
    dropbox_app_key: str | None,
) -> IgpSyncConfig:
    return IgpSyncConfig(
        uploaded_activities=dict(config.uploaded_activities),
        igp_user=config.igp_user,
        igp_password=igp_password,
        igp_region=config.igp_region,
        intervals_api_key=intervals_api_key,
        dropbox_refresh_token=dropbox_refresh_token,
        dropbox_app_key=dropbox_app_key,
        max_activities=config.max_activities,
        download_dir=Path(config.download_dir),
        delete_after_upload=config.delete_after_upload,
        force_resync=config.force_resync,
        activity_type=config.activity_type,
        list_activities=config.step_list_activities,
        get_download_url=config.step_get_download_url,
        download_fit=config.step_download_fit,
        upload_intervals=config.step_upload_intervals,
        upload_dropbox=config.upload_dropbox,
        dropbox_folder=config.dropbox_folder,
        dropbox_date_filenames=config.dropbox_date_filenames,
    )


def build_igpsport_workout_config(
    config: config_module.AppConfig,
    *,
    igp_password: str,
    intervals_api_key: str,
) -> WorkoutUploadConfig:
    return WorkoutUploadConfig(
        igp_user=config.igp_user,
        igp_password=igp_password,
        igp_region=config.igp_region,
        intervals_api_key=intervals_api_key,
        workout_days_ahead=config.workout_days_ahead,
        uploaded_workouts=dict(config.uploaded_workouts),
        force_resync=config.force_resync,
    )


def run_igpsport_activity_sync(
    config: config_module.AppConfig,
    *,
    igp_password: str,
    intervals_api_key: str | None,
    dropbox_refresh_token: str | None = None,
    dropbox_app_key: str | None = None,
    progress: Progress | None = None,
    sync_function: Callable[..., IgpSyncResult] | None = None,
) -> IgpSyncResult:
    """Run iGPSPORT -> intervals.icu and checkpoint verified activity links."""
    sync_function = sync_function or igpsport_sync
    sync_config = build_igpsport_activity_config(
        config,
        igp_password=igp_password,
        intervals_api_key=intervals_api_key,
        dropbox_refresh_token=dropbox_refresh_token,
        dropbox_app_key=dropbox_app_key,
    )

    def persist_activity_map(partial_result: IgpSyncResult) -> None:
        apply_uploaded_activity_map(config.uploaded_activities, partial_result)
        config_module.save(config)

    result = sync_function(
        sync_config,
        progress=progress,
        on_activity_map=persist_activity_map,
    )
    if result.activity_map or result.pruned_keys:
        apply_uploaded_activity_map(config.uploaded_activities, result)
        config_module.save(config)
    return result


def run_igpsport_workout_upload(
    config: config_module.AppConfig,
    *,
    igp_password: str,
    intervals_api_key: str,
    progress: Progress | None = None,
    upload_function: Callable[..., WorkoutUploadResult] | None = None,
) -> WorkoutUploadResult:
    """Run intervals.icu -> iGPSPORT and persist uploaded workout links."""
    upload_function = upload_function or igp_upload_workouts
    upload_config = build_igpsport_workout_config(
        config,
        igp_password=igp_password,
        intervals_api_key=intervals_api_key,
    )
    result = upload_function(upload_config, progress=progress)
    if result.uploaded_map or result.pruned_keys:
        apply_uploaded_workout_map(config.uploaded_workouts, result)
        config_module.save(config)
    return result


def run_bidirectional_sync(
    config: config_module.AppConfig,
    *,
    igp_password: str,
    intervals_api_key: str,
    dropbox_refresh_token: str | None = None,
    dropbox_app_key: str | None = None,
    progress: Progress | None = None,
    on_stage: StageCallback | None = None,
    activity_sync_function: Callable[..., IgpSyncResult] | None = None,
    workout_upload_function: Callable[..., WorkoutUploadResult] | None = None,
) -> BidirectionalSyncResult:
    """Run activities first, then workouts, in one sequential job.

    Per-activity failures are normal results from the core sync and do not stop
    the workflow. An exception (authentication failure, checkpoint write
    failure, network failure outside the core's item-level handling) is treated
    as fatal for the current stage: stage two is not started if stage one
    raises.
    """
    report = progress or _noop
    stage = on_stage or _noop
    result = BidirectionalSyncResult()

    stage(STAGE_ACTIVITY)
    try:
        result.activities = run_igpsport_activity_sync(
            config,
            igp_password=igp_password,
            intervals_api_key=intervals_api_key,
            dropbox_refresh_token=dropbox_refresh_token,
            dropbox_app_key=dropbox_app_key,
            progress=report,
            sync_function=activity_sync_function,
        )
    except Exception as exc:  # noqa: BLE001 — reported to the user by the view
        result.activity_error = str(exc)
        result.stopped_after_activity_error = True
        return result

    stage(STAGE_WORKOUT)
    try:
        result.workouts = run_igpsport_workout_upload(
            config,
            igp_password=igp_password,
            intervals_api_key=intervals_api_key,
            progress=report,
            upload_function=workout_upload_function,
        )
    except Exception as exc:  # noqa: BLE001 — reported to the user by the view
        result.workout_error = str(exc)

    stage(STAGE_DONE)
    return result


def build_bryton_activity_config(
    config: config_module.AppConfig,
    *,
    bryton_password: str,
    intervals_api_key: str | None,
    dropbox_refresh_token: str | None,
    dropbox_app_key: str | None,
) -> BrytonSyncConfig:
    return BrytonSyncConfig(
        bryton_email=config.bryton_user,
        bryton_password=bryton_password,
        intervals_api_key=intervals_api_key,
        dropbox_refresh_token=dropbox_refresh_token,
        dropbox_app_key=dropbox_app_key,
        bryton_region=config.bryton_region,
        max_activities=config.max_activities,
        download_dir=Path(config.download_dir),
        delete_after_upload=config.delete_after_upload,
        force_resync=config.force_resync,
        activity_type=config.activity_type,
        list_activities=config.step_list_activities,
        download_fit=config.step_download_fit,
        upload_intervals=config.step_upload_intervals,
        upload_dropbox=config.upload_dropbox,
        dropbox_folder=config.dropbox_folder,
        dropbox_date_filenames=config.dropbox_date_filenames,
    )


def run_bryton_activity_sync(
    config: config_module.AppConfig,
    *,
    bryton_password: str,
    intervals_api_key: str | None,
    dropbox_refresh_token: str | None = None,
    dropbox_app_key: str | None = None,
    progress: Progress | None = None,
    sync_function: Callable[..., BrytonSyncResult] | None = None,
) -> BrytonSyncResult:
    sync_function = sync_function or bryton_sync
    sync_config = build_bryton_activity_config(
        config,
        bryton_password=bryton_password,
        intervals_api_key=intervals_api_key,
        dropbox_refresh_token=dropbox_refresh_token,
        dropbox_app_key=dropbox_app_key,
    )
    return sync_function(sync_config, progress=progress)


def run_bryton_workout_upload(
    config: config_module.AppConfig,
    *,
    bryton_password: str,
    intervals_api_key: str,
    progress: Progress | None = None,
    upload_function: Callable[..., BrytonWorkoutUploadResult] | None = None,
) -> BrytonWorkoutUploadResult:
    upload_function = upload_function or bryton_upload_workouts
    upload_config = BrytonWorkoutUploadConfig(
        bryton_email=config.bryton_user,
        bryton_password=bryton_password,
        intervals_api_key=intervals_api_key,
        workout_days_ahead=config.workout_days_ahead,
        uploaded_workouts=dict(config.uploaded_bryton_workouts),
        force_resync=config.force_resync,
        bryton_region=config.bryton_region,
    )
    result = upload_function(upload_config, progress=progress)
    if result.uploaded_map or result.pruned_keys:
        apply_uploaded_bryton_workout_map(config.uploaded_bryton_workouts, result)
        config_module.save(config)
    return result
