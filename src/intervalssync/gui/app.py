"""Flet application entry point and view routing."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import flet as ft
from flet_secure_storage import SecureStorage

from . import config as config_module
from . import secrets as secrets_module
from .settings_view import build_settings_view
from .sync_view import build_sync_view
from . import theme


_DESKTOP = {ft.PagePlatform.WINDOWS, ft.PagePlatform.MACOS, ft.PagePlatform.LINUX}
_MOBILE = {ft.PagePlatform.ANDROID, ft.PagePlatform.ANDROID_TV, ft.PagePlatform.IOS}

APP_TITLE = "iGPSPORT同步助手"
APP_SUBTITLE = "iGPSPORT ↔ Intervals.icu"


def _assets_dir() -> str:
    dev_assets = Path(__file__).resolve().parents[3] / "assets"
    if dev_assets.is_dir():
        return str(dev_assets)
    return "assets"


_TAB_SYNC = 0
_TAB_SETTINGS = 1


async def _has_credentials(
    config: config_module.AppConfig,
    store: secrets_module.SecretStore,
) -> bool:
    return bool(
        config.igp_user
        and await store.get(secrets_module.IGP_PASSWORD)
        and await store.get(secrets_module.INTERVALS_API_KEY)
    )


async def _connection_flags(
    config: config_module.AppConfig,
    store: secrets_module.SecretStore,
) -> tuple[bool, bool]:
    """Return local connection indicators for iGPSPORT and intervals.icu."""
    igpsport = bool(
        config.igp_user and await store.get(secrets_module.IGP_PASSWORD)
    )
    intervals = bool(await store.get(secrets_module.INTERVALS_API_KEY))
    return igpsport, intervals


def _secret_store_for_platform(
    platform: ft.PagePlatform,
) -> tuple[secrets_module.SecretStore, SecureStorage | None]:
    if platform == ft.PagePlatform.MACOS:
        return secrets_module.MacOSKeychainStore(), None

    storage = SecureStorage()
    return secrets_module.FletSecureStorage(storage), storage


async def _app(page: ft.Page) -> None:
    page.title = APP_TITLE
    page.theme_mode = ft.ThemeMode.SYSTEM
    theme.apply_page_theme(page)
    page.padding = 0
    page.bgcolor = theme.palette(page)["bg"]

    if page.platform in _DESKTOP:
        page.window.width = 600
        page.window.height = 760
        page.window.min_width = 400
        page.window.min_height = 560

    def _on_platform_brightness_change(_: ft.Event) -> None:
        # Semantic Material colors are resolved by Flutter against the active
        # theme; nudging the page guarantees the new theme is painted even on
        # clients that do not rebuild the root Scaffold automatically.
        page.update()

    page.on_platform_brightness_change = _on_platform_brightness_change

    config = config_module.load()

    store, storage = _secret_store_for_platform(page.platform)
    if storage is not None:
        page.services.append(storage)

    def _private_download_dir() -> str:
        base = os.getenv("FLET_APP_STORAGE_DATA") or tempfile.gettempdir()
        return str(Path(base) / "intervalssync-fit")

    def apply_download_location() -> None:
        if page.platform in _MOBILE:
            config.download_dir = _private_download_dir()

    apply_download_location()

    body = ft.Container(expand=True)
    header_slot = ft.Container()
    current_tab = _TAB_SYNC
    is_mobile = page.platform in _MOBILE

    def _refresh_bg() -> None:
        page.bgcolor = theme.palette(page)["bg"]

    def _scrollable(view: ft.Control) -> ft.Control:
        return ft.Column([view], scroll=ft.ScrollMode.AUTO, expand=True)

    def _header() -> ft.Container:
        colors = theme.palette(page)
        return ft.Container(
            content=ft.Column(
                spacing=2,
                controls=[
                    theme.display_text(APP_TITLE, size=20, color=colors["text"]),
                    ft.Text(APP_SUBTITLE, size=11, color=colors["text_muted"]),
                ],
            ),
            padding=ft.Padding(
                theme.SPACE_LG,
                theme.SPACE_MD,
                theme.SPACE_LG,
                theme.SPACE_SM,
            ),
            bgcolor=colors["bg"],
        )

    async def show_sync(_: ft.ControlEvent | None = None) -> None:
        nonlocal current_tab
        current_tab = _TAB_SYNC
        igpsport_connected, intervals_connected = await _connection_flags(
            config, store
        )
        sync_screen = build_sync_view(
            page,
            config,
            store,
            igpsport_connected=igpsport_connected,
            intervals_connected=intervals_connected,
        )
        body.content = _scrollable(
            sync_screen.control
        )
        header_slot.content = _header()
        _update_nav()
        _refresh_bg()
        page.update()

    async def show_settings(_: ft.ControlEvent | None = None) -> None:
        nonlocal current_tab
        current_tab = _TAB_SETTINGS
        body.content = _scrollable(
            await build_settings_view(
                page,
                config,
                store,
                on_saved=show_sync,
            )
        )
        header_slot.content = _header()
        _update_nav()
        _refresh_bg()
        page.update()

    sync_tab = ft.TextButton("同步", on_click=show_sync)
    settings_tab = ft.TextButton("设置", on_click=show_settings)
    tabs = ft.Container(
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            controls=[sync_tab, settings_tab],
        ),
        padding=ft.Padding(0, 0, 0, theme.SPACE_XS),
    )

    def _update_nav() -> None:
        colors = theme.palette(page)
        for idx, btn in enumerate((sync_tab, settings_tab)):
            active = idx == current_tab
            btn.style = ft.ButtonStyle(
                color=colors["accent"] if active else colors["text_muted"],
                bgcolor=colors["accent_soft"] if active else ft.Colors.TRANSPARENT,
                shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_SM),
                padding=ft.Padding(
                    theme.SPACE_MD, theme.SPACE_XS, theme.SPACE_MD, theme.SPACE_XS
                ),
            )

    page.add(
        ft.SafeArea(
            expand=True,
            content=ft.Column(
                expand=True,
                spacing=0,
                controls=[
                    header_slot,
                    tabs,
                    ft.Container(
                        content=body,
                        expand=True,
                        padding=ft.Padding(
                            theme.SPACE_LG,
                            0,
                            theme.SPACE_LG,
                            theme.SPACE_MD if is_mobile else theme.SPACE_LG,
                        ),
                    ),
                ],
            ),
        )
    )

    if await _has_credentials(config, store):
        await show_sync()
    else:
        await show_settings()


def main() -> None:
    ft.run(_app, assets_dir=_assets_dir())


if __name__ == "__main__":
    main()
