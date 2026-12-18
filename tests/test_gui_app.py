from __future__ import annotations

import asyncio

import flet as ft

from intervalssync.gui import app
from intervalssync.gui import config as config_module
from intervalssync.gui import secrets as secrets_module
from test_gui_one_click import _all_strings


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

    assert isinstance(column, ft.Column)
    assert column.horizontal_alignment == ft.CrossAxisAlignment.CENTER
    texts = [
        control.value
        for control in column.controls
        if isinstance(control, ft.Text)
    ]
    assert texts == [app.APP_TITLE, app.APP_SUBTITLE]


def test_fixed_bottom_dock_has_only_sync_and_settings():
    nav = app.build_navigation_bar(lambda _: None)

    assert isinstance(nav, ft.NavigationBar)
    assert nav.selected_index == 0
    assert [destination.label for destination in nav.destinations] == [
        "同步",
        "设置",
    ]
    assert nav.destinations[0].selected_icon.color == "#F58220"
    assert nav.destinations[1].selected_icon.color == "#F58220"
    assert (
        nav.destinations[0].icon.color
        == ft.Colors.ON_SURFACE_VARIANT
    )
    assert nav.destinations[1].icon.icon == ft.Icons.SETTINGS_OUTLINED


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
        self.navigation_bar = None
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

    nav = page.navigation_bar
    assert isinstance(nav, app.ft.NavigationBar)
    assert nav.selected_index == 0
    assert len(sync_builds) == 1
    assert "live-sync-view" in _all_strings(page.controls[0])

    class Event:
        control = nav

    nav.selected_index = 1
    asyncio.run(nav.on_change(Event()))
    assert nav.selected_index == 1
    assert len(settings_builds) == 1
    assert "settings-view" in _all_strings(page.controls[0])

    nav.selected_index = 0
    asyncio.run(nav.on_change(Event()))
    assert nav.selected_index == 0
    assert len(sync_builds) == 1
    assert sync_builds[0].refresh_calls == [(True, True)]
    assert "live-sync-view" in _all_strings(page.controls[0])
