"""Offline tests for the Chinese, simplified settings page."""

from __future__ import annotations

import asyncio

import flet as ft

from intervalssync.gui import connection_check
from intervalssync.gui import secrets as secrets_module
from intervalssync.gui import settings_view

from test_gui_one_click import FakePage, _all_strings, _find_button, _walk


class FakeStore:
    def __init__(self, values: dict[str, str | None]):
        self._values = values

    async def get(self, key: str) -> str | None:
        return self._values.get(key)

    async def set(self, key: str, value: str) -> None:
        self._values[key] = value

    async def delete(self, key: str) -> None:
        self._values.pop(key, None)


async def _noop() -> None:
    pass


def _store() -> FakeStore:
    return FakeStore(
        {
            secrets_module.IGP_PASSWORD: "test-password",
            secrets_module.INTERVALS_API_KEY: "test-api-key",
        }
    )


def _build(page, config):
    return asyncio.run(
        settings_view.build_settings_view(
            page,
            config,
            _store(),
            on_saved=_noop,
        )
    )


def _advanced_tile(view):
    return next(
        control
        for control in _walk(view)
        if isinstance(control, ft.ExpansionTile)
        and "高级设置" in _all_strings(control)
    )


def test_settings_page_is_chinese_and_moves_optional_sources_to_advanced(tmp_path):
    page = FakePage()
    config = settings_view.config_module.AppConfig(
        igp_user="tester",
        stats_seeded=True,
    )

    view = _build(page, config)
    strings = _all_strings(view)
    for expected in (
        "设置",
        "iGPSPORT 账号（邮箱）",
        "iGPSPORT 登录密码",
        "中国区",
        "国际区",
        "Intervals.icu API Key",
        "测试连接",
        "活动同步设置",
        "训练课程同步设置",
        "保存设置",
        "高级设置",
    ):
        assert expected in strings
    assert any(
        text.startswith("连接状态：iGPSPORT") for text in strings
    )
    assert "Enable iGPSPORT" not in strings
    assert "Save settings" not in strings

    advanced = _advanced_tile(view)
    assert advanced.expanded is False
    advanced_strings = _all_strings(advanced)
    assert "启用 Bryton Active" in advanced_strings
    assert "连接 Dropbox" in advanced_strings
    assert "iGPSPORT 账号档案" in advanced_strings
    assert "文件存储" in advanced_strings
    assert "更多活动同步选项" in advanced_strings

    # The basic area keeps the credentials and the training reminder.
    assert "训练课程上传到 iGPSPORT 云端后，请打开 iGPSPORT 手机 App 同步至码表。" in strings
    assert "保存设置" not in advanced_strings


def test_test_connection_button_updates_status(tmp_path, monkeypatch):
    page = FakePage()
    config = settings_view.config_module.AppConfig(
        igp_user="tester",
        stats_seeded=True,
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

    view = _build(page, config)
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
