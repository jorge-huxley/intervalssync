"""Offline tests for the Chinese sync screen and one-click workflow."""

from __future__ import annotations

import asyncio
import threading

import flet as ft
import pytest

from intervalssync.gui import config as config_module
from intervalssync.gui import sync_tasks, sync_view
from intervalssync.igpsport import core
from intervalssync.igpsport.workout import WorkoutUploadResult


class FakePage:
    platform = ft.PagePlatform.WINDOWS
    theme_mode = ft.ThemeMode.LIGHT

    def __init__(self):
        self.updates = 0
        self.dialogs: list[ft.Control] = []
        self.tasks: list[object] = []

    def update(self) -> None:
        self.updates += 1

    def show_dialog(self, dialog: ft.Control) -> None:
        self.dialogs.append(dialog)

    def run_task(self, handler, *args, **kwargs) -> None:
        self.tasks.append(handler)


class FakeStore:
    def __init__(self, values: dict[str, str | None]):
        self._values = values

    async def get(self, key: str) -> str | None:
        return self._values.get(key)


def _walk(control, seen=None):
    if seen is None:
        seen = set()
    if id(control) in seen:
        return
    seen.add(id(control))
    yield control
    for attr in ("content", "title", "subtitle", "leading", "trailing"):
        child = getattr(control, attr, None)
        if isinstance(child, ft.Control):
            yield from _walk(child, seen)
    for child in getattr(control, "controls", None) or []:
        if isinstance(child, ft.Control):
            yield from _walk(child, seen)
    for option in getattr(control, "options", None) or []:
        yield from _walk(option, seen)


def _all_strings(control) -> list[str]:
    strings: list[str] = []
    for item in _walk(control):
        if isinstance(item, str):
            strings.append(item)
            continue
        for attr in ("value", "label", "helper_text", "helper", "tooltip", "text"):
            value = getattr(item, attr, None)
            if isinstance(value, str) and value:
                strings.append(value)
        content = getattr(item, "content", None)
        if isinstance(content, str):
            strings.append(content)
    return strings


def _button_label(button: ft.Control) -> str:
    content = getattr(button, "content", None)
    if isinstance(content, str):
        return content
    for child in _walk(button):
        if child is button:
            continue
        if isinstance(child, ft.Text) and child.value:
            return str(child.value)
    return ""


def _find_button(view: ft.Control, label: str):
    button_types = (ft.FilledButton, ft.OutlinedButton, ft.TextButton)
    return next(
        control
        for control in _walk(view)
        if isinstance(control, button_types) and _button_label(control) == label
    )


def _metric_value(view: ft.Control, label: str) -> str:
    for control in _walk(view):
        if not isinstance(control, ft.Column):
            continue
        texts = [
            child for child in control.controls if isinstance(child, ft.Text)
        ]
        if len(texts) >= 2 and texts[0].value == label:
            return str(texts[1].value)
    raise AssertionError(f"metric not found: {label}")


def _log_texts(view: ft.Control) -> list[str]:
    log_list = next(
        control for control in _walk(view) if isinstance(control, ft.ListView)
    )
    return [
        str(child.value)
        for child in log_list.controls
        if isinstance(child, ft.Text)
    ]


def _run_bar(view: ft.Control) -> ft.ProgressBar:
    return next(
        control
        for control in _walk(view)
        if isinstance(control, ft.ProgressBar) and control.bar_height == 3
    )


@pytest.fixture
def saved_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "config.json")
    monkeypatch.setattr(sync_view, "get_dropbox_app_key", lambda: None)
    config = config_module.AppConfig(
        igp_user="tester",
        download_dir=str(tmp_path),
        stats_seeded=True,
        lifetime_activities_uploaded=6,
    )
    config_module.save(config)
    return config


def _store() -> FakeStore:
    return FakeStore(
        {
            "igp_password": "test-password",
            "intervals_api_key": "test-api-key",
            "dropbox_refresh_token": None,
        }
    )


def test_sync_view_has_chinese_controls_and_status_area(saved_config):
    page = FakePage()
    view = sync_view.build_sync_view(
        page,
        saved_config,
        _store(),
        igpsport_connected=True,
        intervals_connected=True,
    )
    strings = _all_strings(view)

    for expected in (
        "连接状态",
        "已连接",
        "一键双向同步",
        "仅同步骑行活动",
        "仅推送训练课程",
        "最近同步时间",
        "本次上传活动数量",
        "本次推送训练课程数量",
        "成功数量",
        "失败数量",
        "同步记录",
        "清空日志",
    ):
        assert expected in strings

    assert "Sync activities" not in strings
    assert "Upload workouts" not in strings
    assert "LIFETIME SYNCS" not in strings
    assert _log_texts(view) == ["暂无同步记录。"]

    # The one-click action is the prominent filled button.
    assert isinstance(_find_button(view, "一键双向同步"), ft.FilledButton)
    assert _find_button(view, "仅同步骑行活动").disabled is False
    assert _run_bar(view).visible is False


def test_one_click_shows_real_results_and_restores_ui(saved_config, monkeypatch):
    page = FakePage()
    monkeypatch.setattr(
        sync_view,
        "igpsport_sync",
        lambda sync_config, *, progress=None, on_activity_map=None: (
            progress("Found 2 activities.") if progress else None,
            core.SyncResult(
                uploaded=2,
                linked=1,
                skipped=1,
                failed=0,
                activity_map={"1": "a", "2": "b"},
            ),
        )[-1],
    )
    monkeypatch.setattr(
        sync_view,
        "igp_upload_workouts",
        lambda upload_config, *, progress=None: (
            progress("Found 2 planned workouts.") if progress else None,
            WorkoutUploadResult(
                uploaded=3,
                skipped=1,
                no_steps=1,
                failed=0,
                uploaded_map={"event-1": 101},
            ),
        )[-1],
    )

    view = sync_view.build_sync_view(page, saved_config, _store())
    asyncio.run(_find_button(view, "一键双向同步").on_click(None))

    logs = _log_texts(view)
    joined = "\n".join(logs)
    assert "阶段 1/2：iGPSPORT → Intervals.icu（同步骑行活动）" in logs
    assert "阶段 2/2：Intervals.icu → iGPSPORT（推送训练课程）" in logs
    assert logs.index("阶段 1/2：iGPSPORT → Intervals.icu（同步骑行活动）") < logs.index(
        "阶段 2/2：Intervals.icu → iGPSPORT（推送训练课程）"
    )
    assert "找到 2 条活动。" in logs
    assert "找到 2 个计划训练课程。" in logs
    assert "活动同步：上传成功 2，已存在或跳过 2，失败 0。" in joined
    assert "训练课程推送：推送成功 3，跳过 2，失败 0。" in joined
    assert (
        "训练课程已上传至 iGPSPORT 云端，请打开 iGPSPORT 手机 App 同步至码表。"
        in joined
    )
    assert "本次同步完成" in logs
    assert "尚未同步" not in _all_strings(view)

    assert _metric_value(view, "本次上传活动数量") == "2"
    assert _metric_value(view, "本次推送训练课程数量") == "3"
    assert _metric_value(view, "成功数量") == "5"
    assert _metric_value(view, "失败数量") == "0"
    assert _run_bar(view).visible is False
    assert _find_button(view, "一键双向同步").disabled is False
    assert _find_button(view, "仅同步骑行活动").disabled is False
    assert _find_button(view, "仅推送训练课程").disabled is False

    assert config_module.load().uploaded_activities == {"1": "a", "2": "b"}
    assert config_module.load().uploaded_workouts == {"event-1": 101}
    assert page.dialogs == []
    assert page.tasks == []


def test_first_stage_error_stops_workouts_and_restores_ui(
    saved_config, monkeypatch
):
    page = FakePage()
    workout_called: list[str] = []

    def failing_activity(*_args, **_kwargs):
        raise core.SyncError("iGPSPORT login failed: Password error")

    def workout(*_args, **_kwargs):
        workout_called.append("workout")
        return WorkoutUploadResult(uploaded=1)

    monkeypatch.setattr(sync_view, "igpsport_sync", failing_activity)
    monkeypatch.setattr(sync_view, "igp_upload_workouts", workout)

    view = sync_view.build_sync_view(page, saved_config, _store())
    asyncio.run(_find_button(view, "一键双向同步").on_click(None))

    joined = "\n".join(_log_texts(view))
    assert workout_called == []
    assert "阶段 1 失败" in joined
    assert "训练课程推送：未执行（第一阶段已中断）。" in joined
    assert "同步中断，未完成全部阶段。" in joined
    assert _metric_value(view, "成功数量") == "0"
    assert _metric_value(view, "失败数量") == "1"
    assert _run_bar(view).visible is False
    assert _find_button(view, "一键双向同步").disabled is False
    assert any(
        "同步中断：第一阶段失败" in text
        for dialog in page.dialogs
        for text in _all_strings(dialog)
    )


def test_second_stage_error_preserves_activity_and_restores_ui(
    saved_config, monkeypatch
):
    page = FakePage()

    def activity(*_args, **_kwargs):
        return core.SyncResult(uploaded=1)

    def failing_workout(*_args, **_kwargs):
        raise ConnectionError("network down")

    monkeypatch.setattr(sync_view, "igpsport_sync", activity)
    monkeypatch.setattr(sync_view, "igp_upload_workouts", failing_workout)

    view = sync_view.build_sync_view(page, saved_config, _store())
    asyncio.run(_find_button(view, "一键双向同步").on_click(None))

    joined = "\n".join(_log_texts(view))
    assert "活动同步：上传成功 1，已存在或跳过 0，失败 0。" in joined
    assert "阶段 2 失败" in joined
    assert "同步中断，未完成全部阶段。" in joined
    assert _metric_value(view, "本次上传活动数量") == "1"
    assert _metric_value(view, "成功数量") == "1"
    assert _metric_value(view, "失败数量") == "1"
    assert _run_bar(view).visible is False
    assert _find_button(view, "一键双向同步").disabled is False
    assert any(
        "训练课程推送失败" in text
        for dialog in page.dialogs
        for text in _all_strings(dialog)
    )


def test_one_click_guard_prevents_duplicate_start_and_recovers_on_crash(
    saved_config, monkeypatch
):
    page = FakePage()
    started = threading.Event()
    release = threading.Event()

    def crashing_job(*_args, **_kwargs):
        started.set()
        if not release.wait(10):
            raise RuntimeError("test timeout")
        raise RuntimeError("network failed")

    monkeypatch.setattr(sync_tasks, "run_bidirectional_sync", crashing_job)

    view = sync_view.build_sync_view(page, saved_config, _store())
    button = _find_button(view, "一键双向同步")
    progress_bar = _run_bar(view)

    def run_handler() -> None:
        asyncio.run(button.on_click(None))

    thread = threading.Thread(target=run_handler, daemon=True)
    thread.start()
    try:
        assert started.wait(5)
        assert button.disabled is True
        assert progress_bar.visible is True
        assert _find_button(view, "仅同步骑行活动").disabled is True
        assert _find_button(view, "仅推送训练课程").disabled is True

        # A second click while the first job is blocked must not start work.
        asyncio.run(button.on_click(None))
        assert any(
            "已有同步任务正在进行" in text
            for dialog in page.dialogs
            for text in _all_strings(dialog)
        )
    finally:
        release.set()
        thread.join(5)

    assert not thread.is_alive()
    assert button.disabled is False
    assert progress_bar.visible is False
    assert _find_button(view, "仅同步骑行活动").disabled is False
    assert "同步异常：network failed" in "\n".join(_log_texts(view))
