"""Flet application entry point, header and fixed bottom Dock."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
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
        alignment=ft.Alignment.CENTER,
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
                    size=28,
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


@dataclass
class BottomDock:
    control: ft.Container
    select: Callable[[int], None]


def build_bottom_dock(
    on_sync: Callable[[ft.ControlEvent], object],
    on_settings: Callable[[ft.ControlEvent], object],
) -> BottomDock:
    """Custom fixed dock with orange underline instead of page.navigation_bar.

    Flet 0.86.1's web client renders page.navigation_bar but not the page's
    regular view content at the same time. Keeping the dock inside the root
    SafeArea gives the same fixed-bottom behavior on Android and web.
    """
    items: list[ft.Container] = []
    refs: list[
        tuple[ft.Icon, ft.Text, ft.Container, str, str]
    ] = []

    def _item(
        index: int,
        label: str,
        selected_icon: str,
        unselected_icon: str,
        on_click: Callable[[ft.ControlEvent], object],
    ) -> ft.Container:
        icon = ft.Icon(
            unselected_icon,
            size=26,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )
        label_text = ft.Text(
            label,
            size=12,
            weight=ft.FontWeight.W_500,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )
        indicator = ft.Container(
            width=32,
            height=3,
            border_radius=2,
            bgcolor=ft.Colors.TRANSPARENT,
        )
        control = ft.Container(
            key=f"dock-{label}",
            expand=True,
            ink=True,
            on_click=on_click,
            padding=ft.Padding(0, 9, 0, 7),
            content=ft.Column(
                spacing=4,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[icon, label_text, indicator],
            ),
        )
        refs.append(
            (icon, label_text, indicator, selected_icon, unselected_icon)
        )
        return control

    items.append(
        _item(
            _TAB_SYNC,
            "同步",
            ft.Icons.SYNC_ROUNDED,
            ft.Icons.SYNC_ROUNDED,
            on_sync,
        )
    )
    items.append(
        _item(
            _TAB_SETTINGS,
            "设置",
            ft.Icons.SETTINGS_ROUNDED,
            ft.Icons.SETTINGS_OUTLINED,
            on_settings,
        )
    )

    def select(index: int) -> None:
        for item_index, (
            icon,
            label,
            indicator,
            selected_icon,
            unselected_icon,
        ) in enumerate(refs):
            selected = item_index == index
            color = (
                theme.BRAND_ORANGE
                if selected
                else ft.Colors.ON_SURFACE_VARIANT
            )
            icon.icon = selected_icon if selected else unselected_icon
            icon.color = color
            label.color = color
            label.weight = (
                ft.FontWeight.W_600 if selected else ft.FontWeight.W_500
            )
            indicator.bgcolor = (
                theme.BRAND_ORANGE
                if selected
                else ft.Colors.TRANSPARENT
            )

    select(_TAB_SYNC)
    control = ft.Container(
        key="bottom-dock",
        bgcolor=ft.Colors.SURFACE,
        border=ft.Border(
            top=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)
        ),
        content=ft.Row(spacing=0, controls=items),
    )
    return BottomDock(control=control, select=select)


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
        bottom_dock.select(_TAB_SYNC)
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
        bottom_dock.select(_TAB_SETTINGS)
        page.update()

    bottom_dock = build_bottom_dock(show_sync, show_settings)

    horizontal_padding = (
        theme.SPACE_MD if is_mobile else theme.SPACE_LG
    )
    page.add(
        ft.SafeArea(
            expand=True,
            content=ft.Column(
                expand=True,
                spacing=0,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[
                    build_header(),
                    ft.Container(
                        content=body,
                        expand=True,
                        padding=ft.Padding(
                            horizontal_padding,
                            0,
                            horizontal_padding,
                            theme.SPACE_MD
                            if is_mobile
                            else theme.SPACE_LG,
                        ),
                    ),
                    bottom_dock.control,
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
