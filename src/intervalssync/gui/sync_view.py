"""同步页面：统一入口、双向同步、结果统计与同步记录。"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from datetime import datetime
from typing import Any

import flet as ft

from ..bryton.core import SyncResult as BrytonSyncResult
from ..bryton.core import sync as bryton_sync
from ..bryton.exceptions import BrytonSyncError
from ..bryton.workout import upload_workouts as bryton_upload_workouts
from ..dropbox_client import get_dropbox_app_key
from ..igpsport.core import sync as igpsport_sync
from ..igpsport.workout import upload_workouts as igp_upload_workouts
from . import config as config_module
from . import localization
from . import secrets as secrets_module
from . import support_gamification
from . import sync_tasks
from . import theme

# A page can be rebuilt while a job is still running (for example by switching
# to Settings and back). Keep the process-wide guard so a second sync cannot
# start in that window either.
_SYNC_LOCK = threading.Lock()


def _stage_title(stage: str) -> str:
    return {
        sync_tasks.STAGE_ACTIVITY: "阶段 1/2：iGPSPORT → Intervals.icu（同步骑行活动）",
        sync_tasks.STAGE_WORKOUT: "阶段 2/2：Intervals.icu → iGPSPORT（推送训练课程）",
        sync_tasks.STAGE_DONE: "同步完成",
    }.get(stage, stage)


def build_sync_view(
    page: ft.Page,
    config: config_module.AppConfig,
    store: secrets_module.SecretStore,
    *,
    igpsport_connected: bool = False,
    intervals_connected: bool = False,
) -> ft.Control:
    colors = theme.palette(page)
    mobile = theme.is_mobile(page)
    progress = ft.ProgressBar(
        visible=False,
        color=colors["accent"],
        bgcolor=colors["surface_alt"],
        bar_height=3,
        border_radius=2,
    )
    progress_status = ft.Text(
        "",
        visible=False,
        size=12,
        color=colors["text_muted"],
    )
    log = ft.ListView(
        spacing=4,
        auto_scroll=True,
        height=260 if mobile else 300,
        expand=False,
    )
    stats_refs = support_gamification.StatsCardRefs(
        number=ft.Ref[ft.Text](),
        rank=ft.Ref[ft.Text](),
        breakdown=ft.Ref[ft.Text](),
        target=ft.Ref[ft.Text](),
        remaining=ft.Ref[ft.Text](),
        progress_bar=ft.Ref[ft.ProgressBar](),
    )
    stats_card = support_gamification.build_stats_card(page, config, stats_refs)

    def _action_button(
        label: str,
        icon: str,
        *,
        primary: bool = False,
    ) -> ft.FilledButton | ft.OutlinedButton:
        label_size = 14 if mobile else 15
        content = ft.Row(
            spacing=theme.SPACE_XS,
            alignment=ft.MainAxisAlignment.CENTER,
            controls=[
                ft.Icon(icon, size=17 if mobile else 19),
                ft.Text(
                    label,
                    size=label_size,
                    font_family=None if primary else f"{theme.FONT_BODY}Medium",
                    overflow=ft.TextOverflow.ELLIPSIS,
                    max_lines=1,
                    expand=True,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
        )
        pad = theme.SPACE_SM if not primary else theme.SPACE_MD
        style = ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_SM),
            padding=ft.Padding(pad, theme.SPACE_SM, pad, theme.SPACE_SM),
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
        return button

    one_click_button = _action_button(
        "一键双向同步", ft.Icons.SWAP_VERTICAL_CIRCLE, primary=True
    )
    sync_igp_button = _action_button("仅同步骑行活动", ft.Icons.SYNC)
    upload_igp_workouts_button = _action_button(
        "仅推送训练课程", ft.Icons.FITNESS_CENTER_OUTLINED
    )
    sync_bryton_button = _action_button("仅同步骑行活动", ft.Icons.SYNC)
    upload_bryton_workouts_button = _action_button(
        "仅推送训练课程", ft.Icons.FITNESS_CENTER_OUTLINED
    )

    action_buttons: list[ft.FilledButton | ft.OutlinedButton] = []
    if config.enable_igpsport:
        action_buttons.extend(
            [one_click_button, sync_igp_button, upload_igp_workouts_button]
        )
    if config.enable_bryton:
        action_buttons.extend([sync_bryton_button, upload_bryton_workouts_button])

    connection_dot_on = ft.Icons.CIRCLE
    igp_connection_text = ft.Text(
        "已连接" if igpsport_connected else "未连接",
        size=13,
        color=colors["accent"] if igpsport_connected else colors["text_muted"],
    )
    intervals_connection_text = ft.Text(
        "已连接" if intervals_connected else "未连接",
        size=13,
        color=colors["accent"] if intervals_connected else colors["text_muted"],
    )
    igp_connection_dot = ft.Icon(
        connection_dot_on,
        size=10,
        color=colors["accent"] if igpsport_connected else colors["text_muted"],
    )
    intervals_connection_dot = ft.Icon(
        connection_dot_on,
        size=10,
        color=colors["accent"] if intervals_connected else colors["text_muted"],
    )

    def _set_connection_status(
        text: ft.Text,
        dot: ft.Icon,
        connected: bool,
    ) -> None:
        text.value = "已连接" if connected else "未连接"
        color = colors["accent"] if connected else colors["text_muted"]
        text.color = color
        dot.color = color

    last_sync_text = ft.Text(
        "尚未同步",
        size=13,
        color=colors["text"],
        text_align=ft.TextAlign.RIGHT,
    )
    activity_count_text = ft.Text(
        "0",
        size=24,
        weight=ft.FontWeight.W_600,
        color=colors["text"],
        font_family=theme.FONT_DISPLAY,
    )
    workout_count_text = ft.Text(
        "0",
        size=24,
        weight=ft.FontWeight.W_600,
        color=colors["text"],
        font_family=theme.FONT_DISPLAY,
    )
    success_count_text = ft.Text(
        "0",
        size=24,
        weight=ft.FontWeight.W_600,
        color=colors["text"],
        font_family=theme.FONT_DISPLAY,
    )
    failure_count_text = ft.Text(
        "0",
        size=24,
        weight=ft.FontWeight.W_600,
        color=colors["text"],
        font_family=theme.FONT_DISPLAY,
    )

    empty_log_text = ft.Text(
        "暂无同步记录。",
        size=12,
        color=colors["text_muted"],
        selectable=False,
    )

    def _show_empty_log() -> None:
        log.controls.clear()
        log.controls.append(empty_log_text)

    def append_log(message: str) -> None:
        message = localization.localize_sync_message(message)
        line_color = colors["text"]
        if message.startswith("✗"):
            line_color = ft.Colors.RED_400
        elif message.startswith("⚠"):
            line_color = ft.Colors.ORANGE_400
        elif message.startswith("✓") or message.startswith("本次同步完成"):
            line_color = colors["accent"]
        elif message.startswith("──") or message.startswith("阶段 "):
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

    def _render_status(
        *,
        activity_uploaded: int,
        workout_uploaded: int,
        success: int,
        failure: int,
    ) -> None:
        last_sync_text.value = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        activity_count_text.value = str(activity_uploaded)
        workout_count_text.value = str(workout_uploaded)
        success_count_text.value = str(success)
        failure_count_text.value = str(failure)
        failure_count_text.color = (
            ft.Colors.RED_400 if failure else colors["text"]
        )
        success_count_text.color = (
            colors["accent"] if success else colors["text"]
        )

    def _on_sync_complete(*, activities: int = 0, workouts: int = 0) -> None:
        milestone = support_gamification.record_uploads(
            config,
            activities=activities,
            workouts=workouts,
        )
        support_gamification.update_stats_display(page, config, stats_refs)
        if milestone is not None and hasattr(page, "run_task"):
            async def _celebrate() -> None:
                await support_gamification.show_milestone_dialog(page, milestone)

            page.run_task(_celebrate)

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

    def _prepare_ui(stage_text: str) -> None:
        log.controls.clear()
        progress.visible = True
        progress.value = None
        progress_status.visible = True
        progress_status.value = stage_text
        set_buttons_enabled(False)
        page.update()

    def _finish_ui() -> None:
        try:
            progress.visible = False
            progress.value = None
            progress_status.visible = False
            progress_status.value = ""
            set_buttons_enabled(True)
            page.update()
        finally:
            _release_sync()

    clear_log_button = ft.TextButton(
        "清空日志",
        disabled=False,
        style=ft.ButtonStyle(
            color=colors["text_muted"],
            padding=ft.Padding(0, 0, 0, 0),
        ),
    )

    def set_buttons_enabled(enabled: bool) -> None:
        for button in action_buttons:
            button.disabled = not enabled
        clear_log_button.disabled = not enabled

    async def _run_in_thread(
        job: Callable[..., Any],
    ) -> Any:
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
                else:
                    progress_status.value = _stage_title(payload)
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

    async def _read_igpsport_credentials() -> str | None:
        igp_password = await store.get(secrets_module.IGP_PASSWORD)
        if not config.igp_user or not igp_password:
            _notify("请先在设置中填写 iGPSPORT 账号和登录密码。")
            return None
        return igp_password

    async def _run_one_click(_: ft.ControlEvent) -> None:
        if not _reserve_sync():
            _notify("已有同步任务正在进行，请等待完成。")
            return
        try:
            igp_password = await _read_igpsport_credentials()
            if igp_password is None:
                return
            api_key = await store.get(secrets_module.INTERVALS_API_KEY)
            if not api_key:
                _notify("请先在设置中填写 Intervals.icu API Key。")
                return
            dropbox_refresh_token = await store.get(
                secrets_module.DROPBOX_REFRESH_TOKEN
            )
            dropbox_app_key = get_dropbox_app_key()

            _prepare_ui("正在准备同步…")
            try:
                result = await _run_in_thread(
                    lambda report, stage: sync_tasks.run_bidirectional_sync(
                        config,
                        igp_password=igp_password,
                        intervals_api_key=api_key,
                        dropbox_refresh_token=dropbox_refresh_token,
                        dropbox_app_key=dropbox_app_key,
                        progress=report,
                        on_stage=stage,
                        activity_sync_function=igpsport_sync,
                        workout_upload_function=igp_upload_workouts,
                    )
                )
            except Exception as exc:  # noqa: BLE001 — keep the UI recoverable
                append_log(f"✗ 同步异常：{localization.localize_error_message(str(exc))}")
                _notify("同步发生异常，请查看同步记录。")
                _render_status(
                    activity_uploaded=0,
                    workout_uploaded=0,
                    success=0,
                    failure=1,
                )
                return

            append_log("")
            if result.activity_error:
                append_log(
                    "✗ 阶段 1 失败："
                    + localization.localize_error_message(result.activity_error)
                )
                append_log("已停止后续阶段，未推送训练课程。")
            elif result.activities is not None:
                append_log(
                    "活动同步："
                    f"上传成功 {result.activities.uploaded}，"
                    f"已存在或跳过 {result.activities.skipped + result.activities.linked}，"
                    f"失败 {result.activities.failed}。"
                )

            if result.workout_error:
                append_log(
                    "✗ 阶段 2 失败："
                    + localization.localize_error_message(result.workout_error)
                )
            elif result.workouts is not None:
                append_log(
                    "训练课程推送："
                    f"推送成功 {result.workouts.uploaded}，"
                    f"跳过 {result.workouts.skipped + result.workouts.no_steps}，"
                    f"失败 {result.workouts.failed}。"
                )
                if result.workouts.uploaded:
                    append_log(
                        "训练课程已上传至 iGPSPORT 云端，"
                        "请打开 iGPSPORT 手机 App 同步至码表。"
                    )
            elif result.stopped_after_activity_error:
                append_log("训练课程推送：未执行（第一阶段已中断）。")

            if result.activity_error or result.workout_error:
                append_log("同步中断，未完成全部阶段。")
            else:
                append_log("本次同步完成")

            if result.activities is not None:
                _set_connection_status(igp_connection_text, igp_connection_dot, True)
                _set_connection_status(
                    intervals_connection_text, intervals_connection_dot, True
                )
            if result.workouts is not None:
                _set_connection_status(igp_connection_text, igp_connection_dot, True)
                _set_connection_status(
                    intervals_connection_text, intervals_connection_dot, True
                )
            _render_status(
                activity_uploaded=result.activity_uploaded,
                workout_uploaded=result.workout_uploaded,
                success=result.success_count,
                failure=result.failure_count,
            )
            _on_sync_complete(
                activities=result.activity_uploaded,
                workouts=result.workout_uploaded,
            )
            if result.activity_error:
                _notify("同步中断：第一阶段失败，请查看同步记录。")
            elif result.workout_error:
                _notify("训练课程推送失败，请查看同步记录。")
            elif result.failure_count:
                _notify(f"同步完成，但有 {result.failure_count} 项失败。")
        finally:
            _finish_ui()

    async def _run_activity_only(_: ft.ControlEvent) -> None:
        if not _reserve_sync():
            _notify("已有同步任务正在进行，请等待完成。")
            return
        try:
            igp_password = await _read_igpsport_credentials()
            if igp_password is None:
                return
            api_key = await store.get(secrets_module.INTERVALS_API_KEY)
            if not api_key:
                _notify("请先在设置中填写 Intervals.icu API Key。")
                return
            dropbox_refresh_token = await store.get(
                secrets_module.DROPBOX_REFRESH_TOKEN
            )
            dropbox_app_key = get_dropbox_app_key()

            _prepare_ui("正在同步骑行活动（iGPSPORT → Intervals.icu）…")
            try:
                result = await _run_in_thread(
                    lambda report, _stage: sync_tasks.run_igpsport_activity_sync(
                        config,
                        igp_password=igp_password,
                        intervals_api_key=api_key,
                        dropbox_refresh_token=dropbox_refresh_token,
                        dropbox_app_key=dropbox_app_key,
                        progress=report,
                        sync_function=igpsport_sync,
                    )
                )
            except Exception as exc:  # noqa: BLE001
                append_log(f"✗ 活动同步失败：{localization.localize_error_message(str(exc))}")
                _notify("活动同步失败，请查看同步记录。")
                _render_status(
                    activity_uploaded=0,
                    workout_uploaded=0,
                    success=0,
                    failure=1,
                )
                return

            append_log("")
            append_log(
                "活动同步："
                f"上传成功 {result.uploaded}，"
                f"已存在或跳过 {result.skipped + result.linked}，"
                f"失败 {result.failed}。"
            )
            append_log("活动同步完成。" if not result.failed else "活动同步结束，部分项目失败。")
            _set_connection_status(igp_connection_text, igp_connection_dot, True)
            _set_connection_status(
                intervals_connection_text, intervals_connection_dot, True
            )
            _render_status(
                activity_uploaded=result.uploaded,
                workout_uploaded=0,
                success=result.uploaded,
                failure=result.failed,
            )
            _on_sync_complete(activities=result.uploaded)
            if result.failed:
                _notify(f"活动同步完成，但有 {result.failed} 项失败。")
        finally:
            _finish_ui()

    async def _run_workout_only(_: ft.ControlEvent) -> None:
        if not _reserve_sync():
            _notify("已有同步任务正在进行，请等待完成。")
            return
        try:
            igp_password = await _read_igpsport_credentials()
            if igp_password is None:
                return
            api_key = await store.get(secrets_module.INTERVALS_API_KEY)
            if not api_key:
                _notify("请先在设置中填写 Intervals.icu API Key。")
                return

            _prepare_ui("正在推送训练课程（Intervals.icu → iGPSPORT）…")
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
                    f"✗ 训练课程推送失败："
                    f"{localization.localize_error_message(str(exc))}"
                )
                _notify("训练课程推送失败，请查看同步记录。")
                _render_status(
                    activity_uploaded=0,
                    workout_uploaded=0,
                    success=0,
                    failure=1,
                )
                return

            append_log("")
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
            append_log("训练课程推送完成。" if not result.failed else "训练课程推送结束，部分项目失败。")
            _set_connection_status(igp_connection_text, igp_connection_dot, True)
            _set_connection_status(
                intervals_connection_text, intervals_connection_dot, True
            )
            _render_status(
                activity_uploaded=0,
                workout_uploaded=result.uploaded,
                success=result.uploaded,
                failure=result.failed,
            )
            _on_sync_complete(workouts=result.uploaded)
            if result.failed:
                _notify(f"训练课程推送完成，但有 {result.failed} 项失败。")
        finally:
            _finish_ui()

    async def _run_bryton_activity(_: ft.ControlEvent) -> None:
        if not _reserve_sync():
            _notify("已有同步任务正在进行，请等待完成。")
            return
        try:
            bryton_password = await store.get(secrets_module.BRYTON_PASSWORD)
            if not config.bryton_user or not bryton_password:
                _notify("请先在设置的高级选项中填写 Bryton Active 账号和密码。")
                return
            api_key = await store.get(secrets_module.INTERVALS_API_KEY)
            if not api_key:
                _notify("请先在设置中填写 Intervals.icu API Key。")
                return
            dropbox_refresh_token = await store.get(
                secrets_module.DROPBOX_REFRESH_TOKEN
            )
            dropbox_app_key = get_dropbox_app_key()

            _prepare_ui("正在同步骑行活动（Bryton Active → Intervals.icu）…")
            try:
                result = await _run_in_thread(
                    lambda report, _stage: sync_tasks.run_bryton_activity_sync(
                        config,
                        bryton_password=bryton_password,
                        intervals_api_key=api_key,
                        dropbox_refresh_token=dropbox_refresh_token,
                        dropbox_app_key=dropbox_app_key,
                        progress=report,
                        sync_function=bryton_sync,
                    )
                )
            except BrytonSyncError as exc:
                append_log(
                    f"✗ Bryton 活动同步失败："
                    f"{localization.localize_error_message(str(exc))}"
                )
                _notify("Bryton 活动同步失败，请查看同步记录。")
                return
            except Exception as exc:  # noqa: BLE001
                append_log(
                    f"✗ Bryton 活动同步异常："
                    f"{localization.localize_error_message(str(exc))}"
                )
                _notify("Bryton 活动同步异常，请查看同步记录。")
                return

            append_log("")
            append_log(
                "Bryton 活动同步："
                f"上传成功 {result.uploaded}，"
                f"已存在或跳过 {result.skipped}，"
                f"失败 {result.failed}。"
            )
            _set_connection_status(
                intervals_connection_text, intervals_connection_dot, True
            )
            _render_status(
                activity_uploaded=result.uploaded,
                workout_uploaded=0,
                success=result.uploaded,
                failure=result.failed,
            )
            _on_sync_complete(activities=result.uploaded)
        finally:
            _finish_ui()

    async def _run_bryton_workout(_: ft.ControlEvent) -> None:
        if not _reserve_sync():
            _notify("已有同步任务正在进行，请等待完成。")
            return
        try:
            bryton_password = await store.get(secrets_module.BRYTON_PASSWORD)
            if not config.bryton_user or not bryton_password:
                _notify("请先在设置的高级选项中填写 Bryton Active 账号和密码。")
                return
            api_key = await store.get(secrets_module.INTERVALS_API_KEY)
            if not api_key:
                _notify("请先在设置中填写 Intervals.icu API Key。")
                return

            _prepare_ui("正在推送训练课程（Intervals.icu → Bryton Active）…")
            try:
                result = await _run_in_thread(
                    lambda report, _stage: sync_tasks.run_bryton_workout_upload(
                        config,
                        bryton_password=bryton_password,
                        intervals_api_key=api_key,
                        progress=report,
                        upload_function=bryton_upload_workouts,
                    )
                )
            except BrytonSyncError as exc:
                append_log(
                    f"✗ Bryton 训练课程推送失败："
                    f"{localization.localize_error_message(str(exc))}"
                )
                _notify("Bryton 训练课程推送失败，请查看同步记录。")
                return
            except Exception as exc:  # noqa: BLE001
                append_log(
                    f"✗ Bryton 训练课程推送异常："
                    f"{localization.localize_error_message(str(exc))}"
                )
                _notify("Bryton 训练课程推送异常，请查看同步记录。")
                return

            append_log("")
            append_log(
                "Bryton 训练课程推送："
                f"推送成功 {result.uploaded}，"
                f"跳过 {result.skipped + result.no_steps}，"
                f"失败 {result.failed}。"
            )
            _set_connection_status(
                intervals_connection_text, intervals_connection_dot, True
            )
            _render_status(
                activity_uploaded=0,
                workout_uploaded=result.uploaded,
                success=result.uploaded,
                failure=result.failed,
            )
            _on_sync_complete(workouts=result.uploaded)
        finally:
            _finish_ui()

    def on_clear_log(_: ft.ControlEvent) -> None:
        if busy:
            return
        _show_empty_log()
        page.update()

    one_click_button.on_click = _run_one_click
    sync_igp_button.on_click = _run_activity_only
    upload_igp_workouts_button.on_click = _run_workout_only
    sync_bryton_button.on_click = _run_bryton_activity
    upload_bryton_workouts_button.on_click = _run_bryton_workout
    clear_log_button.on_click = on_clear_log

    core_controls: list[ft.Control] = []
    if config.enable_igpsport:
        core_controls.extend(
            [
                ft.Row(spacing=0, controls=[one_click_button]),
                ft.Row(spacing=0, controls=[sync_igp_button]),
                ft.Row(spacing=0, controls=[upload_igp_workouts_button]),
                ft.Text(
                    "训练课程上传至 iGPSPORT 云端后，"
                    "请打开 iGPSPORT 手机 App 同步至码表。",
                    size=11,
                    color=colors["text_muted"],
                ),
            ]
        )
    elif config.enable_bryton:
        core_controls.append(
            ft.Text(
                "iGPSPORT 未启用，可在设置中开启。",
                size=12,
                color=colors["text_muted"],
            )
        )

    action_controls: list[ft.Control] = []
    if core_controls:
        action_controls.append(
            theme.surface_card(
                page,
                ft.Column(
                    spacing=theme.SPACE_SM,
                    controls=[
                        theme.section_label("同步操作", page),
                        *core_controls,
                    ],
                ),
                padding=theme.SPACE_LG,
            )
        )
    if config.enable_bryton:
        action_controls.append(
            ft.Container(
                content=ft.ExpansionTile(
                    title=ft.Text(
                        "其他同步（Bryton Active）",
                        size=14,
                        weight=ft.FontWeight.W_600,
                        color=colors["text"],
                    ),
                    subtitle=ft.Text(
                        "默认收起，避免干扰 iGPSPORT 常用操作。",
                        size=11,
                        color=colors["text_muted"],
                    ),
                    leading=ft.Icon(ft.Icons.BICYCLE_OUTLINED, color=colors["accent"]),
                    affinity=ft.TileAffinity.LEADING,
                    expanded=not config.enable_igpsport,
                    controls=[
                        ft.Container(
                            padding=ft.Padding(
                                theme.SPACE_MD,
                                0,
                                theme.SPACE_MD,
                                theme.SPACE_MD,
                            ),
                            content=ft.Column(
                                spacing=theme.SPACE_SM,
                                controls=[
                                    ft.Row(spacing=0, controls=[sync_bryton_button]),
                                    ft.Row(
                                        spacing=0,
                                        controls=[upload_bryton_workouts_button],
                                    ),
                                ],
                            ),
                        )
                    ],
                ),
                bgcolor=colors["surface"],
                border=ft.Border.all(1, colors["border"]),
                border_radius=theme.RADIUS_MD,
            )
        )

    if not action_controls:
        action_controls.append(
            theme.muted_text("请先在设置中启用同步数据源。", page)
        )

    connection_card = theme.surface_card(
        page,
        ft.Column(
            spacing=theme.SPACE_SM,
            controls=[
                theme.section_label("连接状态", page),
                ft.Row(
                    spacing=theme.SPACE_SM,
                    controls=[
                        igp_connection_dot,
                        ft.Text("iGPSPORT", size=13, color=colors["text"], expand=True),
                        igp_connection_text,
                    ],
                ),
                ft.Row(
                    spacing=theme.SPACE_SM,
                    controls=[
                        intervals_connection_dot,
                        ft.Text(
                            "Intervals.icu",
                            size=13,
                            color=colors["text"],
                            expand=True,
                        ),
                        intervals_connection_text,
                    ],
                ),
            ],
        ),
        padding=theme.SPACE_LG,
    )

    def _metric_tile(label: str, value_control: ft.Text) -> ft.Container:
        return ft.Container(
            content=ft.Column(
                spacing=2,
                horizontal_alignment=ft.CrossAxisAlignment.START,
                controls=[
                    ft.Text(label, size=11, color=colors["text_muted"]),
                    value_control,
                ],
            ),
            expand=True,
        )

    result_card = theme.surface_card(
        page,
        ft.Column(
            spacing=theme.SPACE_MD,
            controls=[
                theme.section_label("同步状态", page),
                ft.Row(
                    spacing=theme.SPACE_SM,
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(
                            "最近同步时间",
                            size=12,
                            color=colors["text_muted"],
                        ),
                        last_sync_text,
                    ],
                ),
                ft.Divider(height=1, color=colors["border"]),
                ft.Row(
                    spacing=theme.SPACE_MD,
                    controls=[
                        _metric_tile("本次上传活动数量", activity_count_text),
                        _metric_tile("本次推送训练课程数量", workout_count_text),
                    ],
                ),
                ft.Row(
                    spacing=theme.SPACE_MD,
                    controls=[
                        _metric_tile("成功数量", success_count_text),
                        _metric_tile("失败数量", failure_count_text),
                    ],
                ),
            ],
        ),
        padding=theme.SPACE_LG,
    )

    log_panel = ft.Container(
        content=ft.Column(
            spacing=theme.SPACE_SM,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        theme.section_label("同步记录", page),
                        ft.Row(
                            spacing=theme.SPACE_XS,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Text(
                                    "实时",
                                    size=10,
                                    color=colors["accent"],
                                    font_family=f"{theme.FONT_BODY}Medium",
                                ),
                                clear_log_button,
                            ],
                        ),
                    ],
                ),
                ft.Container(
                    content=log,
                    expand=True,
                    padding=theme.SPACE_MD,
                    bgcolor=colors["surface_alt"],
                    border_radius=theme.RADIUS_SM,
                    border=ft.Border(left=ft.BorderSide(3, colors["accent"])),
                ),
            ],
        ),
        padding=theme.SPACE_LG,
        bgcolor=colors["surface"],
        border=ft.Border.all(1, colors["border"]),
        border_radius=theme.RADIUS_MD,
    )

    stats_expansion = ft.Container(
        content=ft.ExpansionTile(
            title=ft.Text(
                "同步统计与支持",
                size=14,
                weight=ft.FontWeight.W_600,
                color=colors["text"],
            ),
            subtitle=ft.Text(
                "累计同步次数、里程碑与支持开发者",
                size=11,
                color=colors["text_muted"],
            ),
            leading=ft.Icon(ft.Icons.INSIGHTS_OUTLINED, color=colors["accent"]),
            affinity=ft.TileAffinity.LEADING,
            controls=[stats_card],
        ),
        bgcolor=colors["surface"],
        border=ft.Border.all(1, colors["border"]),
        border_radius=theme.RADIUS_MD,
    )

    _show_empty_log()

    return ft.Column(
        spacing=theme.SPACE_MD,
        controls=[
            connection_card,
            *action_controls,
            ft.Column(
                spacing=theme.SPACE_XS,
                controls=[progress_status, progress],
            ),
            result_card,
            log_panel,
            stats_expansion,
            *(
                [
                    support_gamification.build_dev_milestone_panel(
                        page, config, stats_refs
                    )
                ]
                if support_gamification.dev_mode_enabled()
                else []
            ),
            ft.Container(height=theme.SPACE_MD),
        ],
    )
