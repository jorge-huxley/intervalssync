"""Offline tests for the minimal settings screen."""

from __future__ import annotations

import asyncio

import flet as ft

from intervalssync import __version__
from intervalssync.gui import config as config_module
from intervalssync.gui import connection_check
from intervalssync.gui import secrets as secrets_module
from intervalssync.gui import settings_view

from test_gui_one_click import FakePage, _all_strings, _find_button, _walk


class FakeStore:
    def __init__(self, values: dict[str, str | None] | None = None):
        self.values = dict(values or {})

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def set(self, key: str, value: str) -> None:
        self.values[key] = value

    async def delete(self, key: str) -> None:
        self.values.pop(key, None)


async def _noop() -> None:
    pass


def _find_field(view: ft.Control, label: str) -> ft.TextField:
    return next(
        control
        for control in _walk(view)
        if isinstance(control, ft.TextField) and control.label == label
    )


def _build(page, config, store=None):
    return asyncio.run(
        settings_view.build_settings_view(
            page,
            config,
            store or FakeStore(),
            on_saved=_noop,
        )
    )


def test_settings_page_only_contains_required_configuration(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "config.json")
    page = FakePage()
    config = config_module.AppConfig(igp_user="tester")
    store = FakeStore(
        {
            secrets_module.IGP_PASSWORD: "test-password",
            secrets_module.INTERVALS_API_KEY: "test-api-key",
        }
    )

    view = _build(page, config, store)
    strings = _all_strings(view)
    for expected in (
        "设置",
        "iGPSPORT 账号",
        "iGPSPORT 密码",
        "iGPSPORT 区服",
        "中国区",
        "国际区",
        "Intervals.icu API Key",
        "活动同步数量",
        "训练课程同步时间范围（天）",
        "测试连接",
        "保存设置",
        f"版本号：{__version__}",
    ):
        assert expected in strings

    for forbidden in (
        "Bryton",
        "Dropbox",
        "高级设置",
        "启用 iGPSPORT",
        "账号档案",
        "文件存储",
        "支持开发",
        "赞助",
        "打赏",
        "成就",
        "里程碑",
    ):
        assert all(forbidden not in value for value in strings), forbidden


def test_test_connection_button_updates_status(tmp_path, monkeypatch):
    page = FakePage()
    config = config_module.AppConfig(igp_user="tester")
    store = FakeStore(
        {
            secrets_module.IGP_PASSWORD: "test-password",
            secrets_module.INTERVALS_API_KEY: "test-api-key",
        }
    )
    checks: list[str] = []
    monkeypatch.setattr(
        connection_check,
        "check_igpsport_connection",
        lambda *args: checks.append("igpsport"),
    )
    monkeypatch.setattr(
        connection_check,
        "check_intervals_connection",
        lambda *args: checks.append("intervals"),
    )

    view = _build(page, config, store)
    button = _find_button(view, "测试连接")
    asyncio.run(button.on_click(None))

    assert sorted(checks) == ["igpsport", "intervals"]
    assert button.disabled is False
    status = next(
        text
        for text in _all_strings(view)
        if text.startswith("连接状态：iGPSPORT")
    )
    assert status == "连接状态：iGPSPORT 已连接 · Intervals.icu 已连接"
    assert any(
        "连接测试通过。" in text
        for dialog in page.dialogs
        for text in _all_strings(dialog)
    )


def test_settings_uses_brand_primary_and_theme_surface_styles(tmp_path):
    page = FakePage()
    view = _build(page, config_module.AppConfig(), FakeStore())

    save = _find_button(view, "保存设置")
    assert isinstance(save, ft.FilledButton)
    assert save.style.bgcolor[ft.ControlState.DEFAULT] == "#FF4F23"
    assert save.style.color[ft.ControlState.DEFAULT] == "#FFFFFF"

    test = _find_button(view, "测试连接")
    assert isinstance(test, ft.OutlinedButton)
    assert test.style.side.color == ft.Colors.OUTLINE_VARIANT

    region = next(
        control
        for control in _walk(view)
        if isinstance(control, ft.Dropdown)
        and control.label == "iGPSPORT 区服"
    )
    assert region.expand is True

    cards = [
        control
        for control in _walk(view)
        if isinstance(control, ft.Container)
        and control.bgcolor == ft.Colors.SURFACE_CONTAINER_LOW
    ]
    assert cards
    assert any(
        isinstance(control, ft.Divider)
        and control.color == ft.Colors.OUTLINE_VARIANT
        for control in _walk(view)
    )


def test_save_persists_only_required_fields_and_secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "config.json")
    page = FakePage()
    config = config_module.AppConfig()
    store = FakeStore()
    saved: list[bool] = []

    async def on_saved() -> None:
        saved.append(True)

    view = asyncio.run(
        settings_view.build_settings_view(page, config, store, on_saved=on_saved)
    )
    _find_field(view, "iGPSPORT 账号").value = "rider@example.com"
    _find_field(view, "iGPSPORT 密码").value = "new-password"
    _find_field(view, "Intervals.icu API Key").value = "new-api-key"
    _find_field(view, "活动同步数量").value = "8"
    _find_field(view, "训练课程同步时间范围（天）").value = "3"

    asyncio.run(_find_button(view, "保存设置").on_click(None))

    assert config.igp_user == "rider@example.com"
    assert config.max_activities == 8
    assert config.workout_days_ahead == 3
    assert store.values[secrets_module.IGP_PASSWORD] == "new-password"
    assert store.values[secrets_module.INTERVALS_API_KEY] == "new-api-key"
    assert saved == [True]
    assert config_module.load().igp_user == "rider@example.com"


def test_save_requires_api_key(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "config.json")
    page = FakePage()
    config = config_module.AppConfig(igp_user="tester")
    store = FakeStore({secrets_module.IGP_PASSWORD: "test-password"})

    view = _build(page, config, store)
    _find_field(view, "Intervals.icu API Key").value = ""
    asyncio.run(_find_button(view, "保存设置").on_click(None))

    assert any(
        "请填写 Intervals.icu API Key" in text
        for dialog in page.dialogs
        for text in _all_strings(dialog)
    )
