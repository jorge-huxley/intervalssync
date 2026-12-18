"""Tests for the GUI's Chinese display translations."""

from __future__ import annotations

from intervalssync.gui.localization import (
    localize_error_message,
    localize_sync_message,
)


def test_progress_messages_are_translated():
    assert localize_sync_message("Logging in to iGPSPORT…") == "正在登录 iGPSPORT…"
    assert localize_sync_message("Found 3 activities.") == "找到 3 条活动。"
    assert (
        localize_sync_message("✓ Uploaded 123: Morning Ride")
        == "✓ 已上传 123：Morning Ride"
    )
    assert (
        localize_sync_message("↷ Skipping 123 — already on intervals.icu.")
        == "↷ 跳过 123 — 已在 intervals.icu 上。"
    )
    assert (
        localize_sync_message("Found 2 planned workouts.")
        == "找到 2 个计划训练课程。"
    )
    assert (
        localize_sync_message("✓ Uploaded Sweet Spot (workoutId 42)")
        == "✓ 已上传 Sweet Spot（workoutId 42）"
    )
    assert localize_sync_message("some future diagnostic") == "some future diagnostic"


def test_common_error_phrases_are_translated():
    translated = localize_error_message(
        "iGPSPORT login failed: Password error. "
        "Check your email and password (international accounts use your email)."
    )
    assert translated.startswith("iGPSPORT 登录失败：")
    assert "请检查邮箱和密码（国际区账号使用邮箱登录）。" in translated
    assert (
        localize_error_message("Could not check intervals.icu activities: timeout")
        == "无法检查 intervals.icu 活动：timeout"
    )
