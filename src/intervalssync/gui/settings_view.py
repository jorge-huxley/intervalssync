"""设置页面：保存账号、同步选项与高级设置。"""

from __future__ import annotations

import asyncio
from typing import Awaitable, Callable

import flet as ft
from flet_permission_handler import Permission, PermissionHandler, PermissionStatus

from . import config as config_module
from . import secrets as secrets_module
from ..igpsport.core import CYCLING_ACTIVITY_TYPES
from ..dropbox_client import (
    DEFAULT_DROPBOX_FOLDER,
    finish_dropbox_auth,
    get_dropbox_app_key,
    start_dropbox_auth,
)
from . import theme
from . import profile_sync_ui
from . import connection_check
from . import localization
from .system import open_folder

_ACTIVITY_TYPE_LABELS_ZH = {
    "Ride": "骑行",
    "MountainBikeRide": "山地骑行",
    "GravelRide": "砾石路骑行",
    "VirtualRide": "虚拟骑行",
    "EBikeRide": "电助力骑行",
    "EMountainBikeRide": "电助力山地骑行",
    "TrackRide": "场地骑行",
    "Cyclocross": "公路越野",
    "Handcycle": "手摇车",
    "Velomobile": "躺车",
}


def _developer_step_controls(config: config_module.AppConfig) -> list[ft.Control]:
    """Pipeline step toggles — not shown in Settings; kept for local/dev use."""
    return [
        ft.Switch(label="列出活动", value=config.step_list_activities),
        ft.Switch(label="获取下载地址", value=config.step_get_download_url),
        ft.Switch(label="下载 .fit 文件", value=config.step_download_fit),
        ft.Switch(label="上传到 intervals.icu", value=config.step_upload_intervals),
    ]


async def build_settings_view(
    page: ft.Page,
    config: config_module.AppConfig,
    store: secrets_module.SecretStore,
    on_saved: Callable[[], Awaitable[None]],
    perms: PermissionHandler | None = None,
    apply_download_location: Callable[[], Awaitable[None]] | None = None,
    on_profile_sync_check: Callable[[], Awaitable[None]] | None = None,
) -> ft.Control:
    colors = theme.palette(page)

    existing_igp_password = await store.get(secrets_module.IGP_PASSWORD) or ""
    existing_bryton_password = await store.get(secrets_module.BRYTON_PASSWORD) or ""
    existing_api_key = await store.get(secrets_module.INTERVALS_API_KEY) or ""
    existing_dropbox_token = await store.get(secrets_module.DROPBOX_REFRESH_TOKEN)
    dropbox_app_key = get_dropbox_app_key()

    is_mobile = theme.is_mobile(page)

    def _input_field(**kwargs: object) -> ft.TextField:
        kwargs.setdefault("border_radius", theme.RADIUS_SM)
        if is_mobile:
            kwargs.setdefault("text_size", 14)
        return ft.TextField(**kwargs)

    enable_igpsport = ft.Switch(
        label="启用 iGPSPORT",
        value=config.enable_igpsport,
        active_color=colors["accent"],
    )
    igp_region_value = (
        config.igp_region if config.igp_region in ("international", "china") else "international"
    )
    igp_region = ft.Dropdown(
        label="iGPSPORT 区服",
        value=igp_region_value,
        options=[
            ft.dropdown.Option("international", "国际区"),
            ft.dropdown.Option("china", "中国区"),
        ],
        helper_text="账号在 app.igpsport.cn 登录时请选择「中国区」",
    )
    igp_user = _input_field(
        label=(
            "iGPSPORT 账号（手机号）"
            if igp_region_value == "china"
            else "iGPSPORT 账号（邮箱）"
        ),
        value=config.igp_user,
        prefix_icon=ft.Icons.PERSON_OUTLINED,
        autofocus=not config.igp_user,
    )
    igp_password = _input_field(
        label="iGPSPORT 登录密码",
        value=existing_igp_password,
        prefix_icon=ft.Icons.LOCK_OUTLINED,
        password=True,
        can_reveal_password=True,
    )

    enable_bryton = ft.Switch(
        label="启用 Bryton Active",
        value=config.enable_bryton,
        active_color=colors["accent"],
    )
    bryton_region_value = (
        config.bryton_region
        if config.bryton_region in ("international", "china")
        else "international"
    )
    bryton_region = ft.Dropdown(
        label="Bryton 区服",
        value=bryton_region_value,
        options=[
            ft.dropdown.Option("international", "国际区"),
            ft.dropdown.Option("china", "中国区"),
        ],
        helper_text="账号在中国区 Bryton App 注册时请选择「中国区」",
    )
    bryton_user = _input_field(
        label="Bryton Active 邮箱",
        value=config.bryton_user,
        prefix_icon=ft.Icons.PERSON_OUTLINED,
    )
    bryton_password = _input_field(
        label="Bryton Active 密码",
        value=existing_bryton_password,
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

    igp_connection_state = (
        "已连接"
        if config.enable_igpsport and config.igp_user and existing_igp_password
        else "未连接"
    )
    intervals_connection_state = "已连接" if existing_api_key else "未连接"
    connection_status = ft.Text(
        f"连接状态：iGPSPORT {igp_connection_state} · "
        f"Intervals.icu {intervals_connection_state}",
        size=12,
        color=colors["text_muted"],
    )
    test_connection_button = ft.OutlinedButton(
        "测试连接",
        icon=ft.Icons.WIFI_TETHERING,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_SM),
        ),
    )
    test_connection_button.expand = True

    max_activities = _input_field(
        label="同步最近活动数量",
        value=str(config.max_activities),
        prefix_icon=ft.Icons.FORMAT_LIST_NUMBERED,
        keyboard_type=ft.KeyboardType.NUMBER,
        helper="每次同步读取最近多少条骑行活动",
    )

    workout_days_ahead = _input_field(
        label="推送训练课程天数",
        value=str(config.workout_days_ahead),
        prefix_icon=ft.Icons.CALENDAR_MONTH_OUTLINED,
        keyboard_type=ft.KeyboardType.NUMBER,
        helper="推送 intervals.icu 中未来多少天的计划训练课程；1 表示仅今天",
    )

    activity_type = ft.Dropdown(
        label="Intervals.icu 活动类型",
        value=config.activity_type,
        border_radius=theme.RADIUS_SM,
        options=[
            ft.dropdown.Option(key="", text="不修改（保留上传时的类型）"),
            *(
                ft.dropdown.Option(
                    key=value,
                    text=_ACTIVITY_TYPE_LABELS_ZH.get(value, label),
                )
                for value, label in CYCLING_ACTIVITY_TYPES
            ),
        ],
    )

    delete_after_upload = ft.Switch(
        label="上传后删除本地文件",
        value=config.delete_after_upload,
        active_color=colors["accent"],
    )

    force_resync = ft.Switch(
        label="强制重新同步（即使已上传也重新下载）",
        value=config.force_resync,
        active_color=colors["accent"],
    )

    upload_dropbox = ft.Switch(
        label="将活动上传到 Dropbox",
        value=(
            config.upload_dropbox
            and bool(existing_dropbox_token)
            and bool(dropbox_app_key)
        ),
        disabled=not bool(existing_dropbox_token and dropbox_app_key),
        active_color=colors["accent"],
    )
    dropbox_folder = _input_field(
        label="Dropbox 文件夹",
        value=config.dropbox_folder or DEFAULT_DROPBOX_FOLDER,
        prefix_icon=ft.Icons.FOLDER_OUTLINED,
        helper="Dropbox 路径，例如 /Fit files",
    )
    dropbox_date_filenames_switch = ft.Switch(
        label="Dropbox 文件名使用日期",
        value=config.dropbox_date_filenames,
        active_color=colors["accent"],
    )
    dropbox_date_filenames = ft.Column(
        spacing=4,
        tight=True,
        controls=[
            dropbox_date_filenames_switch,
            ft.Text(
                "iGPSPORT：ride-0-YYYY-MM-DD-HH-MM-SS.fit · "
                "Bryton：YYMMDDHHMMSS.fit",
                size=12,
                color=colors["text_muted"],
            ),
        ],
    )
    dropbox_status = ft.Text(
        (
            "已连接"
            if existing_dropbox_token and dropbox_app_key
            else "此安装包未配置 Dropbox App Key"
            if not dropbox_app_key
            else "未连接"
        ),
        size=13,
        color=colors["text_muted"],
    )
    dropbox_auth_code = _input_field(
        label="Dropbox 授权码",
        prefix_icon=ft.Icons.KEY_OUTLINED,
        visible=False,
    )
    dropbox_finish_button = ft.OutlinedButton(
        "完成连接",
        icon=ft.Icons.CHECK,
        visible=False,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_SM),
        ),
    )
    dropbox_auth_flow = None

    async def connect_dropbox(_: ft.ControlEvent) -> None:
        nonlocal dropbox_auth_flow
        if not dropbox_app_key:
            page.show_dialog(
                ft.SnackBar(ft.Text("此安装包未配置 Dropbox App Key。"))
            )
            return
        dropbox_auth_flow, auth_url = start_dropbox_auth(dropbox_app_key)
        dropbox_auth_code.visible = True
        dropbox_finish_button.visible = True
        dropbox_auth_code.value = ""
        await page.launch_url(auth_url)
        page.show_dialog(
            ft.SnackBar(ft.Text("请粘贴 Dropbox 授权码。"))
        )
        page.update()

    async def finish_dropbox(_: ft.ControlEvent) -> None:
        nonlocal dropbox_auth_flow
        if dropbox_auth_flow is None:
            page.show_dialog(ft.SnackBar(ft.Text("请先发起 Dropbox 连接。")))
            return
        if not dropbox_auth_code.value:
            page.show_dialog(ft.SnackBar(ft.Text("请先粘贴 Dropbox 授权码。")))
            return
        try:
            refresh_token = finish_dropbox_auth(
                dropbox_auth_flow, dropbox_auth_code.value
            )
        except Exception as exc:  # noqa: BLE001 — show auth failures directly
            page.show_dialog(
                ft.SnackBar(ft.Text(f"Dropbox 连接失败：{exc}"))
            )
            return
        if not refresh_token:
            page.show_dialog(
                ft.SnackBar(ft.Text("Dropbox 未返回刷新令牌。"))
            )
            return
        await store.set(secrets_module.DROPBOX_REFRESH_TOKEN, refresh_token)
        dropbox_auth_flow = None
        dropbox_auth_code.visible = False
        dropbox_finish_button.visible = False
        dropbox_status.value = "已连接"
        upload_dropbox.disabled = False
        upload_dropbox.value = True
        dropbox_disconnect_button.disabled = False
        page.show_dialog(ft.SnackBar(ft.Text("Dropbox 已连接。")))
        page.update()

    async def disconnect_dropbox(_: ft.ControlEvent) -> None:
        await store.delete(secrets_module.DROPBOX_REFRESH_TOKEN)
        config.upload_dropbox = False
        config_module.save(config)
        upload_dropbox.value = False
        upload_dropbox.disabled = True
        dropbox_status.value = "未连接"
        page.show_dialog(ft.SnackBar(ft.Text("Dropbox 已断开连接。")))
        page.update()

    dropbox_connect_button = ft.OutlinedButton(
        "连接 Dropbox",
        icon=ft.Icons.CLOUD_UPLOAD_OUTLINED,
        disabled=not bool(dropbox_app_key),
        on_click=connect_dropbox,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_SM),
        ),
    )
    dropbox_disconnect_button = ft.TextButton(
        "断开连接",
        icon=ft.Icons.LINK_OFF,
        disabled=not bool(existing_dropbox_token),
        on_click=disconnect_dropbox,
    )
    dropbox_finish_button.on_click = finish_dropbox

    dropbox_options = ft.ExpansionTile(
        title=ft.Text("Dropbox", weight=ft.FontWeight.W_500),
        subtitle=ft.Text(
            dropbox_status.value or "可选的云端备份",
            size=12,
            color=colors["text_muted"],
        ),
        leading=ft.Icon(ft.Icons.CLOUD_OUTLINED, color=colors["accent"]),
        affinity=ft.TileAffinity.LEADING,
        expanded=config.upload_dropbox,
        controls=[
            ft.Container(
                padding=ft.Padding(theme.SPACE_MD, 0, theme.SPACE_MD, theme.SPACE_SM),
                content=ft.Column(
                    spacing=theme.SPACE_SM,
                    controls=[
                        dropbox_status,
                        ft.Row(
                            spacing=theme.SPACE_SM,
                            controls=[
                                dropbox_connect_button,
                                dropbox_disconnect_button,
                            ],
                        ),
                        dropbox_auth_code,
                        dropbox_finish_button,
                        upload_dropbox,
                        dropbox_folder,
                        dropbox_date_filenames,
                    ],
                ),
            )
        ],
    )

    profile_sync_status = ft.Text(
        "正在检查…",
        size=12,
        color=colors["text_muted"],
        max_lines=2,
        no_wrap=False,
        overflow=ft.TextOverflow.ELLIPSIS,
    )
    profile_sync_hint = ft.Text(
        "请先填写 iGPSPORT 账号密码和 Intervals.icu API Key。",
        size=12,
        color=colors["text_muted"],
        visible=False,
    )
    profile_sync_message_area = ft.Container(
        height=34,
        content=ft.Column(
            tight=True,
            spacing=0,
            controls=[profile_sync_status, profile_sync_hint],
        ),
        alignment=ft.Alignment.TOP_LEFT,
    )
    profile_sync_button = ft.OutlinedButton(
        "立即同步账号档案",
        icon=ft.Icons.SYNC,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_SM),
        ),
    )
    profile_sync_check_on_launch = ft.Switch(
        label="启动应用时检查",
        value=config.profile_sync_check_on_launch,
        active_color=colors["accent"],
    )
    profile_sync_actions = ft.Row(
        spacing=theme.SPACE_MD,
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            profile_sync_button,
            profile_sync_check_on_launch,
        ],
    )

    async def refresh_profile_sync_status() -> None:
        creds = await profile_sync_ui.credentials_ready(config, store)
        if creds is None:
            profile_sync_status.visible = False
            profile_sync_hint.visible = True
            profile_sync_button.disabled = True
            page.update()
            return

        profile_sync_hint.visible = False
        profile_sync_status.visible = True
        profile_sync_button.disabled = False
        profile_sync_status.value = "正在检查…"
        page.update()
        status = await profile_sync_ui.check_profile_thresholds(config, store)
        profile_sync_status.value = profile_sync_ui.format_threshold_status(status)
        page.update()

    async def on_profile_sync_click(_: ft.ControlEvent) -> None:
        profile_sync_button.disabled = True
        page.update()
        await profile_sync_ui.sync_with_feedback(page, config, store)
        await refresh_profile_sync_status()

    profile_sync_button.on_click = on_profile_sync_click

    async def on_profile_tile_change(e: ft.ControlEvent) -> None:
        if e.control.expanded:
            await refresh_profile_sync_status()

    profile_sync_options = ft.ExpansionTile(
        title=ft.Text("iGPSPORT 账号档案", weight=ft.FontWeight.W_500),
        subtitle=ft.Text(
            "同步 intervals.icu 的 FTP、LTHR、最大心率、体重和区间",
            size=12,
            color=colors["text_muted"],
        ),
        leading=ft.Icon(ft.Icons.MONITOR_HEART_OUTLINED, color=colors["accent"]),
        affinity=ft.TileAffinity.LEADING,
        on_change=on_profile_tile_change,
        controls=[
            ft.Container(
                padding=ft.Padding(theme.SPACE_MD, 0, theme.SPACE_MD, theme.SPACE_SM),
                content=ft.Column(
                    tight=True,
                    spacing=theme.SPACE_XS,
                    controls=[
                        profile_sync_message_area,
                        profile_sync_actions,
                    ],
                ),
            )
        ],
    )

    save_to_downloads = ft.Switch(
        label="保存到手机「下载」文件夹",
        value=config.save_to_downloads,
        active_color=colors["accent"],
    )

    if is_mobile:
        if config.save_to_downloads:
            note = "已保存到手机「下载」文件夹（Download/intervalssync-fit）。"
        else:
            note = (
                "文件保存在应用私有目录，上传到 intervals.icu 后会按设置删除。"
                "打开「保存到手机“下载”文件夹」可在文件管理器中找到这些文件。"
            )
        folder_detail = ft.Text(note, size=13, color=colors["text_muted"])
        folder_trailing: ft.Control | None = None
    else:
        folder_detail = ft.Text(
            config.download_dir, size=13, selectable=True, no_wrap=False
        )
        folder_trailing = ft.IconButton(
            ft.Icons.FOLDER_OPEN_OUTLINED,
            tooltip="打开文件夹",
            icon_color=colors["accent"],
            on_click=lambda _: open_folder(config.download_dir),
        )

    storage_inner_controls: list[ft.Control]
    if is_mobile:
        storage_inner_controls = [save_to_downloads, folder_detail]
    else:
        storage_inner_controls = [
            ft.Row(
                spacing=theme.SPACE_SM,
                vertical_alignment=ft.CrossAxisAlignment.START,
                controls=[
                    ft.Column(
                        expand=True,
                        spacing=2,
                        controls=[
                            ft.Text(
                                "下载文件夹",
                                size=12,
                                weight=ft.FontWeight.W_500,
                                color=colors["text"],
                            ),
                            folder_detail,
                        ],
                    ),
                    *( [folder_trailing] if folder_trailing else [] ),
                ],
            )
        ]

    storage_options = ft.ExpansionTile(
        title=ft.Text("文件存储", weight=ft.FontWeight.W_500),
        subtitle=ft.Text(
            (
                "保存到「下载」或应用私有目录"
                if is_mobile
                else config.download_dir
            ),
            size=12,
            color=colors["text_muted"],
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        ),
        leading=ft.Icon(ft.Icons.FOLDER_OUTLINED, color=colors["accent"]),
        affinity=ft.TileAffinity.LEADING,
        controls=[
            ft.Container(
                padding=ft.Padding(theme.SPACE_MD, 0, theme.SPACE_MD, theme.SPACE_SM),
                content=ft.Column(
                    spacing=theme.SPACE_SM,
                    controls=storage_inner_controls,
                ),
            )
        ],
    )

    igp_credentials = ft.Column(
        spacing=theme.SPACE_SM,
        controls=[igp_region, igp_user, igp_password],
    )
    bryton_credentials = ft.Column(
        spacing=theme.SPACE_SM,
        controls=[bryton_region, bryton_user, bryton_password],
    )
    workout_sync_section = ft.Container(
        visible=config.enable_igpsport or config.enable_bryton,
        content=workout_days_ahead,
    )
    training_note = ft.Text(
        "训练课程上传到 iGPSPORT 云端后，请打开 iGPSPORT 手机 App 同步至码表。",
        size=12,
        color=colors["text_muted"],
        visible=config.enable_igpsport,
    )
    dropbox_section = ft.Container(
        visible=config.enable_igpsport or config.enable_bryton,
        content=dropbox_options,
    )
    profile_sync_section = ft.Container(
        visible=config.enable_igpsport,
        content=profile_sync_options,
    )

    def update_igp_user_label(_: ft.ControlEvent | None = None) -> None:
        igp_user.label = (
            "iGPSPORT 账号（手机号）"
            if igp_region.value == "china"
            else "iGPSPORT 账号（邮箱）"
        )

    def update_source_visibility(_: ft.ControlEvent | None = None) -> None:
        igp_credentials.visible = bool(enable_igpsport.value)
        workout_sync_section.visible = bool(enable_igpsport.value or enable_bryton.value)
        dropbox_section.visible = bool(enable_igpsport.value or enable_bryton.value)
        profile_sync_section.visible = bool(enable_igpsport.value)
        training_note.visible = bool(enable_igpsport.value)
        bryton_credentials.visible = bool(enable_bryton.value)
        page.update()

    enable_igpsport.on_change = update_source_visibility
    enable_bryton.on_change = update_source_visibility
    igp_region.on_change = update_igp_user_label
    update_source_visibility()
    update_igp_user_label()

    async def on_test_connection(_: ft.ControlEvent) -> None:
        user = (igp_user.value or config.igp_user or "").strip()
        igp_pw = igp_password.value or existing_igp_password
        key = api_key.value or existing_api_key
        if not user or not igp_pw or not key:
            page.show_dialog(
                ft.SnackBar(
                    ft.Text(
                        "请先填写 iGPSPORT 账号密码和 Intervals.icu API Key。"
                    )
                )
            )
            return

        test_connection_button.disabled = True
        connection_status.value = "连接状态：正在测试…"
        page.update()

        def _check() -> tuple[Exception | None, Exception | None]:
            try:
                connection_check.check_igpsport_connection(
                    user,
                    igp_pw,
                    igp_region.value or "international",
                )
                igp_error: Exception | None = None
            except Exception as exc:  # noqa: BLE001 — shown in the status text
                igp_error = exc
            try:
                connection_check.check_intervals_connection(key)
                intervals_error: Exception | None = None
            except Exception as exc:  # noqa: BLE001 — shown in the status text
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

    advanced_options = ft.Container(
        content=ft.ExpansionTile(
            title=ft.Text(
                "高级设置",
                size=14,
                weight=ft.FontWeight.W_600,
                color=colors["text"],
            ),
            subtitle=ft.Text(
                "Bryton、Dropbox、账号档案、文件存储和更多同步选项",
                size=11,
                color=colors["text_muted"],
            ),
            leading=ft.Icon(ft.Icons.TUNE, color=colors["accent"]),
            affinity=ft.TileAffinity.LEADING,
            expanded=bool(
                config.enable_bryton
                or config.upload_dropbox
                or existing_dropbox_token
            ),
            controls=[
                ft.Container(
                    padding=ft.Padding(
                        theme.SPACE_MD,
                        0,
                        theme.SPACE_MD,
                        theme.SPACE_MD,
                    ),
                    content=ft.Column(
                        spacing=theme.SPACE_MD,
                        controls=[
                            theme.section_label("Bryton Active（可选）", page),
                            enable_bryton,
                            bryton_credentials,
                            dropbox_section,
                            profile_sync_section,
                            storage_options,
                            theme.section_label("更多活动同步选项", page),
                            activity_type,
                            delete_after_upload,
                            force_resync,
                        ],
                    ),
                )
            ],
        ),
        bgcolor=colors["surface"],
        border=ft.Border.all(1, colors["border"]),
        border_radius=theme.RADIUS_MD,
    )

    async def save(_: ft.ControlEvent) -> None:
        if not enable_igpsport.value and not enable_bryton.value:
            page.show_dialog(
                ft.SnackBar(ft.Text("请至少启用一个活动数据源。"))
            )
            return

        igp_pw = igp_password.value or existing_igp_password
        bryton_pw = bryton_password.value or existing_bryton_password

        if enable_igpsport.value:
            if not igp_user.value.strip():
                page.show_dialog(
                    ft.SnackBar(
                        ft.Text(
                            "启用 iGPSPORT 时必须填写账号（邮箱或手机号）。"
                        )
                    )
                )
                return
            if not igp_pw:
                page.show_dialog(
                    ft.SnackBar(ft.Text("启用 iGPSPORT 时必须填写登录密码。"))
                )
                return

        if enable_bryton.value:
            if not bryton_user.value.strip():
                page.show_dialog(
                    ft.SnackBar(ft.Text("启用 Bryton Active 时必须填写邮箱。"))
                )
                return
            if not bryton_pw:
                page.show_dialog(
                    ft.SnackBar(ft.Text("启用 Bryton Active 时必须填写密码。"))
                )
                return

        config.enable_igpsport = bool(enable_igpsport.value)
        config.enable_bryton = bool(enable_bryton.value)
        config.igp_user = igp_user.value.strip()
        config.igp_region = igp_region.value or "international"
        config.bryton_user = bryton_user.value.strip()
        config.bryton_region = bryton_region.value or "international"
        try:
            config.max_activities = max(1, int(max_activities.value))
        except (TypeError, ValueError):
            config.max_activities = 5
            max_activities.value = "5"
        try:
            config.workout_days_ahead = max(1, int(workout_days_ahead.value))
        except (TypeError, ValueError):
            config.workout_days_ahead = 1
            workout_days_ahead.value = "1"
        config.delete_after_upload = delete_after_upload.value
        config.force_resync = force_resync.value
        config.profile_sync_check_on_launch = bool(profile_sync_check_on_launch.value)
        config.activity_type = activity_type.value or ""
        config.dropbox_folder = dropbox_folder.value.strip() or DEFAULT_DROPBOX_FOLDER
        config.dropbox_date_filenames = bool(dropbox_date_filenames_switch.value)
        config.upload_dropbox = bool(upload_dropbox.value)

        message = "设置已安全保存。"
        if config.upload_dropbox and not dropbox_app_key:
            config.upload_dropbox = False
            upload_dropbox.value = False
            message = "已保存，但此安装包未配置 Dropbox App Key，Dropbox 已禁用。"
        elif config.upload_dropbox and not await store.get(
            secrets_module.DROPBOX_REFRESH_TOKEN
        ):
            config.upload_dropbox = False
            upload_dropbox.value = False
            message = "已保存，但尚未连接 Dropbox，Dropbox 已禁用。"
        if is_mobile:
            want_downloads = bool(save_to_downloads.value)
            if want_downloads and perms is not None:
                status = await perms.request(Permission.MANAGE_EXTERNAL_STORAGE)
                if status != PermissionStatus.GRANTED:
                    want_downloads = False
                    save_to_downloads.value = False
                    message = (
                        "已保存，但未授予存储权限，文件将保存在应用私有目录。"
                    )
            config.save_to_downloads = want_downloads
        config_module.save(config)

        if igp_password.value:
            await store.set(secrets_module.IGP_PASSWORD, igp_password.value)
        if bryton_password.value:
            await store.set(secrets_module.BRYTON_PASSWORD, bryton_password.value)
        if api_key.value:
            await store.set(secrets_module.INTERVALS_API_KEY, api_key.value)
        else:
            await store.delete(secrets_module.INTERVALS_API_KEY)

        if apply_download_location is not None:
            await apply_download_location()

        page.show_dialog(ft.SnackBar(ft.Text(message)))
        await on_saved()
        if on_profile_sync_check is not None and config.enable_igpsport:
            await on_profile_sync_check()

    save_button = ft.FilledButton(
        content=ft.Row(
            tight=True,
            alignment=ft.MainAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.SAVE_OUTLINED, size=20),
                ft.Text("保存设置", font_family=f"{theme.FONT_BODY}Medium"),
            ],
        ),
        on_click=save,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_SM),
            padding=ft.Padding(theme.SPACE_XL, theme.SPACE_MD, theme.SPACE_XL, theme.SPACE_MD),
        ),
    )

    return ft.Column(
        spacing=theme.SPACE_LG,
        controls=[
            ft.Column(
                spacing=theme.SPACE_SM,
                controls=[
                    theme.display_text("设置", size=26, color=colors["text"]),
                    theme.muted_text(
                        "账号密码和 API Key 保存在系统安全凭据库中，"
                        "不会写入明文配置文件。",
                        page,
                    ),
                ],
            ),
            theme.settings_section(
                page,
                "账号与连接",
                enable_igpsport,
                igp_credentials,
                api_key,
                connection_status,
                ft.Row(spacing=0, controls=[test_connection_button]),
                subtitle="填写 iGPSPORT 与 Intervals.icu 的登录信息。",
            ),
            theme.settings_section(
                page,
                "活动同步设置",
                max_activities,
                subtitle="设置每次同步的最近活动范围。",
            ),
            theme.settings_section(
                page,
                "训练课程同步设置",
                workout_sync_section,
                training_note,
                subtitle="推送 intervals.icu 中未来几天的计划训练课程。",
            ),
            advanced_options,
            save_button,
            ft.Container(height=theme.SPACE_MD),
        ],
    )
