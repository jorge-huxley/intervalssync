from __future__ import annotations

import asyncio

import flet as ft

from intervalssync.gui import app
from intervalssync.gui import config as config_module
from intervalssync.gui import secrets as secrets_module
from test_gui_one_click import _all_strings, _find_by_key


class FakeStore:
    def __init__(self, values: dict[str, str]):
        self.values = values

    async def get(self, key: str):
        return self.values.get(key)


def test_app_uses_minimal_igpsport_branding():
    assert app.APP_TITLE == "iGPSPORT同步助手"
    assert app.APP_SUBTITLE == "iGPSPORT ↔ Intervals.icu"
    assert not hasattr(app, "_supports_permission_handler")


def test_secret_store_uses_native_keychain_on_macos():
    store, storage = app._secret_store_for_platform(ft.PagePlatform.MACOS)

    assert isinstance(store, secrets_module.MacOSKeychainStore)
    assert storage is None


def test_secret_store_uses_flet_secure_storage_elsewhere():
    store, storage = app._secret_store_for_platform(ft.PagePlatform.WINDOWS)

    assert isinstance(store, secrets_module.FletSecureStorage)
    assert storage is not None


def test_has_credentials_requires_igpsport_password_and_api_key():
    config = config_module.AppConfig(igp_user="rider@example.com")
    store = FakeStore({secrets_module.IGP_PASSWORD: "password"})

    assert asyncio.run(app._has_credentials(config, store)) is False
    store.values[secrets_module.INTERVALS_API_KEY] = "api-key"
    assert asyncio.run(app._has_credentials(config, store)) is True


def test_connection_flags_and_missing_account():
    config = config_module.AppConfig(igp_user="rider@example.com")
    store = FakeStore(
        {
            secrets_module.IGP_PASSWORD: "password",
            secrets_module.INTERVALS_API_KEY: "api-key",
        }
    )
    assert asyncio.run(app._connection_flags(config, store)) == (True, True)

    empty_store = FakeStore({})
    assert asyncio.run(app._connection_flags(config, empty_store)) == (False, False)


def test_header_is_centered_with_brand_title():
    header = app.build_header()
    column = header.content

    assert header.alignment == ft.Alignment.CENTER
    assert isinstance(column, ft.Column)
    assert column.horizontal_alignment == ft.CrossAxisAlignment.CENTER
    texts = [
        control.value
        for control in column.controls
        if isinstance(control, ft.Text)
    ]
    assert texts == [app.APP_TITLE, app.APP_SUBTITLE]


def test_fixed_bottom_dock_has_only_sync_and_settings():
    dock = app.build_bottom_dock(lambda _: None, lambda _: None)

    assert isinstance(dock, app.BottomDock)
    bar = dock.control
    assert bar.key == "bottom-dock"
    assert bar.bgcolor == ft.Colors.SURFACE
    assert bar.border.top.color == ft.Colors.OUTLINE_VARIANT
    items = bar.content.controls
    assert [item.key for item in items] == ["dock-同步", "dock-设置"]

    sync_icon, sync_label, sync_indicator = items[0].content.controls
    settings_icon, settings_label, settings_indicator = (
        items[1].content.controls
    )
    assert sync_icon.color == "#FF4F23"
    assert sync_label.color == "#FF4F23"
    assert sync_indicator.bgcolor == "#FF4F23"
    assert settings_icon.icon == ft.Icons.SETTINGS_OUTLINED
    assert settings_icon.color == ft.Colors.ON_SURFACE_VARIANT
    assert settings_label.color == ft.Colors.ON_SURFACE_VARIANT
    assert settings_indicator.bgcolor == ft.Colors.TRANSPARENT

    dock.select(1)
    assert sync_indicator.bgcolor == ft.Colors.TRANSPARENT
    assert settings_icon.icon == ft.Icons.SETTINGS_ROUNDED
    assert settings_icon.color == "#FF4F23"
    assert settings_label.color == "#FF4F23"
    assert settings_indicator.bgcolor == "#FF4F23"


class FakePage:
    platform = ft.PagePlatform.ANDROID

    def __init__(self):
        self.title = None
        self.theme_mode = None
        self.theme = None
        self.dark_theme = None
        self.fonts = None
        self.bgcolor = None
        self.padding = None
        self.on_platform_brightness_change = None
        self.services: list[object] = []
        self.controls: list[ft.Control] = []
        self.dialogs: list[ft.Control] = []
        self.updates = 0

    def add(self, *controls: ft.Control) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        self.updates += 1

    def show_dialog(self, dialog: ft.Control) -> None:
        self.dialogs.append(dialog)


def test_dock_switch_keeps_live_sync_view_and_refreshes_connections(
    monkeypatch,
):
    config = config_module.AppConfig(igp_user="rider@example.com")
    store = FakeStore(
        {
            secrets_module.IGP_PASSWORD: "password",
            secrets_module.INTERVALS_API_KEY: "api-key",
        }
    )
    page = FakePage()
    sync_builds: list[object] = []
    settings_builds: list[object] = []

    class FakeSyncHandle:
        def __init__(self):
            self.control = ft.Text("live-sync-view")
            self.refresh_calls: list[tuple[bool, bool]] = []

        def refresh_connections(self, igpsport: bool, intervals: bool) -> None:
            self.refresh_calls.append((igpsport, intervals))

    def fake_build_sync(*args, **kwargs):
        handle = FakeSyncHandle()
        sync_builds.append(handle)
        return handle

    async def fake_build_settings(*args, **kwargs):
        settings_builds.append(kwargs)
        return ft.Text("settings-view")

    monkeypatch.setattr(config_module, "load", lambda: config)
    monkeypatch.setattr(
        app, "_secret_store_for_platform", lambda platform: (store, None)
    )
    monkeypatch.setattr(app, "build_sync_view", fake_build_sync)
    monkeypatch.setattr(app, "build_settings_view", fake_build_settings)

    asyncio.run(app._app(page))

    assert not hasattr(page, "navigation_bar")
    root = page.controls[0]
    assert isinstance(root, ft.SafeArea)
    assert isinstance(root.content, ft.Column)
    assert root.expand is True
    dock = _find_by_key(root, "bottom-dock")
    assert dock.bgcolor == ft.Colors.SURFACE
    assert len(sync_builds) == 1
    assert "live-sync-view" in _all_strings(root)

    settings_item = _find_by_key(root, "dock-设置")
    settings_icon, settings_label, settings_indicator = (
        settings_item.content.controls
    )
    asyncio.run(settings_item.on_click(None))
    assert settings_icon.color == "#FF4F23"
    assert settings_indicator.bgcolor == "#FF4F23"
    assert len(settings_builds) == 1
    assert "settings-view" in _all_strings(root)

    sync_item = _find_by_key(root, "dock-同步")
    _, _, sync_indicator = sync_item.content.controls
    asyncio.run(sync_item.on_click(None))
    assert sync_indicator.bgcolor == "#FF4F23"
    assert settings_indicator.bgcolor == ft.Colors.TRANSPARENT
    assert len(sync_builds) == 1
    assert sync_builds[0].refresh_calls == [(True, True)]
    assert "live-sync-view" in _all_strings(root)
