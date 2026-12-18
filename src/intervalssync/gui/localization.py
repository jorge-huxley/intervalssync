"""Chinese display translations for core progress and error text.

The sync cores are shared with the CLI and intentionally keep their existing
English diagnostics. The GUI translates the messages it displays, preserving
all identifiers, counts, and detail text.
"""

from __future__ import annotations

import re

_PROGRESS_TRANSLATIONS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^Logging in to iGPSPORT…$"), "正在登录 iGPSPORT…"),
    (re.compile(r"^Logging in to Bryton Active…$"), "正在登录 Bryton Active…"),
    (re.compile(r"^Logged in\.$"), "登录成功。"),
    (re.compile(r"^Found (\d+) activities\.$"), r"找到 \1 条活动。"),
    (
        re.compile(r"^(\d+) activities already on intervals\.icu in (.+)\.$"),
        r"intervals.icu 上已有 \1 条活动（\2）。",
    ),
    (re.compile(r"^(\d+) activities already in Dropbox\.$"), r"Dropbox 中已有 \1 个活动文件。"),
    (
        re.compile(r"^⚠ Could not check Dropbox \(will process all\): (.*)$"),
        r"⚠ 无法检查 Dropbox（将处理全部活动）：\1",
    ),
    (
        re.compile(r"^⚠ Could not check intervals\.icu \(will process all\): (.*)$"),
        r"⚠ 无法检查 intervals.icu（将处理全部活动）：\1",
    ),
    (
        re.compile(r"^↷ Skipping (.+) — already on intervals\.icu\.$"),
        r"↷ 跳过 \1 — 已在 intervals.icu 上。",
    ),
    (
        re.compile(r"^↷ Skipping (.+) — already in Dropbox\.$"),
        r"↷ 跳过 \1 — 已在 Dropbox 中。",
    ),
    (
        re.compile(r"^⚠ Could not resolve FIT URL for (.+); skipping\.$"),
        r"⚠ 无法获取 \1 的 FIT 下载地址，已跳过。",
    ),
    (re.compile(r"^FIT URL for (.+): (.+)$"), r"\1 的 FIT 下载地址：\2"),
    (re.compile(r"^Downloading (.+)…$"), r"正在下载 \1…"),
    (re.compile(r"^✓ Uploaded (.+?): (.*)$"), r"✓ 已上传 \1：\2"),
    (re.compile(r"^↔ Linked (.+?): (.*)$"), r"↔ 已关联 \1：\2"),
    (re.compile(r"^↻ Set (.+?) → (.*)$"), r"↻ 已将 \1 的活动类型设为 \2"),
    (
        re.compile(r"^⚠ Could not set activity type for (.+)\.$"),
        r"⚠ 无法设置 \1 的活动类型。",
    ),
    (re.compile(r"^⚠ Could not download FIT for (.+): (.*)$"), r"⚠ 无法下载 \1 的 FIT 文件：\2"),
    (re.compile(r"^✗ Failed to upload (.+)\.$"), r"✗ 上传 \1 失败。"),
    (re.compile(r"^Uploading (.+) to Dropbox…$"), r"正在上传 \1 到 Dropbox…"),
    (
        re.compile(r"^⚠ Dropbox upload failed for (.+): (.*)$"),
        r"⚠ \1 上传到 Dropbox 失败：\2",
    ),
    (re.compile(r"^✓ Uploaded (.+) to Dropbox$"), r"✓ 已将 \1 上传到 Dropbox"),
    (re.compile(r"^  Removed local file (.+)$"), r"  已删除本地文件 \1"),
    (
        re.compile(r"^Found (\d+) custom workouts on iGPSPORT\.$"),
        r"iGPSPORT 上找到 \1 个自定义训练课程。",
    ),
    (
        re.compile(r"^Found (\d+) custom workouts on Bryton\.$"),
        r"Bryton 上找到 \1 个自定义训练课程。",
    ),
    (
        re.compile(r"^Fetching planned workouts from intervals\.icu…$"),
        "正在从 intervals.icu 获取计划训练课程…",
    ),
    (re.compile(r"^Found (\d+) planned workouts\.$"), r"找到 \1 个计划训练课程。"),
    (
        re.compile(
            r"^↷ Skipping (.+) — unsupported type (.+) \(cycling only in v1\)\.$"
        ),
        r"↷ 跳过 \1 — 不支持的类型 \2（当前仅支持骑行）。",
    ),
    (
        re.compile(r"^↷ Skipping (.+) — already on iGPSPORT\.$"),
        r"↷ 跳过 \1 — 已在 iGPSPORT 上。",
    ),
    (
        re.compile(r"^↷ Skipping (.+) — already on Bryton\.$"),
        r"↷ 跳过 \1 — 已在 Bryton 上。",
    ),
    (
        re.compile(
            r"^⚠ Skipping (.+) — no structured steps "
            r"\(open the workout in intervals\.icu first\)\.$"
        ),
        r"⚠ 跳过 \1 — 没有结构化步骤（请先在 intervals.icu 中打开该训练课程）。",
    ),
    (re.compile(r"^Uploading (.+)…$"), r"正在上传 \1…"),
    (
        re.compile(r"^✓ Uploaded (.+) \(workoutId (\d+)\)$"),
        r"✓ 已上传 \1（workoutId \2）",
    ),
    (re.compile(r"^✓ Uploaded (.+) \((.+)\.fit\)$"), r"✓ 已上传 \1（\2.fit）"),
)

_ERROR_TRANSLATIONS: tuple[tuple[str, str], ...] = (
    ("iGPSPORT login failed: ", "iGPSPORT 登录失败："),
    ("iGPSPORT login returned an unexpected response", "iGPSPORT 登录返回了异常响应"),
    ("Check your email and password (international accounts use your email).", "请检查邮箱和密码（国际区账号使用邮箱登录）。"),
    (
        "If your account is registered on app.igpsport.cn, set region to China in Settings.",
        "如果账号注册于 app.igpsport.cn，请在设置中将区服改为「中国区」。",
    ),
    ("Could not check intervals.icu activities: ", "无法检查 intervals.icu 活动："),
    ("Could not verify intervals.icu activity", "无法验证 intervals.icu 活动"),
    ("Could not fetch intervals.icu workouts: ", "无法获取 intervals.icu 训练课程："),
    ("Could not fetch intervals.icu sport settings: ", "无法获取 intervals.icu 运动设置："),
    ("Could not fetch intervals.icu athlete weight: ", "无法获取 intervals.icu 体重信息："),
    ("intervals.icu API key is required for upload.", "上传到 intervals.icu 需要 API Key。"),
    ("Dropbox app key is required for Dropbox upload.", "上传到 Dropbox 需要 Dropbox App Key。"),
    ("Connect Dropbox in Settings before syncing.", "请先在设置中连接 Dropbox。"),
    ("intervals.icu sport settings missing FTP", "intervals.icu 运动设置缺少 FTP"),
    ("intervals.icu sport settings missing max HR", "intervals.icu 运动设置缺少最大心率"),
    ("Unexpected error:", "意外错误："),
)


def localize_sync_message(message: str) -> str:
    """Translate a core progress line, leaving unknown diagnostics intact."""
    for pattern, replacement in _PROGRESS_TRANSLATIONS:
        if pattern.fullmatch(message):
            return pattern.sub(replacement, message)
    return message


def localize_error_message(message: str) -> str:
    """Translate common error phrases while preserving technical detail."""
    text = message
    for english, chinese in _ERROR_TRANSLATIONS:
        text = text.replace(english, chinese)
    return text
