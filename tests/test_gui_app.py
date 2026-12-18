from __future__ import annotations

import asyncio

import flet as ft

from intervalssync.gui import app
from intervalssync.gui import config as config_module
from intervalssync.gui import secrets as secrets_module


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
