"""Shared visual tokens for the Flet GUI.

All non-brand colors are Material semantic roles (``surface``, ``onSurface``,
``primary`` ...). The Flutter client resolves those roles from the active light
or dark color scheme, so controls update immediately when Android changes
brightness without rebuilding the Python view tree.
"""

from __future__ import annotations

import flet as ft

# Brand accent from the new UI specification. This exact color is used for the
# primary CTA, the selected Dock destination and progress accents in both themes.
BRAND_ORANGE = "#F58220"
BRAND_ORANGE_HOVER = "#E47414"
BRAND_ORANGE_PRESSED = "#CF670E"
ON_BRAND = "#FFFFFF"
# Secondary platform identity color (Intervals.icu). Kept separate from the
# iGPSPORT brand orange used for the CTA and selected navigation.
INTERVALS_BLUE = "#2F80ED"

# Backwards-compatible aliases for callers/tests from the previous UI.
ACCENT = BRAND_ORANGE
ACCENT_LIGHT = BRAND_ORANGE

FONT_BODY = "DMSans"
FONT_DISPLAY = "Outfit"

RADIUS_SM = 10
RADIUS_MD = 14
RADIUS_LG = 20

SPACE_XS = 6
SPACE_SM = 10
SPACE_MD = 16
SPACE_LG = 24
SPACE_XL = 32

_MOBILE_PLATFORMS = {
    ft.PagePlatform.ANDROID,
    ft.PagePlatform.ANDROID_TV,
    ft.PagePlatform.IOS,
}


def is_mobile(page: ft.Page) -> bool:
    return page.platform in _MOBILE_PLATFORMS


def is_dark(page: ft.Page) -> bool:
    mode = page.theme_mode
    if mode == ft.ThemeMode.DARK:
        return True
    if mode == ft.ThemeMode.LIGHT:
        return False
    return page.platform_brightness == ft.Brightness.DARK


def palette(page: ft.Page) -> dict[str, str]:
    """Return semantic Material color tokens (not resolved hex strings).

    Keeping semantic tokens is what makes the UI follow a runtime light/dark
    switch. A token such as ``surfaceContainerLow`` is resolved by Flutter
    against the current ``ThemeData``.
    """
    return {
        "bg": ft.Colors.SURFACE_CONTAINER_LOWEST,
        "surface": ft.Colors.SURFACE_CONTAINER_LOW,
        "surface_alt": ft.Colors.SURFACE_CONTAINER,
        "border": ft.Colors.OUTLINE_VARIANT,
        "text": ft.Colors.ON_SURFACE,
        "text_muted": ft.Colors.ON_SURFACE_VARIANT,
        "accent": ft.Colors.PRIMARY,
        "accent_soft": ft.Colors.PRIMARY_CONTAINER,
    }


def _color_scheme(*, dark: bool) -> ft.ColorScheme:
    if dark:
        return ft.ColorScheme(
            primary=BRAND_ORANGE,
            on_primary=ON_BRAND,
            primary_container="#4A2508",
            on_primary_container="#FFDCC2",
            secondary="#B8C2CF",
            on_secondary="#232B34",
            secondary_container="#333F4C",
            on_secondary_container="#D7E2EF",
            tertiary="#5CD69A",
            on_tertiary="#003824",
            tertiary_container="#0B4B31",
            on_tertiary_container="#9DF7C8",
            error="#FFB4AB",
            on_error="#690005",
            error_container="#93000A",
            on_error_container="#FFDAD6",
            surface="#111418",
            on_surface="#F1F3F6",
            on_surface_variant="#AEB7C2",
            outline="#8A939E",
            outline_variant="#3C444E",
            surface_container_lowest="#090B0E",
            surface_container_low="#161A20",
            surface_container="#1C2128",
            surface_container_high="#232930",
            surface_container_highest="#2A313A",
            inverse_surface="#E3E6EA",
            on_inverse_surface="#1B1F24",
        )
    return ft.ColorScheme(
        primary=BRAND_ORANGE,
        on_primary=ON_BRAND,
        primary_container="#FFE4D1",
        on_primary_container="#4C2004",
        secondary="#58636F",
        on_secondary="#FFFFFF",
        secondary_container="#E1E7EF",
        on_secondary_container="#18202A",
        tertiary="#177A4C",
        on_tertiary="#FFFFFF",
        tertiary_container="#CFF4E1",
        on_tertiary_container="#002114",
        error="#BA1A1A",
        on_error="#FFFFFF",
        error_container="#FFDAD6",
        on_error_container="#410002",
        surface="#FFFFFF",
        on_surface="#171B20",
        on_surface_variant="#5A626C",
        outline="#8A929C",
        outline_variant="#CFD6DE",
        surface_container_lowest="#F3F5F7",
        surface_container_low="#FFFFFF",
        surface_container="#EBEEF2",
        surface_container_high="#E2E7EC",
        surface_container_highest="#D8DEE5",
        inverse_surface="#2E3238",
        on_inverse_surface="#F0F2F5",
    )


def _navigation_bar_theme() -> ft.NavigationBarTheme:
    return ft.NavigationBarTheme(
        bgcolor=ft.Colors.SURFACE,
        # Soft brand-tinted pill keeps the orange icon/label legible.
        indicator_color=ft.Colors.PRIMARY_CONTAINER,
        indicator_shape=ft.StadiumBorder(),
        elevation=0,
        height=72,
        label_behavior=ft.NavigationBarLabelBehavior.ALWAYS_SHOW,
        label_text_style={
            ft.ControlState.SELECTED: ft.TextStyle(
                color=BRAND_ORANGE,
                weight=ft.FontWeight.W_600,
                size=12,
            ),
            ft.ControlState.DEFAULT: ft.TextStyle(
                color=ft.Colors.ON_SURFACE_VARIANT,
                weight=ft.FontWeight.W_500,
                size=12,
            ),
        },
    )


def _theme(*, dark: bool) -> ft.Theme:
    return ft.Theme(
        color_scheme=_color_scheme(dark=dark),
        font_family=FONT_BODY,
        use_material3=True,
        scaffold_bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
        canvas_color=ft.Colors.SURFACE_CONTAINER_LOWEST,
        card_bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        navigation_bar_theme=_navigation_bar_theme(),
        system_overlay_style=ft.SystemOverlayStyle(
            status_bar_color=ft.Colors.SURFACE_CONTAINER_LOWEST,
            system_navigation_bar_color=ft.Colors.SURFACE,
            system_navigation_bar_divider_color=ft.Colors.OUTLINE_VARIANT,
            system_navigation_bar_icon_brightness=(
                ft.Brightness.LIGHT if dark else ft.Brightness.DARK
            ),
            status_bar_brightness=(
                ft.Brightness.LIGHT if dark else ft.Brightness.DARK
            ),
            status_bar_icon_brightness=(
                ft.Brightness.LIGHT if dark else ft.Brightness.DARK
            ),
        ),
    )


def apply_page_theme(page: ft.Page) -> None:
    page.fonts = {
        FONT_BODY: (
            "https://github.com/googlefonts/dm-fonts/raw/main/Sans/fonts/ttf/"
            "DMSans-Regular.ttf"
        ),
        f"{FONT_BODY}Medium": (
            "https://github.com/googlefonts/dm-fonts/raw/main/Sans/fonts/ttf/"
            "DMSans-Medium.ttf"
        ),
        FONT_DISPLAY: (
            "https://github.com/googlefonts/outfit/raw/main/fonts/ttf/"
            "Outfit-SemiBold.ttf"
        ),
    }
    page.theme = _theme(dark=False)
    page.dark_theme = _theme(dark=True)
    page.bgcolor = ft.Colors.SURFACE_CONTAINER_LOWEST


def display_text(
    text: str,
    *,
    size: int = 28,
    color: str | None = None,
    weight: ft.FontWeight | None = None,
) -> ft.Text:
    return ft.Text(
        text,
        size=size,
        color=color,
        weight=weight,
        font_family=FONT_DISPLAY,
    )


def muted_text(text: str, page: ft.Page, *, size: int = 14) -> ft.Text:
    return ft.Text(text, size=size, color=ft.Colors.ON_SURFACE_VARIANT)
