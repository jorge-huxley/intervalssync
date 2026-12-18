"""累计同步统计、里程碑庆祝与支持开发界面。"""

from __future__ import annotations

import asyncio
import math
import os
import random
from dataclasses import dataclass

import flet as ft

from . import config as config_module
from . import theme

KOFI_URL = "https://ko-fi.com/jorge_huxley"

MILESTONES = [5, 25, 50, 100, 250, 500, 1000]

_MILESTONE_TITLES: dict[int, str] = {
    5: "副将达成！",
    25: "25 次同步达成！",
    50: "50 次同步达成！",
    100: "100 次同步达成！",
    250: "250 次同步达成！",
    500: "500 次同步达成！",
    1000: "传奇达成！",
}

_MILESTONE_MESSAGES: dict[int, str] = {
    5: "已有 5 次同步自动完成，训练记录整理起来轻松多了。",
    25: "25 次同步顺利完成，已经形成稳定节奏。",
    50: "50 次同步完成，省下了大量重复点击。",
    100: "100 次同步完成，每次骑行都放到了正确的位置。",
    250: "250 次同步，数据流转像刚保养过的传动系统一样顺畅。",
    500: "500 次同步，坚持本身就是一种热爱。",
    1000: "1000 次同步，正式达成传奇。",
}

_KOFI_LINE = (
    "iGPSPORT 同步助手免费维护。"
    "如果它节省了你的时间，欢迎请开发者喝杯咖啡。"
)

_CONFETTI_COLORS = (
    theme.ACCENT,
    theme.ACCENT_LIGHT,
    "#F2C94C",
    "#27AE60",
    "#2D9CDB",
    "#BB6BD9",
)

_CELEBRATION_WIDTH = 320
_CELEBRATION_HEIGHT = 340


@dataclass
class StatsCardRefs:
    number: ft.Ref[ft.Text]
    rank: ft.Ref[ft.Text]
    breakdown: ft.Ref[ft.Text]
    target: ft.Ref[ft.Text]
    remaining: ft.Ref[ft.Text]
    progress_bar: ft.Ref[ft.ProgressBar]


def total_uploads(config: config_module.AppConfig) -> int:
    return config_module.total_uploads(config)


def rank_for(total: int) -> str:
    if total <= 0:
        return "新手"
    if total < 5:
        return "热身"
    if total < 10:
        return "副将"
    if total < 25:
        return "突围"
    if total < 50:
        return "爬坡手"
    if total < 100:
        return "冲刺手"
    if total < 250:
        return "百公里骑手"
    return "环赛老手"


def next_milestone(total: int) -> int | None:
    for milestone in MILESTONES:
        if total < milestone:
            return milestone
    return None


def _previous_milestone(total: int) -> int:
    previous = 0
    for milestone in MILESTONES:
        if total >= milestone:
            previous = milestone
        else:
            break
    return previous


def progress_fraction(total: int) -> float:
    nxt = next_milestone(total)
    if nxt is None:
        return 1.0
    prev = _previous_milestone(total)
    span = nxt - prev
    if span <= 0:
        return 0.0
    return (total - prev) / span


def milestone_title(milestone: int) -> str:
    return _MILESTONE_TITLES.get(milestone, f"{milestone} 次同步！")


def milestone_message(milestone: int) -> str:
    return _MILESTONE_MESSAGES.get(
        milestone,
        f"已完成 {milestone} 次同步，感谢你持续整理训练数据。",
    )


def _newly_crossed_milestone(old_total: int, new_total: int) -> int | None:
    crossed: int | None = None
    for milestone in MILESTONES:
        if old_total < milestone <= new_total:
            crossed = milestone
    return crossed


def record_uploads(
    config: config_module.AppConfig,
    *,
    activities: int = 0,
    workouts: int = 0,
) -> int | None:
    if activities <= 0 and workouts <= 0:
        return None

    old_total = total_uploads(config)
    config.lifetime_activities_uploaded += activities
    config.lifetime_workouts_uploaded += workouts
    new_total = total_uploads(config)

    milestone = _newly_crossed_milestone(old_total, new_total)
    if milestone is not None and milestone not in config.celebrated_milestones:
        config.celebrated_milestones.append(milestone)
        config_module.save(config)
        return milestone

    config_module.save(config)
    return None


def _breakdown_text(config: config_module.AppConfig) -> str:
    activities = config.lifetime_activities_uploaded
    workouts = config.lifetime_workouts_uploaded
    return f"活动 {activities} · 训练课程 {workouts}"


def _target_text(total: int) -> str:
    nxt = next_milestone(total)
    if nxt is None:
        return "已达成全部里程碑"
    return f"下一个里程碑 · {nxt}"


def _remaining_text(total: int) -> str:
    nxt = next_milestone(total)
    if nxt is None:
        return "传奇"
    remaining = nxt - total
    return f"还差 {remaining} 次同步"


def update_stats_display(
    page: ft.Page,
    config: config_module.AppConfig,
    refs: StatsCardRefs,
) -> None:
    total = total_uploads(config)
    if refs.number.current:
        refs.number.current.value = str(total)
    if refs.rank.current:
        refs.rank.current.value = rank_for(total).upper()
    if refs.breakdown.current:
        refs.breakdown.current.value = _breakdown_text(config)
    if refs.target.current:
        refs.target.current.value = _target_text(total)
    if refs.remaining.current:
        refs.remaining.current.value = _remaining_text(total)
    if refs.progress_bar.current:
        refs.progress_bar.current.value = progress_fraction(total)
    page.update()


def build_stats_card(
    page: ft.Page,
    config: config_module.AppConfig,
    refs: StatsCardRefs,
) -> ft.Container:
    colors = theme.palette(page)
    total = total_uploads(config)

    # Hero: a bike-computer-style metric readout — big number, tiny eyebrow.
    number = ft.Text(
        str(total),
        ref=refs.number,
        size=46,
        color=colors["accent"],
        weight=ft.FontWeight.BOLD,
        font_family=theme.FONT_DISPLAY,
    )
    eyebrow = ft.Text(
        "累计同步次数",
        size=10,
        weight=ft.FontWeight.W_700,
        color=colors["text_muted"],
        style=ft.TextStyle(letter_spacing=1.6),
    )
    hero = ft.Column(spacing=0, tight=True, controls=[number, eyebrow])

    rank_chip = ft.Container(
        content=ft.Text(
            rank_for(total).upper(),
            ref=refs.rank,
            size=11,
            weight=ft.FontWeight.W_700,
            color=colors["accent"],
            style=ft.TextStyle(letter_spacing=0.8),
        ),
        padding=ft.Padding(theme.SPACE_SM, 5, theme.SPACE_SM, 5),
        bgcolor=colors["accent_soft"],
        border_radius=999,
    )
    breakdown = ft.Text(
        _breakdown_text(config),
        ref=refs.breakdown,
        size=11,
        color=colors["text_muted"],
        text_align=ft.TextAlign.RIGHT,
    )
    meta = ft.Column(
        spacing=theme.SPACE_XS,
        horizontal_alignment=ft.CrossAxisAlignment.END,
        controls=[rank_chip, breakdown],
    )

    top_row = ft.Row(
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.START,
        controls=[hero, meta],
    )

    target = ft.Text(
        _target_text(total),
        ref=refs.target,
        size=11,
        weight=ft.FontWeight.W_600,
        color=colors["text_muted"],
        font_family=f"{theme.FONT_BODY}Medium",
    )
    remaining = ft.Text(
        _remaining_text(total),
        ref=refs.remaining,
        size=11,
        color=colors["text_muted"],
    )
    progress_header = ft.Row(
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        controls=[target, remaining],
    )
    progress_bar = ft.ProgressBar(
        ref=refs.progress_bar,
        value=progress_fraction(total),
        color=colors["accent"],
        bgcolor=colors["surface_alt"],
        bar_height=6,
        border_radius=3,
    )
    progress = ft.Column(
        spacing=theme.SPACE_XS,
        controls=[progress_header, progress_bar],
    )

    return ft.Container(
        content=ft.Column(
            spacing=theme.SPACE_MD,
            controls=[
                top_row,
                progress,
                ft.TextButton(
                    "节省了时间？请我喝杯咖啡",
                    url=KOFI_URL,
                    style=ft.ButtonStyle(
                        color=colors["text_muted"],
                        padding=ft.Padding(0, 0, 0, 0),
                    ),
                ),
            ],
        ),
        padding=theme.SPACE_LG,
        bgcolor=colors["surface"],
        border=ft.Border.all(1, colors["border"]),
        border_radius=theme.RADIUS_MD,
    )


async def show_kofi_dialog(page: ft.Page) -> None:
    colors = theme.palette(page)

    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_MD),
            title=theme.display_text("支持开发", size=22),
            content=ft.Text(
                "如果 iGPSPORT 同步助手节省了你的时间，欢迎在 Ko-fi 上支持开发。"
                "赞助会用于修复问题、发布新版本和开发新功能。",
                size=13,
                color=colors["text_muted"],
            ),
            actions=[
                ft.TextButton("暂不支持", on_click=lambda _: page.pop_dialog()),
                ft.TextButton("在 Ko-fi 上支持", url=KOFI_URL),
            ],
        )
    )
    page.update()


def kofi_header_button(page: ft.Page) -> ft.IconButton:
    colors = theme.palette(page)

    async def on_click(_: ft.ControlEvent) -> None:
        await show_kofi_dialog(page)

    return ft.IconButton(
        icon=ft.Icons.LOCAL_CAFE_OUTLINED,
        tooltip="在 Ko-fi 上支持开发",
        icon_color=colors["text_muted"],
        on_click=on_click,
    )


def _build_confetti() -> list[ft.Container]:
    """Small colored squares/circles that start near the top of the card."""
    particles: list[ft.Container] = []
    for _ in range(30):
        size = random.randint(6, 12)
        start_left = random.uniform(0, _CELEBRATION_WIDTH)
        duration = random.randint(950, 1500)
        particle = ft.Container(
            width=size,
            height=size,
            bgcolor=random.choice(_CONFETTI_COLORS),
            border_radius=size / 2 if random.random() > 0.5 else 2,
            left=start_left,
            top=random.uniform(-24, 8),
            opacity=1.0,
            rotate=ft.Rotate(0, alignment=ft.Alignment.CENTER),
            ignore_interactions=True,
            animate_position=ft.Animation(
                duration=ft.Duration(milliseconds=duration),
                curve=ft.AnimationCurve.EASE_IN,
            ),
            animate_opacity=ft.Animation(
                duration=ft.Duration(milliseconds=duration),
                curve=ft.AnimationCurve.EASE_IN,
            ),
            animate_rotation=ft.Animation(
                duration=ft.Duration(milliseconds=duration),
                curve=ft.AnimationCurve.LINEAR,
            ),
        )
        particle.data = {
            "left": start_left + random.uniform(-50, 50),
            "top": _CELEBRATION_HEIGHT + random.uniform(0, 60),
            "angle": random.uniform(-math.pi * 3, math.pi * 3),
        }
        particles.append(particle)
    return particles


async def _play_celebration(
    page: ft.Page,
    number_ref: ft.Ref[ft.Container],
    particles: list[ft.Container],
) -> None:
    await asyncio.sleep(0.05)
    if number_ref.current is not None:
        number_ref.current.scale = 1.0
        number_ref.current.opacity = 1.0
    for particle in particles:
        target = particle.data
        particle.left = target["left"]
        particle.top = target["top"]
        particle.opacity = 0.0
        particle.rotate = ft.Rotate(target["angle"], alignment=ft.Alignment.CENTER)
    try:
        page.update()
    except Exception:
        pass


async def show_milestone_dialog(page: ft.Page, milestone: int) -> None:
    colors = theme.palette(page)
    title = milestone_title(milestone)
    message = milestone_message(milestone)

    number_ref: ft.Ref[ft.Container] = ft.Ref()
    big_number = ft.Container(
        ref=number_ref,
        content=theme.display_text(
            str(milestone),
            size=76,
            color=colors["accent"],
            weight=ft.FontWeight.BOLD,
        ),
        alignment=ft.Alignment.CENTER,
        opacity=0.0,
        scale=0.5,
        animate_scale=ft.Animation(
            duration=ft.Duration(milliseconds=520),
            curve=ft.AnimationCurve.EASE_OUT_BACK,
        ),
        animate_opacity=ft.Animation(
            duration=ft.Duration(milliseconds=360),
            curve=ft.AnimationCurve.EASE_OUT,
        ),
    )

    content_column = ft.Column(
        tight=True,
        spacing=theme.SPACE_XS,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            big_number,
            ft.Text(
                "次同步完成",
                size=11,
                weight=ft.FontWeight.W_600,
                color=colors["text_muted"],
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Container(height=theme.SPACE_SM),
            theme.display_text(title, size=24, color=colors["text"]),
            ft.Container(height=2),
            ft.Text(
                message,
                size=13,
                color=colors["text_muted"],
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Container(height=theme.SPACE_MD),
            ft.Text(
                _KOFI_LINE,
                size=12,
                color=colors["text_muted"],
                text_align=ft.TextAlign.CENTER,
            ),
        ],
    )

    particles = _build_confetti()
    content = ft.Container(
        width=_CELEBRATION_WIDTH,
        height=_CELEBRATION_HEIGHT,
        content=ft.Stack(
            controls=[
                ft.Container(
                    width=_CELEBRATION_WIDTH,
                    height=_CELEBRATION_HEIGHT,
                    alignment=ft.Alignment.CENTER,
                    content=content_column,
                ),
                *particles,
            ],
        ),
    )

    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            shape=ft.RoundedRectangleBorder(radius=theme.RADIUS_MD),
            content=content,
            actions=[
                ft.TextButton("请我喝杯咖啡", url=KOFI_URL),
                ft.FilledButton(
                    "继续骑行",
                    on_click=lambda _: page.pop_dialog(),
                ),
            ],
        )
    )
    page.update()

    page.run_task(_play_celebration, page, number_ref, particles)


# --- Dev-only milestone testing (INTERVALSSYNC_DEV_GAMIFICATION=1) ---


def dev_mode_enabled() -> bool:
    return os.environ.get("INTERVALSSYNC_DEV_GAMIFICATION", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }


def dev_reset_stats(config: config_module.AppConfig) -> None:
    config.lifetime_activities_uploaded = 0
    config.lifetime_workouts_uploaded = 0
    config.celebrated_milestones = []
    config.stats_seeded = True
    config_module.save(config)


def dev_set_total(config: config_module.AppConfig, total: int) -> None:
    total = max(0, total)
    config.lifetime_activities_uploaded = total
    config.lifetime_workouts_uploaded = 0
    config.celebrated_milestones = [milestone for milestone in MILESTONES if milestone <= total]
    config.stats_seeded = True
    config_module.save(config)


def dev_bump_and_maybe_celebrate(
    page: ft.Page,
    config: config_module.AppConfig,
    stats_refs: StatsCardRefs,
    *,
    activities: int = 0,
    workouts: int = 0,
) -> None:
    milestone = record_uploads(config, activities=activities, workouts=workouts)
    update_stats_display(page, config, stats_refs)
    if milestone is None:
        page.update()
        return

    async def _celebrate() -> None:
        await show_milestone_dialog(page, milestone)

    page.run_task(_celebrate)


def build_dev_milestone_panel(
    page: ft.Page,
    config: config_module.AppConfig,
    stats_refs: StatsCardRefs,
) -> ft.Container:
    colors = theme.palette(page)
    total_field = ft.TextField(
        label="累计同步次数",
        value=str(total_uploads(config)),
        keyboard_type=ft.KeyboardType.NUMBER,
        width=140,
        dense=True,
    )

    def _refresh_total_field() -> None:
        total_field.value = str(total_uploads(config))

    def on_reset(_: ft.ControlEvent) -> None:
        dev_reset_stats(config)
        update_stats_display(page, config, stats_refs)
        _refresh_total_field()
        page.update()

    def on_bump(activities: int = 0, workouts: int = 0):
        def handler(_: ft.ControlEvent) -> None:
            dev_bump_and_maybe_celebrate(
                page,
                config,
                stats_refs,
                activities=activities,
                workouts=workouts,
            )
            _refresh_total_field()
            page.update()

        return handler

    def on_apply_total(_: ft.ControlEvent) -> None:
        try:
            total = int((total_field.value or "0").strip())
        except ValueError:
            return
        dev_set_total(config, total)
        update_stats_display(page, config, stats_refs)
        _refresh_total_field()
        page.update()

    def on_preview(milestone: int):
        async def handler(_: ft.ControlEvent) -> None:
            await show_milestone_dialog(page, milestone)

        return handler

    preview_buttons = [
        ft.TextButton(str(milestone), on_click=on_preview(milestone))
        for milestone in MILESTONES
    ]

    return ft.Container(
        content=ft.Column(
            spacing=theme.SPACE_SM,
            controls=[
                ft.Text(
                    "开发模式：里程碑测试（INTERVALSSYNC_DEV_GAMIFICATION=1）",
                    size=11,
                    weight=ft.FontWeight.W_600,
                    color=ft.Colors.ORANGE_400,
                ),
                ft.Row(
                    wrap=True,
                    spacing=theme.SPACE_SM,
                    controls=[
                        ft.OutlinedButton("+1 条活动", on_click=on_bump(activities=1)),
                        ft.OutlinedButton("+1 个训练课程", on_click=on_bump(workouts=1)),
                        ft.OutlinedButton("+5 次同步", on_click=on_bump(activities=5)),
                        ft.OutlinedButton("重置统计", on_click=on_reset),
                    ],
                ),
                ft.Row(
                    spacing=theme.SPACE_SM,
                    controls=[
                        total_field,
                        ft.OutlinedButton("设置总数", on_click=on_apply_total),
                    ],
                ),
                ft.Row(
                    wrap=True,
                    spacing=0,
                    controls=[
                        ft.Text("预览弹窗：", size=11, color=colors["text_muted"]),
                        *preview_buttons,
                    ],
                ),
            ],
        ),
        padding=theme.SPACE_MD,
        bgcolor=colors["surface_alt"],
        border=ft.Border.all(1, ft.Colors.ORANGE_400),
        border_radius=theme.RADIUS_SM,
    )
