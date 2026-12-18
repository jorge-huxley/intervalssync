"""极简设置页：只保留 iGPSPORT 与 Intervals.icu 的必要配置。"""

from __future__ import annotations

import asyncio
from typing import Awaitable, Callable

import flet as ft

from .. import __version__
from . import config as config_module
from . import connection_check
from . import localization
from . import secrets as secrets_module
from . import theme


async def build_settings_view(
    page: ft.Page,
    config: config_module.AppConfig,
    store: secrets_module.SecretStore,
    on_saved: Callable[[], Awaitable[None]],
) -> ft.Control:
    colors = theme.palette(page)

    existing_igp_password = await store.get(secrets_module.IGP_PASSWORD) or ""
    existing_api_key = await store.get(secrets_module.INTERVALS_API_KEY) or ""

    def _input_field(**kwargs: object) -> ft.TextField:
        kwargs.setdefault("border_radius", theme.RADIUS_SM)
        if theme.is_mobile(page):
            kwargs.setdefault("text_size", 14)
        return ft.TextField(**kwargs)

    igp_region_value = (
        config.igp_region
        if config.igp_region in ("international", "china")
        else "international"
    )
    igp_region = ft.Dropdown(
        label="iGPSPORT 区服",
        value=igp_region_value,
        border_radius=theme.RADIUS_SM,
        options=[
            ft.dropdown.Option("international", "国际区"),
            ft.dropdown.Option("china", "中国区"),
        ],
    )
    igp_user = _input_field(
        label="iGPSPORT 账号",
        helper="国际区使用邮箱，中国区使用手机号",
        value=config.igp_user,
        prefix_icon=ft.Icons.PERSON_OUTLINED,
        autofocus=not config.igp_user,
    )
    igp_password = _input_field(
        label="iGPSPORT 密码",
        value=existing_igp_password,
        prefix_icon=ft.Icons.LOCK_OUTLINED,
        password=True,
        can_reveal_password=True,
    )
    api_key = _input_field(
        label="Intervals.icu API Key",
        value=existing_api_key,
        prefix_icon=ft.Icons.KEY_OUTLINED,
        password=True,
        can_reveal_password=True,
        helper="在 intervals.icu 的「设置 → Developer」中获取",
    )
    max_activities = _input_field(
        label="最近活动同步数量",
        value=str(config.max_activities),
        prefix_icon=ft.Icons.FORMAT_LIST_NUMBERED,
        keyboard_type=ft.KeyboardType.NUMBER,
    )
    workout_days_ahead = _input_field(
        label="推送训练课程时间范围（天）",
        value=str(config.workout_days_ahead),
        prefix_icon=ft.Icons.CALENDAR_MONTH_OUTLINED,
        keyboard_type=ft.KeyboardType.NUMBER,
        helper="1 表示仅推送今天的训练课程",
    )

    igp_connected = bool(config.igp_user and existing_igp_password)
    intervals_connected = bool(existing_api_key)
    connection_status = ft.Text(
        f"连接状态：iGPSPORT {'已连接' if igp_connected else '未连接'} · "
        f"Intervals.icu {'已连接' if intervals_connected else '未连接'}",
        size=11,
        color=colors["text_muted"],
    )
    test_connection_button = ft.OutlinedButton(
        "测试连接",
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_SM),
            padding=ft.Padding(
                theme.SPACE_MD, theme.SPACE_SM, theme.SPACE_MD, theme.SPACE_SM
            ),
        ),
    )
    test_connection_button.expand = True

    def _effective_credentials() -> tuple[str, str, str, str] | None:
        user = (igp_user.value or "").strip()
        password = igp_password.value or existing_igp_password
        key = api_key.value or existing_api_key
        region = igp_region.value or "international"
        if not user:
            page.show_dialog(
                ft.SnackBar(ft.Text("请填写 iGPSPORT 账号。"))
            )
            return None
        if not password:
            page.show_dialog(
                ft.SnackBar(ft.Text("请填写 iGPSPORT 密码。"))
            )
            return None
        if not key:
            page.show_dialog(
                ft.SnackBar(ft.Text("请填写 Intervals.icu API Key。"))
            )
            return None
        return user, password, key, region

    async def on_test_connection(_: ft.ControlEvent) -> None:
        credentials = _effective_credentials()
        if credentials is None:
            return
        user, password, key, region = credentials

        test_connection_button.disabled = True
        connection_status.value = "连接状态：正在测试…"
        page.update()

        def _check() -> tuple[Exception | None, Exception | None]:
            try:
                connection_check.check_igpsport_connection(user, password, region)
                igp_error: Exception | None = None
            except Exception as exc:  # noqa: BLE001 — shown to the user
                igp_error = exc
            try:
                connection_check.check_intervals_connection(key)
                intervals_error: Exception | None = None
            except Exception as exc:  # noqa: BLE001 — shown to the user
                intervals_error = exc
            return igp_error, intervals_error

        try:
            igp_error, intervals_error = await asyncio.to_thread(_check)
        finally:
            test_connection_button.disabled = False

        connection_status.value = (
            "连接状态：iGPSPORT "
            + ("已连接" if igp_error is None else "连接失败")
            + " · Intervals.icu "
            + ("已连接" if intervals_error is None else "连接失败")
        )
        page.update()

        if igp_error is None and intervals_error is None:
            page.show_dialog(ft.SnackBar(ft.Text("连接测试通过。")))
        else:
            details: list[str] = []
            if igp_error is not None:
                details.append(
                    "iGPSPORT："
                    + localization.localize_error_message(str(igp_error))
                )
            if intervals_error is not None:
                details.append(
                    "Intervals.icu："
                    + localization.localize_error_message(str(intervals_error))
                )
            page.show_dialog(
                ft.SnackBar(ft.Text("连接测试失败：" + "；".join(details)))
            )
        page.update()

    test_connection_button.on_click = on_test_connection

    async def save(_: ft.ControlEvent) -> None:
        credentials = _effective_credentials()
        if credentials is None:
            return
        user, password, key, region = credentials

        try:
            max_count = int((max_activities.value or "").strip())
            if max_count < 1:
                raise ValueError
        except (TypeError, ValueError):
            page.show_dialog(
                ft.SnackBar(ft.Text("最近活动同步数量必须是大于 0 的整数。"))
            )
            return
        try:
            workout_days = int((workout_days_ahead.value or "").strip())
            if workout_days < 1:
                raise ValueError
        except (TypeError, ValueError):
            page.show_dialog(
                ft.SnackBar(ft.Text("训练课程推送时间范围必须是大于 0 的整数。"))
            )
            return

        config.igp_user = user
        config.igp_region = region
        config.max_activities = max_count
        config.workout_days_ahead = workout_days
        config_module.save(config)

        if igp_password.value:
            await store.set(secrets_module.IGP_PASSWORD, password)
        if api_key.value:
            await store.set(secrets_module.INTERVALS_API_KEY, key)

        page.show_dialog(ft.SnackBar(ft.Text("设置已保存。")))
        await on_saved()

    save_button = ft.FilledButton(
        content=ft.Text(
            "保存设置",
            size=16,
            weight=ft.FontWeight.W_600,
            text_align=ft.TextAlign.CENTER,
        ),
        on_click=save,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_SM),
            padding=ft.Padding(
                theme.SPACE_MD, 14, theme.SPACE_MD, 14
            ),
        ),
    )
    save_button.expand = True

    form = ft.Container(
        bgcolor=colors["surface"],
        border_radius=theme.RADIUS_MD,
        padding=theme.SPACE_LG,
        content=ft.Column(
            spacing=theme.SPACE_SM,
            controls=[
                igp_region,
                igp_user,
                igp_password,
                api_key,
                max_activities,
                workout_days_ahead,
                connection_status,
                ft.Row(spacing=0, controls=[test_connection_button]),
                ft.Row(spacing=0, controls=[save_button]),
            ],
        ),
    )

    return ft.Column(
        spacing=theme.SPACE_MD,
        controls=[
            theme.display_text("设置", size=24, color=colors["text"]),
            form,
            ft.Text(
                f"版本号：{__version__}",
                size=11,
                color=colors["text_muted"],
            ),
            ft.Container(height=theme.SPACE_SM),
        ],
    )
