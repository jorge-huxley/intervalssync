"""Theme contract tests for the new brand and system-following colors."""

from __future__ import annotations

import flet as ft

from intervalssync.gui import theme


class FakePage:
    theme_mode = ft.ThemeMode.SYSTEM
    platform_brightness = ft.Brightness.LIGHT
    platform = ft.PagePlatform.ANDROID

    def __init__(self):
        self.theme = None
        self.dark_theme = None
        self.fonts = None
        self.bgcolor = None


def test_brand_orange_and_light_dark_schemes():
    page = FakePage()

    theme.apply_page_theme(page)

    assert theme.BRAND_ORANGE == "#F58220"
    assert page.theme.color_scheme.primary == "#F58220"
    assert page.dark_theme.color_scheme.primary == "#F58220"
    assert page.theme.color_scheme.on_primary == "#FFFFFF"
    assert page.dark_theme.color_scheme.on_primary == "#FFFFFF"
    assert page.theme.color_scheme.surface != page.dark_theme.color_scheme.surface
    assert page.theme.color_scheme.on_surface != page.dark_theme.color_scheme.on_surface
    assert page.bgcolor == ft.Colors.SURFACE_CONTAINER_LOWEST
    assert (
        page.theme.system_overlay_style.system_navigation_bar_color
        == ft.Colors.SURFACE
    )
    assert (
        page.dark_theme.system_overlay_style.status_bar_color
        == ft.Colors.SURFACE_CONTAINER_LOWEST
    )


def test_navigation_bar_uses_orange_indicator_and_selected_label():
    for style in (theme._theme(dark=False), theme._theme(dark=True)):
        nav = style.navigation_bar_theme
        assert nav.indicator_color == ft.Colors.PRIMARY_CONTAINER
        assert nav.label_text_style[ft.ControlState.SELECTED].color == "#F58220"
        assert (
            nav.label_text_style[ft.ControlState.DEFAULT].color
            == ft.Colors.ON_SURFACE_VARIANT
        )


def test_palette_uses_semantic_tokens_instead_of_resolved_hex():
    colors = theme.palette(FakePage())

    assert colors["bg"] == ft.Colors.SURFACE_CONTAINER_LOWEST
    assert colors["surface"] == ft.Colors.SURFACE_CONTAINER_LOW
    assert colors["text"] == ft.Colors.ON_SURFACE
    assert colors["text_muted"] == ft.Colors.ON_SURFACE_VARIANT
    assert colors["accent"] == ft.Colors.PRIMARY
    assert all(not value.startswith("#") for value in colors.values())


def test_is_dark_uses_system_brightness_when_theme_mode_is_system():
    page = FakePage()
    page.platform_brightness = ft.Brightness.DARK

    assert theme.is_dark(page) is True
    page.platform_brightness = ft.Brightness.LIGHT
    assert theme.is_dark(page) is False
