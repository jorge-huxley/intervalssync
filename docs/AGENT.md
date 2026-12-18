# 命令行 / Agent 同步

`intervalssync` 是无界面 CLI，用于在 **iGPSPORT** 与 **intervals.icu** 之间同步活动、推送计划训练课程。只支持这两个平台。

## 环境

- 已安装 [uv](https://docs.astral.sh/uv/)
- Python 3.13（项目 `.python-version`）

从仓库运行：

```bash
uv sync
```

## 凭据

用户需要在 `.env` 文件中写入凭据，不要把密码或 API Key 放进命令行参数、日志或提交。

```bash
echo 'INTERVALSSYNC_IGPSPORT_USER=you@example.com' >> .env
echo 'INTERVALSSYNC_IGPSPORT_PASSWORD=your-password' >> .env
echo 'INTERVALSSYNC_INTERVALS_API_KEY=your-intervals-api-key' >> .env
chmod 600 .env
```

中国区账号使用手机号，并设置区服：

```bash
echo 'INTERVALSSYNC_IGPSPORT_REGION=china' >> .env
```

默认使用 `~/.hermes/.env`，也可以通过 `--env-file PATH` 指定。intervals.icu API Key 位于 intervals.icu 的 Settings → Developer。

先检查凭据（不访问网络）：

```bash
uv run intervalssync check --env-file .env
uv run intervalssync check --env-file .env --json
```

## 活动同步

```bash
uv run intervalssync sync --env-file .env
uv run intervalssync sync --env-file .env --json
```

- 进度输出到 **stderr**。
- JSON 结果输出到 **stdout**。
- 退出码：`0` 成功；`1` 同步失败；`2` 凭据缺失或无效。

成功示例：

```json
{
  "ok": true,
  "source": "igpsport",
  "listed": 5,
  "uploaded": 2,
  "skipped": 3,
  "failed": 0,
  "downloaded": 2,
  "activities": [
    {"ride_id": 123, "title": "Morning ride", "start_time": "2026-06-15 08:00:00"}
  ]
}
```

### 可用参数

| 参数 | 作用 |
|------|------|
| `--env-file PATH` | 指定 `.env` 文件 |
| `--json` | 在 stdout 输出 JSON |
| `--max-activities N` | 处理的最近活动数量 |
| `--force-resync` | 即使已存在于 intervals.icu 也重新上传 |
| `--activity-type TYPE` | 上传后在 intervals.icu 设置的活动类型 |
| `--download-dir PATH` | FIT 临时目录 |
| `--keep-files` | 上传后保留 FIT 文件 |

## 推送训练课程

```bash
uv run intervalssync upload-workouts --env-file .env
uv run intervalssync upload-workouts --env-file .env --json
```

- 读取 intervals.icu 日历中的计划训练课程并上传到 iGPSPORT 自定义课程。
- 支持 `--workout-days-ahead N` 和 `--force-resync`。
- 同样使用 `0`、`1`、`2` 退出码。
- 训练课程上传到 iGPSPORT 云端后，还需要在 **iGPSPORT 手机 App** 中同步到码表；CLI 不会直接写入码表。

成功 JSON 示例：

```json
{
  "ok": true,
  "source": "igpsport",
  "listed": 2,
  "uploaded": 1,
  "skipped": 1,
  "failed": 0,
  "no_steps": 0
}
```

## CLI 配置

非敏感默认值保存在 `intervalssync-cli` 的 `config.json` 中（由 `platformdirs` 决定位置）。账号密码和 API Key 只从环境变量文件读取，不写入该配置。

## 核心行为

- 活动同步顺序：iGPSPORT 登录 → 活动列表 → FIT 地址 → 下载 → 上传到 intervals.icu。
- 外部标识：`igpsport_{ride_id}`，用于重复活动检测与关联。
- 已存在于 intervals.icu 的活动默认跳过；`--force-resync` 可强制重传。
- 活动同步失败不会破坏已有活动映射；已成功确认的映射会在处理过程中保存。
- 训练课程上传只使用 iGPSPORT 自定义课程接口。
- 上传到 intervals.icu 的 FIT 文件、intervals.icu API 和 iGPSPORT API 细节由 `igpsport/core.py`、`igpsport/workout.py` 和 `intervals_icu.py` 实现。
