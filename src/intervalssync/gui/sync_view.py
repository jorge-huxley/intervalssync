"""主同步页面：连接状态、置顶日志、统计、主操作和线程安全同步。"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import flet as ft

from ..igpsport.core import sync as igpsport_sync
from ..igpsport.workout import upload_workouts as igp_upload_workouts
from . import config as config_module
from . import localization
from . import secrets as secrets_module
from . import sync_tasks
from . import theme

# A page can be rebuilt while a job is still running. Keep a process-wide
# guard so a second sync cannot start in that window either.
_SYNC_LOCK = threading.Lock()
_MAX_LOG_ENTRIES = 200


@dataclass
class SyncViewHandle:
    """The sync screen plus a small connection-state refresh hook."""

    control: ft.Control
    refresh_connections: Callable[[bool, bool], None]


def _stage_title(stage: str) -> str:
    return {
        sync_tasks.STAGE_ACTIVITY: "阶段 1/2 · 同步骑行活动",
        sync_tasks.STAGE_WORKOUT: "阶段 2/2 · 推送训练课程",
        sync_tasks.STAGE_DONE: "同步完成",
    }.get(stage, "正在同步")


def _log_message_color(message: str) -> str:
    if message.startswith("✗") or "失败" in message[:8]:
        return ft.Colors.ERROR
    if message.startswith("⚠"):
        return theme.BRAND_ORANGE
    if message.startswith("✓") or message.startswith("同步完成"):
        return ft.Colors.TERTIARY
    if message.startswith("阶段 ") or message.startswith("↻"):
        return theme.BRAND_ORANGE
    return ft.Colors.ON_SURFACE


def build_sync_view(
    page: ft.Page,
    config: config_module.AppConfig,
    store: secrets_module.SecretStore,
    *,
    igpsport_connected: bool = False,
    intervals_connected: bool = False,
) -> SyncViewHandle:
    mobile = theme.is_mobile(page)

    # ------------------------------------------------------------------ #
    # Connection status card (two platform halves in one rounded surface)
    # ------------------------------------------------------------------ #
    def _platform_status(
        name: str,
        icon: str,
        icon_color: str,
        connected: bool,
    ) -> tuple[ft.Container, ft.Icon, ft.Text]:
        status_color = (
            ft.Colors.TERTIARY if connected else ft.Colors.ON_SURFACE_VARIANT
        )
        dot = ft.Icon(
            ft.Icons.CIRCLE,
            size=9,
            color=status_color,
        )
        status = ft.Text(
            "已连接" if connected else "未连接",
            size=12,
            weight=ft.FontWeight.W_600,
            color=status_color,
        )
        half = ft.Container(
            expand=True,
            content=ft.Column(
                spacing=7,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(
                        spacing=8,
                        alignment=ft.MainAxisAlignment.CENTER,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(icon, size=27, color=icon_color),
                            ft.Text(
                                name,
                                size=14,
                                weight=ft.FontWeight.W_600,
                                color=ft.Colors.ON_SURFACE,
                            ),
                        ],
                    ),
                    ft.Row(
                        spacing=6,
                        alignment=ft.MainAxisAlignment.CENTER,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[dot, status],
                    ),
                ],
            ),
        )
        return half, dot, status

    igp_half, igp_dot, igp_status = _platform_status(
        "iGPSPORT",
        ft.Icons.DIRECTIONS_BIKE_ROUNDED,
        theme.BRAND_ORANGE,
        igpsport_connected,
    )
    intervals_half, intervals_dot, intervals_status = _platform_status(
        "Intervals.icu",
        ft.Icons.INSIGHTS_ROUNDED,
        theme.INTERVALS_BLUE,
        intervals_connected,
    )
    connection_card = ft.Container(
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border_radius=theme.RADIUS_LG,
        padding=ft.Padding(12, 15, 12, 15),
        content=ft.Row(
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                igp_half,
                ft.Container(
                    width=1,
                    height=54,
                    bgcolor=ft.Colors.OUTLINE_VARIANT,
                ),
                intervals_half,
            ],
        ),
    )

    def _set_one_connection(dot: ft.Icon, text: ft.Text, connected: bool) -> None:
        color = (
            ft.Colors.TERTIARY if connected else ft.Colors.ON_SURFACE_VARIANT
        )
        dot.color = color
        text.value = "已连接" if connected else "未连接"
        text.color = color

    def refresh_connections(igpsport: bool, intervals: bool) -> None:
        _set_one_connection(igp_dot, igp_status, igpsport)
        _set_one_connection(intervals_dot, intervals_status, intervals)

    # ------------------------------------------------------------------ #
    # Log panel — expanded by default, newest first, bounded height
    # ------------------------------------------------------------------ #
    log = ft.ListView(
        key="sync-log-list",
        spacing=8,
        height=190 if mobile else 250,
        expand=False,
        padding=ft.Padding(0, 0, 0, 0),
    )
    log_has_entries = False
    log_expanded = True

    log_count_text = ft.Text(
        "0 条",
        size=11,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    log_toggle_icon = ft.Icon(
        ft.Icons.EXPAND_LESS_ROUNDED,
        size=18,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    log_toggle_text = ft.Text(
        "收起",
        size=12,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )

    def _append_empty_log() -> None:
        nonlocal log_has_entries
        log.controls.clear()
        log.controls.append(
            ft.Text(
                "暂无同步日志。",
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        )
        log_has_entries = False
        log_count_text.value = "0 条"

    _append_empty_log()

    def append_log(message: str) -> None:
        nonlocal log_has_entries
        message = localization.localize_sync_message(message)
        kind_color = _log_message_color(message)
        if not log_has_entries:
            log.controls.clear()
            log_has_entries = True
        log.controls.insert(
            0,
            ft.Row(
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.START,
                controls=[
                    ft.Text(
                        datetime.now().strftime("%H:%M:%S"),
                        size=11,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                        width=55,
                    ),
                    ft.Text(
                        message,
                        size=12,
                        selectable=True,
                        color=kind_color,
                        expand=True,
                        no_wrap=False,
                    ),
                ],
            ),
        )
        del log.controls[_MAX_LOG_ENTRIES:]
        log_count_text.value = f"{len(log.controls)} 条"
        page.update()

    log_body = ft.Container(
        key="sync-log-body",
        visible=True,
        padding=ft.Padding(0, 0, 0, 0),
        content=log,
    )

    def on_toggle_log(_: ft.ControlEvent) -> None:
        nonlocal log_expanded
        log_expanded = not log_expanded
        log_body.visible = log_expanded
        log_toggle_icon.icon = (
            ft.Icons.EXPAND_LESS_ROUNDED
            if log_expanded
            else ft.Icons.EXPAND_MORE_ROUNDED
        )
        log_toggle_text.value = "收起" if log_expanded else "展开"
        page.update()

    clear_log_button = ft.IconButton(
        icon=ft.Icons.DELETE_SWEEP_OUTLINED,
        icon_size=18,
        tooltip="清空日志",
        style=ft.ButtonStyle(
            color=ft.Colors.ON_SURFACE_VARIANT,
            padding=ft.Padding(0, 0, 0, 0),
        ),
    )
    log_toggle_button = ft.TextButton(
        key="sync-log-toggle",
        content=ft.Row(
            spacing=2,
            controls=[log_toggle_icon, log_toggle_text],
        ),
        style=ft.ButtonStyle(
            color=ft.Colors.ON_SURFACE_VARIANT,
            padding=ft.Padding(0, 0, 0, 0),
        ),
        on_click=on_toggle_log,
    )
    log_header = ft.Row(
        spacing=6,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(
                ft.Icons.RECEIPT_LONG_OUTLINED,
                size=18,
                color=theme.BRAND_ORANGE,
            ),
            ft.Text(
                "同步日志",
                size=15,
                weight=ft.FontWeight.W_600,
                color=ft.Colors.ON_SURFACE,
            ),
            log_count_text,
            ft.Container(expand=True),
            clear_log_button,
            log_toggle_button,
        ],
    )
    # ------------------------------------------------------------------ #
    # Progress (visible only while a sync is running)
    # ------------------------------------------------------------------ #
    progress_bar = ft.ProgressBar(
        value=None,
        color=theme.BRAND_ORANGE,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
        bar_height=4,
        border_radius=2,
    )
    progress_stage = ft.Text(
        "",
        size=12,
        weight=ft.FontWeight.W_600,
        color=ft.Colors.ON_SURFACE,
    )
    progress_detail = ft.Text(
        "",
        size=11,
        color=ft.Colors.ON_SURFACE_VARIANT,
        max_lines=2,
        overflow=ft.TextOverflow.ELLIPSIS,
    )
    progress_area = ft.Container(
        key="sync-progress",
        visible=False,
        padding=ft.Padding(0, 0, 0, 0),
        content=ft.Column(
            spacing=5,
            controls=[progress_stage, progress_detail, progress_bar],
        ),
    )
    log_panel = ft.Container(
        key="sync-log",
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border_radius=theme.RADIUS_LG,
        padding=ft.Padding(theme.SPACE_MD, 13, theme.SPACE_MD, 14),
        content=ft.Column(
            spacing=10,
            controls=[log_header, progress_area, log_body],
        ),
    )

    # ------------------------------------------------------------------ #
    # Result statistics
    # ------------------------------------------------------------------ #
    last_sync_text = ft.Text(
        "最近同步时间：尚未同步",
        size=11,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )

    def _metric(
        label: str, value: str = "0", color: str = ft.Colors.ON_SURFACE
    ) -> tuple[ft.Column, ft.Text, ft.Text]:
        label_text = ft.Text(
            label,
            size=11,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )
        value_text = ft.Text(
            value,
            size=25,
            weight=ft.FontWeight.W_700,
            color=color,
        )
        return (
            ft.Column(
                spacing=1,
                horizontal_alignment=ft.CrossAxisAlignment.START,
                controls=[
                    label_text,
                    value_text,
                ],
            ),
            label_text,
            value_text,
        )

    success_metric, success_label, success_count_text = _metric(
        "成功数量", color=ft.Colors.TERTIARY
    )
    failure_metric, failure_label, failure_count_text = _metric(
        "失败数量", color=ft.Colors.ON_SURFACE
    )
    skipped_metric, skipped_label, skipped_count_text = _metric("跳过数量")
    metric_labels = (success_label, failure_label, skipped_label)

    workout_hint = ft.Text(
        "训练课程已上传至 iGPSPORT 云端，请打开 iGPSPORT 手机 App 同步至码表。",
        size=11,
        color=ft.Colors.ON_SURFACE_VARIANT,
        visible=False,
    )
    result_icon = ft.Icon(
        ft.Icons.SYNC_ROUNDED,
        size=25,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    result_title = ft.Text(
        "同步结果",
        size=16,
        weight=ft.FontWeight.W_700,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    result_area = ft.Container(
        key="sync-result",
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border_radius=theme.RADIUS_LG,
        padding=ft.Padding(theme.SPACE_MD, 13, theme.SPACE_MD, 13),
        content=ft.Column(
            spacing=8,
            controls=[
                ft.Row(
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        result_icon,
                        result_title,
                    ],
                ),
                ft.Row(
                    spacing=theme.SPACE_MD,
                    controls=[
                        ft.Container(expand=True, content=success_metric),
                        ft.Container(expand=True, content=failure_metric),
                        ft.Container(expand=True, content=skipped_metric),
                    ],
                ),
                ft.Row(
                    spacing=6,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(
                            ft.Icons.SCHEDULE_ROUNDED,
                            size=14,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        last_sync_text,
                    ],
                ),
                workout_hint,
            ],
        ),
    )

    def _render_result(
        *,
        success: int,
        failures: int,
        skipped: int,
        workouts: int = 0,
    ) -> None:
        failed = failures > 0
        if failed:
            background = ft.Colors.ERROR_CONTAINER
            header_color = ft.Colors.ON_ERROR_CONTAINER
            accent_color = ft.Colors.ERROR
            result_icon.icon = ft.Icons.ERROR_ROUNDED
            result_title.value = "同步结束，有失败"
        else:
            background = ft.Colors.TERTIARY_CONTAINER
            header_color = ft.Colors.ON_TERTIARY_CONTAINER
            accent_color = ft.Colors.TERTIARY
            result_icon.icon = ft.Icons.CHECK_CIRCLE_ROUNDED
            result_title.value = "同步完成"

        result_area.bgcolor = background
        result_icon.color = accent_color
        result_title.color = header_color
        for label in metric_labels:
            label.color = header_color
        success_count_text.color = header_color if failed else accent_color
        failure_count_text.color = accent_color if failed else header_color
        skipped_count_text.color = header_color
        last_sync_text.color = header_color
        workout_hint.color = header_color

        last_sync_text.value = (
            "最近同步时间：" + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        success_count_text.value = str(success)
        failure_count_text.value = str(failures)
        skipped_count_text.value = str(skipped)
        workout_hint.visible = workouts > 0

    # ------------------------------------------------------------------ #
    # Action buttons
    # ------------------------------------------------------------------ #
    def _action_button(
        label: str,
        *,
        primary: bool,
        icon: str | None = None,
        direction: str | None = None,
    ) -> ft.FilledButton | ft.OutlinedButton:
        if primary:
            content = ft.Row(
                spacing=8,
                alignment=ft.MainAxisAlignment.CENTER,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.SYNC_ROUNDED, size=21),
                    ft.Text(
                        label,
                        size=16,
                        weight=ft.FontWeight.W_600,
                    ),
                ],
            )
            style = ft.ButtonStyle(
                color={
                    ft.ControlState.DEFAULT: theme.ON_BRAND,
                    ft.ControlState.DISABLED: ft.Colors.with_opacity(
                        0.62, theme.ON_BRAND
                    ),
                },
                bgcolor={
                    ft.ControlState.DEFAULT: theme.BRAND_ORANGE,
                    ft.ControlState.HOVERED: theme.BRAND_ORANGE_HOVER,
                    ft.ControlState.PRESSED: theme.BRAND_ORANGE_PRESSED,
                    ft.ControlState.DISABLED: ft.Colors.with_opacity(
                        0.35, theme.BRAND_ORANGE
                    ),
                },
                elevation=0,
                shape=ft.RoundedRectangleBorder(radius=28),
                padding=ft.Padding(
                    theme.SPACE_LG, 14, theme.SPACE_LG, 14
                ),
            )
            button = ft.FilledButton(
                content=content,
                height=58,
                style=style,
            )
        else:
            main_row_controls: list[ft.Control] = []
            if icon:
                main_row_controls.append(ft.Icon(icon, size=20))
            main_row_controls.append(
                ft.Text(
                    label,
                    size=13,
                    weight=ft.FontWeight.W_600,
                )
            )
            content_controls: list[ft.Control] = [
                ft.Row(
                    spacing=7,
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=main_row_controls,
                )
            ]
            if direction:
                content_controls.append(
                    ft.Text(
                        direction,
                        size=9,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                        text_align=ft.TextAlign.CENTER,
                        no_wrap=False,
                    )
                )
            content = ft.Column(
                spacing=1,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=content_controls,
            )
            style = ft.ButtonStyle(
                color=ft.Colors.ON_SURFACE,
                bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
                side=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT),
                shape=ft.RoundedRectangleBorder(radius=18),
                padding=ft.Padding(
                    theme.SPACE_SM, 9, theme.SPACE_SM, 9
                ),
            )
            button = ft.OutlinedButton(
                content=content,
                height=66,
                style=style,
            )
        button.expand = True
        return button

    one_click_button = _action_button("一键双向同步", primary=True)
    activity_button = _action_button(
        "仅同步骑行活动",
        primary=False,
        icon=ft.Icons.DIRECTIONS_BIKE_ROUNDED,
        direction="iGPSPORT → Intervals.icu",
    )
    workout_button = _action_button(
        "仅推送训练课程",
        primary=False,
        icon=ft.Icons.CALENDAR_MONTH_ROUNDED,
        direction="Intervals.icu → iGPSPORT",
    )
    action_buttons: list[ft.FilledButton | ft.OutlinedButton] = [
        one_click_button,
        activity_button,
        workout_button,
    ]

    busy = False

    def _reserve_sync() -> bool:
        nonlocal busy
        if busy or not _SYNC_LOCK.acquire(blocking=False):
            return False
        busy = True
        return True

    def _release_sync() -> None:
        nonlocal busy
        if busy:
            busy = False
            _SYNC_LOCK.release()

    def _notify(message: str) -> None:
        show_dialog = getattr(page, "show_dialog", None)
        if callable(show_dialog):
            show_dialog(ft.SnackBar(ft.Text(message)))
            page.update()

    def set_buttons_enabled(enabled: bool) -> None:
        for button in action_buttons:
            button.disabled = not enabled
        clear_log_button.disabled = not enabled

    def _prepare_ui(stage_text: str) -> None:
        progress_stage.value = stage_text
        progress_detail.value = ""
        progress_area.visible = True
        workout_hint.visible = False
        set_buttons_enabled(False)
        page.update()

    def _finish_ui() -> None:
        try:
            progress_area.visible = False
            progress_bar.value = None
            set_buttons_enabled(True)
            page.update()
        finally:
            _release_sync()

    async def _run_in_thread(job: Callable[..., Any]) -> Any:
        """Run blocking sync work and marshal its callbacks onto the UI loop."""
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[tuple[str, str] | None] = asyncio.Queue()

        def emit_progress(message: str) -> None:
            loop.call_soon_threadsafe(queue.put_nowait, ("progress", message))

        def emit_stage(stage: str) -> None:
            loop.call_soon_threadsafe(queue.put_nowait, ("stage", stage))

        async def pump() -> None:
            while True:
                item = await queue.get()
                if item is None:
                    return
                kind, payload = item
                if kind == "progress":
                    append_log(payload)
                    progress_detail.value = localization.localize_sync_message(payload)
                    page.update()
                else:
                    progress_stage.value = _stage_title(payload)
                    if payload in (
                        sync_tasks.STAGE_ACTIVITY,
                        sync_tasks.STAGE_WORKOUT,
                    ):
                        append_log(_stage_title(payload))
                    page.update()

        pump_task = asyncio.create_task(pump())
        try:
            return await asyncio.to_thread(job, emit_progress, emit_stage)
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, None)
            await pump_task

    async def _read_credentials() -> tuple[str, str] | None:
        if not config.igp_user:
            _notify("请先在设置中填写 iGPSPORT 账号和登录密码。")
            return None
        igp_password = await store.get(secrets_module.IGP_PASSWORD)
        if not igp_password:
            _notify("请先在设置中填写 iGPSPORT 账号和登录密码。")
            return None
        api_key = await store.get(secrets_module.INTERVALS_API_KEY)
        if not api_key:
            _notify("请先在设置中填写 Intervals.icu API Key。")
            return None
        return igp_password, api_key

    def _log_stage_error(stage: str, error: str) -> None:
        append_log(
            f"✗ {stage}失败：" + localization.localize_error_message(error)
        )

    async def _run_one_click(_: ft.ControlEvent) -> None:
        if not _reserve_sync():
            _notify("已有同步任务正在进行，请等待完成。")
            return
        try:
            credentials = await _read_credentials()
            if credentials is None:
                return
            igp_password, api_key = credentials

            _prepare_ui("正在准备同步…")
            try:
                result = await _run_in_thread(
                    lambda report, stage: sync_tasks.run_bidirectional_sync(
                        config,
                        igp_password=igp_password,
                        intervals_api_key=api_key,
                        progress=report,
                        on_stage=stage,
                        activity_sync_function=igpsport_sync,
                        workout_upload_function=igp_upload_workouts,
                    )
                )
            except Exception as exc:  # noqa: BLE001 — keep the UI recoverable
                append_log(
                    "✗ 同步异常："
                    + localization.localize_error_message(str(exc))
                )
                _notify("同步发生异常，请查看同步日志。")
                _render_result(success=0, failures=1, skipped=0)
                return

            if result.activity_error:
                _log_stage_error("活动同步", result.activity_error)
                append_log("已停止后续阶段，未推送训练课程。")
            else:
                append_log(
                    "活动同步："
                    f"上传成功 {result.activity_uploaded}，"
                    f"已存在或跳过 {result.activity_skipped}，"
                    f"失败 {result.activity_failed}。"
                )

            if result.activity_error:
                pass
            elif result.workout_error:
                _log_stage_error("训练课程推送", result.workout_error)
            elif result.workouts is not None:
                append_log(
                    "训练课程推送："
                    f"推送成功 {result.workout_uploaded}，"
                    f"跳过 {result.workout_skipped}，"
                    f"失败 {result.workout_failed}。"
                )

            if result.activity_error or result.workout_error:
                append_log("同步中断，未完成全部阶段。")
            else:
                append_log("同步完成")

            if result.activities is not None:
                _set_one_connection(igp_dot, igp_status, True)
                _set_one_connection(intervals_dot, intervals_status, True)
            if result.workouts is not None:
                _set_one_connection(igp_dot, igp_status, True)
                _set_one_connection(intervals_dot, intervals_status, True)

            _render_result(
                success=result.success_count,
                failures=result.failure_count,
                skipped=result.skipped_count,
                workouts=result.workout_uploaded,
            )
            if result.activity_error:
                _notify("同步中断：活动同步失败，请查看同步日志。")
            elif result.workout_error:
                _notify("同步中断：训练课程推送失败，请查看同步日志。")
        finally:
            _finish_ui()

    async def _run_activity_only(_: ft.ControlEvent) -> None:
        if not _reserve_sync():
            _notify("已有同步任务正在进行，请等待完成。")
            return
        try:
            credentials = await _read_credentials()
            if credentials is None:
                return
            igp_password, api_key = credentials

            _prepare_ui("正在同步骑行活动…")
            try:
                result = await _run_in_thread(
                    lambda report, _stage: sync_tasks.run_igpsport_activity_sync(
                        config,
                        igp_password=igp_password,
                        intervals_api_key=api_key,
                        progress=report,
                        sync_function=igpsport_sync,
                    )
                )
            except Exception as exc:  # noqa: BLE001
                append_log(
                    "✗ 活动同步异常："
                    + localization.localize_error_message(str(exc))
                )
                _notify("活动同步失败，请查看同步日志。")
                _render_result(success=0, failures=1, skipped=0)
                return

            append_log(
                "活动同步："
                f"上传成功 {result.uploaded}，"
                f"已存在或跳过 {result.skipped + result.linked}，"
                f"失败 {result.failed}。"
            )
            append_log(
                "活动同步完成" if result.failed == 0 else "活动同步结束，部分项目失败"
            )
            _set_one_connection(igp_dot, igp_status, True)
            _set_one_connection(intervals_dot, intervals_status, True)
            _render_result(
                success=result.uploaded,
                failures=result.failed,
                skipped=result.skipped + result.linked,
            )
        finally:
            _finish_ui()

    async def _run_workout_only(_: ft.ControlEvent) -> None:
        if not _reserve_sync():
            _notify("已有同步任务正在进行，请等待完成。")
            return
        try:
            credentials = await _read_credentials()
            if credentials is None:
                return
            igp_password, api_key = credentials

            _prepare_ui("正在推送训练课程…")
            try:
                result = await _run_in_thread(
                    lambda report, _stage: sync_tasks.run_igpsport_workout_upload(
                        config,
                        igp_password=igp_password,
                        intervals_api_key=api_key,
                        progress=report,
                        upload_function=igp_upload_workouts,
                    )
                )
            except Exception as exc:  # noqa: BLE001
                append_log(
                    "✗ 训练课程推送异常："
                    + localization.localize_error_message(str(exc))
                )
                _notify("训练课程推送失败，请查看同步日志。")
                _render_result(success=0, failures=1, skipped=0)
                return

            append_log(
                "训练课程推送："
                f"推送成功 {result.uploaded}，"
                f"跳过 {result.skipped + result.no_steps}，"
                f"失败 {result.failed}。"
            )
            if result.uploaded:
                append_log(
                    "训练课程已上传至 iGPSPORT 云端，"
                    "请打开 iGPSPORT 手机 App 同步至码表。"
                )
            append_log(
                "训练课程推送完成"
                if result.failed == 0
                else "训练课程推送结束，部分项目失败"
            )
            _set_one_connection(igp_dot, igp_status, True)
            _set_one_connection(intervals_dot, intervals_status, True)
            _render_result(
                success=result.uploaded,
                failures=result.failed,
                skipped=result.skipped + result.no_steps,
                workouts=result.uploaded,
            )
        finally:
            _finish_ui()

    def on_clear_log(_: ft.ControlEvent) -> None:
        if busy:
            return
        _append_empty_log()
        page.update()

    one_click_button.on_click = _run_one_click  # type: ignore[union-attr]
    activity_button.on_click = _run_activity_only  # type: ignore[union-attr]
    workout_button.on_click = _run_workout_only  # type: ignore[union-attr]
    clear_log_button.on_click = on_clear_log

    control = ft.Column(
        spacing=11,
        controls=[
            connection_card,
            log_panel,
            result_area,
            ft.Column(
                spacing=8,
                controls=[
                    ft.Row(spacing=0, controls=[one_click_button]),
                    ft.Row(
                        spacing=8,
                        controls=[activity_button, workout_button],
                    ),
                ],
            ),
            ft.Container(height=4),
        ],
    )
    return SyncViewHandle(
        control=control,
        refresh_connections=refresh_connections,
    )
