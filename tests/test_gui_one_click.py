"""Offline tests for the minimal Chinese sync screen and one-click workflow."""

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

    def update(self) -> None:
        self.updates += 1

    def show_dialog(self, dialog: ft.Control) -> None:
        self.dialogs.append(dialog)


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


def _find_by_key(view: ft.Control, key: str):
    return next(
        control for control in _walk(view) if getattr(control, "key", None) == key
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


@pytest.fixture
def saved_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "config.json")
    config = config_module.AppConfig(
        igp_user="tester",
        download_dir=str(tmp_path),
    )
    config_module.save(config)
    return config


def _store() -> FakeStore:
    return FakeStore(
        {
            "igp_password": "test-password",
            "intervals_api_key": "test-api-key",
        }
    )


def test_sync_view_is_minimal_and_hides_log_by_default(saved_config):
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
        "iGPSPORT：已连接",
        "Intervals.icu：已连接",
        "一键双向同步",
        "仅同步骑行活动",
        "仅推送训练课程",
        "同步日志",
    ):
        assert expected in strings

    for forbidden in (
        "Bryton",
        "Dropbox",
        "Ko-fi",
        "赞助",
        "打赏",
        "支持开发",
        "成就",
        "里程碑",
        "LIFETIME SYNCS",
        "关于",
    ):
        assert all(forbidden not in value for value in strings), forbidden

    assert _find_by_key(view, "sync-progress").visible is False
    assert _find_by_key(view, "sync-result").visible is False
    log_tile = _find_by_key(view, "sync-log")
    assert isinstance(log_tile, ft.ExpansionTile)
    assert log_tile.expanded is False
    assert _log_texts(view) == ["暂无同步日志。"]

    assert isinstance(_find_button(view, "一键双向同步"), ft.FilledButton)
    assert _find_button(view, "仅同步骑行活动").disabled is False
    assert _find_button(view, "仅推送训练课程").disabled is False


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
    assert "阶段 1/2 · 同步骑行活动" in logs
    assert "阶段 2/2 · 推送训练课程" in logs
    assert logs.index("阶段 1/2 · 同步骑行活动") < logs.index(
        "阶段 2/2 · 推送训练课程"
    )
    assert "找到 2 条活动。" in logs
    assert "找到 2 个计划训练课程。" in logs
    assert "活动同步：上传成功 2，已存在或跳过 2，失败 0。" in joined
    assert "训练课程推送：推送成功 3，跳过 2，失败 0。" in joined
    assert "同步完成" in logs

    result_area = _find_by_key(view, "sync-result")
    assert result_area.visible is True
    assert _metric_value(view, "活动上传成功") == "2"
    assert _metric_value(view, "训练课程推送成功") == "3"
    assert _metric_value(view, "失败") == "0"
    last_sync = next(
        text
        for text in _all_strings(view)
        if text.startswith("最近同步时间：")
    )
    assert "尚未同步" not in last_sync

    workout_hint = next(
        text
        for text in _walk(view)
        if isinstance(text, ft.Text)
        and str(text.value).startswith("训练课程已上传至 iGPSPORT 云端")
    )
    assert workout_hint.visible is True

    assert _find_by_key(view, "sync-progress").visible is False
    assert _find_by_key(view, "sync-log").expanded is False
    assert _find_button(view, "一键双向同步").disabled is False
    assert _find_button(view, "仅同步骑行活动").disabled is False
    assert _find_button(view, "仅推送训练课程").disabled is False

    assert config_module.load().uploaded_activities == {"1": "a", "2": "b"}
    assert config_module.load().uploaded_workouts == {"event-1": 101}
    assert page.dialogs == []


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
    assert "✗ 活动同步失败" in joined
    assert "已停止后续阶段，未推送训练课程。" in joined
    assert "同步中断，未完成全部阶段。" in joined
    assert _metric_value(view, "活动上传成功") == "0"
    assert _metric_value(view, "训练课程推送成功") == "0"
    assert _metric_value(view, "失败") == "1"
    assert _find_by_key(view, "sync-progress").visible is False
    assert _find_button(view, "一键双向同步").disabled is False
    assert any(
        "同步中断：活动同步失败" in text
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
    assert "✗ 训练课程推送失败" in joined
    assert "同步中断，未完成全部阶段。" in joined
    assert _metric_value(view, "活动上传成功") == "1"
    assert _metric_value(view, "训练课程推送成功") == "0"
    assert _metric_value(view, "失败") == "1"
    assert _find_by_key(view, "sync-progress").visible is False
    assert _find_button(view, "一键双向同步").disabled is False
    assert any(
        "训练课程推送失败" in text
        for dialog in page.dialogs
        for text in _all_strings(dialog)
    )


def test_workout_only_shows_cloud_hint(saved_config, monkeypatch):
    page = FakePage()
    monkeypatch.setattr(
        sync_view,
        "igp_upload_workouts",
        lambda upload_config, *, progress=None: WorkoutUploadResult(
            uploaded=1,
            failed=0,
            uploaded_map={"event-1": 42},
        ),
    )

    view = sync_view.build_sync_view(page, saved_config, _store())
    asyncio.run(_find_button(view, "仅推送训练课程").on_click(None))

    logs = "\n".join(_log_texts(view))
    assert "训练课程推送：推送成功 1，跳过 0，失败 0。" in logs
    assert "训练课程已上传至 iGPSPORT 云端" in logs
    assert _metric_value(view, "训练课程推送成功") == "1"
    workout_hint = next(
        text
        for text in _walk(view)
        if isinstance(text, ft.Text)
        and str(text.value).startswith("训练课程已上传至 iGPSPORT 云端")
    )
    assert workout_hint.visible is True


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
    progress_area = _find_by_key(view, "sync-progress")
    result_area = _find_by_key(view, "sync-result")

    def run_handler() -> None:
        asyncio.run(button.on_click(None))

    thread = threading.Thread(target=run_handler, daemon=True)
    thread.start()
    try:
        assert started.wait(5)
        assert button.disabled is True
        assert progress_area.visible is True
        assert result_area.visible is False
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
    assert progress_area.visible is False
    assert result_area.visible is True
    assert _find_button(view, "仅同步骑行活动").disabled is False
    assert "✗ 同步异常：network failed" in "\n".join(_log_texts(view))
    assert _metric_value(view, "失败") == "1"
