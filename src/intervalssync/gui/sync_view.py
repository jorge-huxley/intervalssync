"""极简同步主页：连接状态、一键同步、进度结果和折叠日志。"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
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

# A page can be rebuilt while a job is still running (for example by switching
# to Settings and back). Keep a process-wide guard so a second sync cannot
# start in that window either.
_SYNC_LOCK = threading.Lock()


def _stage_title(stage: str) -> str:
    return {
        sync_tasks.STAGE_ACTIVITY: "阶段 1/2 · 同步骑行活动",
        sync_tasks.STAGE_WORKOUT: "阶段 2/2 · 推送训练课程",
        sync_tasks.STAGE_DONE: "同步完成",
    }.get(stage, "正在同步")


def build_sync_view(
    page: ft.Page,
    config: config_module.AppConfig,
    store: secrets_module.SecretStore,
    *,
    igpsport_connected: bool = False,
    intervals_connected: bool = False,
) -> ft.Control:
    colors = theme.palette(page)

    progress_bar = ft.ProgressBar(
        value=None,
        color=colors["accent"],
        bgcolor=colors["surface_alt"],
        bar_height=3,
        border_radius=2,
    )
    progress_stage = ft.Text("", size=12, weight=ft.FontWeight.W_600)
    progress_detail = ft.Text(
        "",
        size=11,
        color=colors["text_muted"],
        max_lines=2,
        overflow=ft.TextOverflow.ELLIPSIS,
    )
    progress_area = ft.Column(
        key="sync-progress",
        spacing=4,
        visible=False,
        controls=[progress_stage, progress_detail, progress_bar],
    )

    log = ft.ListView(
        spacing=4,
        auto_scroll=True,
        height=220 if theme.is_mobile(page) else 260,
        expand=False,
    )
    log_has_entries = False

    def _append_empty_log() -> None:
        nonlocal log_has_entries
        log.controls.clear()
        log.controls.append(
            ft.Text("暂无同步日志。", size=12, color=colors["text_muted"])
        )
        log_has_entries = False

    _append_empty_log()

    def append_log(message: str) -> None:
        nonlocal log_has_entries
        message = localization.localize_sync_message(message)
        if not log_has_entries:
            log.controls.clear()
            log_has_entries = True
        line_color = colors["text"]
        if message.startswith("✗") or "失败" in message[:8]:
            line_color = ft.Colors.RED_400
        elif message.startswith("⚠"):
            line_color = ft.Colors.ORANGE_400
        elif message.startswith("✓") or message.startswith("同步完成"):
            line_color = colors["accent"]
        elif message.startswith("阶段 "):
            line_color = colors["accent"]
        log.controls.append(
            ft.Text(
                message,
                size=12,
                selectable=True,
                color=line_color,
                no_wrap=False,
            )
        )
        page.update()

    def _action_button(label: str, *, primary: bool) -> ft.Row:
        content = ft.Text(
            label,
            size=16 if primary else 14,
            weight=ft.FontWeight.W_600 if primary else None,
            text_align=ft.TextAlign.CENTER,
        )
        style = ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_SM),
            padding=ft.Padding(
                theme.SPACE_MD,
                14 if primary else 11,
                theme.SPACE_MD,
                14 if primary else 11,
            ),
        )
        if primary:
            button: ft.FilledButton | ft.OutlinedButton = ft.FilledButton(
                content=content,
                style=style,
            )
        else:
            style = ft.ButtonStyle(
                shape=style.shape,
                padding=style.padding,
                side=ft.BorderSide(1, colors["border"]),
                color=colors["text"],
            )
            button = ft.OutlinedButton(content=content, style=style)
        button.expand = True
        return ft.Row(spacing=0, controls=[button])

    one_click_button = _action_button("一键双向同步", primary=True)
    sync_igp_button = _action_button("仅同步骑行活动", primary=False)
    upload_igp_workouts_button = _action_button("仅推送训练课程", primary=False)
    action_buttons: list[ft.FilledButton | ft.OutlinedButton] = [
        one_click_button.controls[0],  # type: ignore[arg-type]
        sync_igp_button.controls[0],  # type: ignore[arg-type]
        upload_igp_workouts_button.controls[0],  # type: ignore[arg-type]
    ]

    def _connection_row(
        name: str, connected: bool
    ) -> tuple[ft.Row, ft.Icon, ft.Text]:
        color = colors["accent"] if connected else colors["text_muted"]
        dot = ft.Icon(ft.Icons.CIRCLE, size=9, color=color)
        text = ft.Text(
            f"{name}：{'已连接' if connected else '未连接'}",
            size=13,
            color=color,
        )
        return (
            ft.Row(
                spacing=theme.SPACE_XS,
                controls=[dot, text],
            ),
            dot,
            text,
        )

    igp_row, igp_dot, igp_text = _connection_row("iGPSPORT", igpsport_connected)
    intervals_row, intervals_dot, intervals_text = _connection_row(
        "Intervals.icu", intervals_connected
    )

    def _set_connection(
        dot: ft.Icon, text: ft.Text, name: str, connected: bool
    ) -> None:
        color = colors["accent"] if connected else colors["text_muted"]
        dot.color = color
        text.value = f"{name}：{'已连接' if connected else '未连接'}"
        text.color = color

    last_sync_text = ft.Text(
        "最近同步时间：尚未同步",
        size=11,
        color=colors["text_muted"],
    )
    activity_count_text = ft.Text(
        "0",
        size=22,
        weight=ft.FontWeight.W_600,
        color=colors["text"],
    )
    workout_count_text = ft.Text(
        "0",
        size=22,
        weight=ft.FontWeight.W_600,
        color=colors["text"],
    )
    failure_count_text = ft.Text(
        "0",
        size=22,
        weight=ft.FontWeight.W_600,
        color=colors["text"],
    )
    workout_hint = ft.Text(
        "训练课程已上传至 iGPSPORT 云端，请打开 iGPSPORT 手机 App 同步至码表。",
        size=11,
        color=colors["text_muted"],
        visible=False,
    )
    result_area = ft.Column(
        key="sync-result",
        spacing=theme.SPACE_SM,
        visible=False,
        controls=[
            last_sync_text,
            ft.Row(
                spacing=theme.SPACE_MD,
                controls=[
                    ft.Column(
                        spacing=0,
                        horizontal_alignment=ft.CrossAxisAlignment.START,
                        controls=[
                            ft.Text("活动上传成功", size=11, color=colors["text_muted"]),
                            activity_count_text,
                        ],
                    ),
                    ft.Column(
                        spacing=0,
                        horizontal_alignment=ft.CrossAxisAlignment.START,
                        controls=[
                            ft.Text(
                                "训练课程推送成功",
                                size=11,
                                color=colors["text_muted"],
                            ),
                            workout_count_text,
                        ],
                    ),
                    ft.Column(
                        spacing=0,
                        horizontal_alignment=ft.CrossAxisAlignment.START,
                        controls=[
                            ft.Text("失败", size=11, color=colors["text_muted"]),
                            failure_count_text,
                        ],
                    ),
                ],
            ),
            workout_hint,
        ],
    )

    def _render_result(
        *, activities: int, workouts: int, failures: int
    ) -> None:
        last_sync_text.value = (
            "最近同步时间：" + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        activity_count_text.value = str(activities)
        workout_count_text.value = str(workouts)
        failure_count_text.value = str(failures)
        failure_count_text.color = (
            ft.Colors.RED_400 if failures else colors["text"]
        )
        workout_hint.visible = workouts > 0
        result_area.visible = True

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

    clear_log_button = ft.TextButton(
        "清空日志",
        style=ft.ButtonStyle(
            color=colors["text_muted"],
            padding=ft.Padding(0, 0, 0, 0),
        ),
    )

    def set_buttons_enabled(enabled: bool) -> None:
        for button in action_buttons:
            button.disabled = not enabled
        clear_log_button.disabled = not enabled

    def _prepare_ui(stage_text: str) -> None:
        progress_stage.value = stage_text
        progress_detail.value = ""
        progress_area.visible = True
        result_area.visible = False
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
                _render_result(activities=0, workouts=0, failures=1)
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
                _set_connection(igp_dot, igp_text, "iGPSPORT", True)
                _set_connection(
                    intervals_dot, intervals_text, "Intervals.icu", True
                )
            if result.workouts is not None:
                _set_connection(igp_dot, igp_text, "iGPSPORT", True)
                _set_connection(
                    intervals_dot, intervals_text, "Intervals.icu", True
                )

            _render_result(
                activities=result.activity_uploaded,
                workouts=result.workout_uploaded,
                failures=result.failure_count,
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
                _render_result(activities=0, workouts=0, failures=1)
                return

            append_log(
                "活动同步："
                f"上传成功 {result.uploaded}，"
                f"已存在或跳过 {result.skipped + result.linked}，"
                f"失败 {result.failed}。"
            )
            append_log("活动同步完成" if result.failed == 0 else "活动同步结束，部分项目失败")
            _set_connection(igp_dot, igp_text, "iGPSPORT", True)
            _set_connection(intervals_dot, intervals_text, "Intervals.icu", True)
            _render_result(
                activities=result.uploaded,
                workouts=0,
                failures=result.failed,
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
                _render_result(activities=0, workouts=0, failures=1)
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
            append_log("训练课程推送完成" if result.failed == 0 else "训练课程推送结束，部分项目失败")
            _set_connection(igp_dot, igp_text, "iGPSPORT", True)
            _set_connection(intervals_dot, intervals_text, "Intervals.icu", True)
            _render_result(
                activities=0,
                workouts=result.uploaded,
                failures=result.failed,
            )
        finally:
            _finish_ui()

    def on_clear_log(_: ft.ControlEvent) -> None:
        if busy:
            return
        _append_empty_log()
        page.update()

    one_click_button.controls[0].on_click = _run_one_click  # type: ignore[union-attr]
    sync_igp_button.controls[0].on_click = _run_activity_only  # type: ignore[union-attr]
    upload_igp_workouts_button.controls[0].on_click = _run_workout_only  # type: ignore[union-attr]
    clear_log_button.on_click = on_clear_log

    log_panel = ft.Container(
        content=log,
        padding=theme.SPACE_MD,
        bgcolor=colors["surface_alt"],
        border_radius=theme.RADIUS_SM,
    )
    log_expansion = ft.ExpansionTile(
        key="sync-log",
        title=ft.Text("同步日志", size=14, weight=ft.FontWeight.W_600),
        leading=ft.Icon(ft.Icons.RECEIPT_LONG_OUTLINED, color=colors["accent"]),
        affinity=ft.TileAffinity.LEADING,
        expanded=False,
        maintain_state=True,
        controls=[
            ft.Container(
                padding=ft.Padding(theme.SPACE_MD, 0, theme.SPACE_MD, theme.SPACE_MD),
                content=ft.Column(
                    spacing=theme.SPACE_XS,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.END,
                            controls=[clear_log_button],
                        ),
                        log_panel,
                    ],
                ),
            )
        ],
    )

    return ft.Column(
        spacing=theme.SPACE_MD,
        controls=[
            ft.Column(
                spacing=theme.SPACE_XS,
                controls=[igp_row, intervals_row],
            ),
            ft.Column(
                spacing=theme.SPACE_SM,
                controls=[
                    one_click_button,
                    sync_igp_button,
                    upload_igp_workouts_button,
                ],
            ),
            progress_area,
            result_area,
            log_expansion,
            ft.Container(height=theme.SPACE_SM),
        ],
    )
