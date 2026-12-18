"""Flet application entry point, header and fixed bottom Dock."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Callable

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

_TAB_SYNC = 0
_TAB_SETTINGS = 1


def _assets_dir() -> str:
    dev_assets = Path(__file__).resolve().parents[3] / "assets"
    if dev_assets.is_dir():
        return str(dev_assets)
    return "assets"


def build_header() -> ft.Container:
    """Centered page heading matching the approved reference hierarchy."""
    return ft.Container(
        padding=ft.Padding(
            theme.SPACE_MD,
            theme.SPACE_MD,
            theme.SPACE_MD,
            theme.SPACE_SM,
        ),
        content=ft.Column(
            spacing=4,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                theme.display_text(
                    APP_TITLE,
                    size=26,
                    weight=ft.FontWeight.W_700,
                    color=ft.Colors.ON_SURFACE,
                ),
                ft.Text(
                    APP_SUBTITLE,
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
        ),
    )


def build_navigation_bar(
    on_change: Callable[[ft.ControlEvent], object],
) -> ft.NavigationBar:
    """Fixed bottom Dock with only 同步 and 设置 destinations."""
    return ft.NavigationBar(
        selected_index=_TAB_SYNC,
        on_change=on_change,
        destinations=[
            ft.NavigationBarDestination(
                icon=ft.Icon(
                    ft.Icons.SYNC_ROUNDED,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                selected_icon=ft.Icon(
                    ft.Icons.SYNC_ROUNDED,
                    color=theme.BRAND_ORANGE,
                ),
                label="同步",
            ),
            ft.NavigationBarDestination(
                icon=ft.Icon(
                    ft.Icons.SETTINGS_OUTLINED,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                selected_icon=ft.Icon(
                    ft.Icons.SETTINGS_ROUNDED,
                    color=theme.BRAND_ORANGE,
                ),
                label="设置",
            ),
        ],
    )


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
    current_tab = _TAB_SYNC
    is_mobile = page.platform in _MOBILE
    sync_handle = None
    sync_scroll: ft.Control | None = None
    nav_bar: ft.NavigationBar

    def _scrollable(view: ft.Control) -> ft.Control:
        return ft.Column([view], scroll=ft.ScrollMode.AUTO, expand=True)

    async def show_sync(_: ft.ControlEvent | None = None) -> None:
        nonlocal current_tab, sync_handle, sync_scroll
        current_tab = _TAB_SYNC
        igpsport_connected, intervals_connected = await _connection_flags(
            config, store
        )
        if sync_handle is None:
            sync_handle = build_sync_view(
                page,
                config,
                store,
                igpsport_connected=igpsport_connected,
                intervals_connected=intervals_connected,
            )
            sync_scroll = _scrollable(sync_handle.control)
        else:
            # Keep the live sync control (and therefore its log/result state)
            # when switching between Dock destinations.
            sync_handle.refresh_connections(
                igpsport_connected, intervals_connected
            )
        body.content = sync_scroll
        nav_bar.selected_index = _TAB_SYNC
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
        nav_bar.selected_index = _TAB_SETTINGS
        page.update()

    async def on_nav_change(event: ft.ControlEvent) -> None:
        if event.control.selected_index == _TAB_SYNC:
            await show_sync()
        else:
            await show_settings()

    nav_bar = build_navigation_bar(on_nav_change)
    page.navigation_bar = nav_bar

    horizontal_padding = (
        theme.SPACE_MD if is_mobile else theme.SPACE_LG
    )
    page.add(
        ft.SafeArea(
            expand=True,
            bottom=False,
            content=ft.Column(
                expand=True,
                spacing=0,
                controls=[
                    build_header(),
                    ft.Container(
                        content=body,
                        expand=True,
                        padding=ft.Padding(
                            horizontal_padding,
                            0,
                            horizontal_padding,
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
