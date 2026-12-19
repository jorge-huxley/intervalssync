<p align="center">
  <img src="assets/icon.png" width="120" alt="iGPSPORT同步助手图标">
</p>

<h1 align="center">iGPSPORT同步助手</h1>

<p align="center">
  <strong>iGPSPORT ↔ Intervals.icu 双向同步助手</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT 许可证" /></a>
</p>

登录一次，点击一次，即可在 iGPSPORT 与 intervals.icu 之间同步骑行活动和计划训练课程。本项目基于 Python 与 [Flet](https://flet.dev) 构建，界面保持极简，只服务于 iGPSPORT 和 intervals.icu。

## 功能

- **一键双向同步**：先同步 iGPSPORT 活动到 intervals.icu，再推送 intervals.icu 计划训练到 iGPSPORT。
- **单项操作**：也可以只同步骑行活动，或只推送训练课程。
- **不重复上传**：自动检测 intervals.icu 上已有的活动，并保留活动关联与训练课程映射。
- **安全保存凭据**：账号密码和 API Key 保存在系统安全凭据库中，不写入配置文件或日志。
- **实时进度与结果**：显示当前阶段、同步进度、成功/失败/跳过数量与最近同步时间。
- **可收起日志**：默认展开，最新日志优先，支持内部滚动和手动收起，保留真实错误信息。
- **新版界面**：底部固定 Dock（同步/设置）、品牌橙色主操作、浅色/深色自动跟随系统。
- **全新品牌图标**：采用 iGPSPORT 官方 app 橙色 `#FF4F23` 的橙底白色循环箭头，带 Android 自适应图标和 Android 13 单色层。
- **Android 极简界面**：手机首屏即可完成主要操作，设置页只保留必要配置。
- **中国区/国际区**：支持在设置中切换 iGPSPORT 区服。
- **命令行工具**：提供无界面的活动同步、训练课程推送和凭据检查命令。

> 训练课程上传到 iGPSPORT 云端后，还需要打开 **iGPSPORT 手机 App** 同步到码表。本应用不会直接写入码表。

## Android 安装

1. 在 GitHub Actions 的 **Build Android APK** 工作流中下载构建产物，或从 [Releases](https://github.com/lihui2110/intervalssync/releases) 下载 APK。
2. 在手机上打开 APK，并按系统提示允许“安装未知应用”。
3. 首次启动后进入“设置”，填写：
   - iGPSPORT 账号、密码和区服；
   - intervals.icu API Key：登录 intervals.icu，在“设置 → Developer”中获取。
4. 点击“测试连接”确认配置，再点击“保存设置”。
5. 回到“同步”页，点击“一键双向同步”。

APK 文件名为 `iGPSPORT同步助手.apk`，Android 包名为 `app.intervalssync.igpsport`。

> **重要**：`app.intervalssync.igpsport` 是新的 Android 包名，会作为独立应用安装，不会覆盖旧包 `com.lihui2110.intervalssync`，也不会删除旧应用数据。新应用需要重新填写账号、密码和 API Key。如果你需要保留旧应用中的配置，请先确认旧应用和本机数据仍然可用，再安装新应用；本应用不会清除旧应用数据。

## 版本

当前版本：`1.1.0`

- 应用显示名称：`iGPSPORT同步助手`
- Android 包名：`app.intervalssync.igpsport`
- APK 文件名：`iGPSPORT同步助手.apk`

## 命令行与自动化

无图形界面的 `intervalssync` 命令行工具支持 iGPSPORT 活动同步、训练课程推送和凭据检查，详见 [docs/AGENT.md](docs/AGENT.md)。

```bash
uv run intervalssync --version
uv run intervalssync check --env-file .env
uv run intervalssync sync --env-file .env --json
uv run intervalssync upload-workouts --env-file .env --json
```

## 从源码运行

需要先安装 [uv](https://docs.astral.sh/uv/) 和 Python 3.13。

```bash
uv sync
uv run intervalssync-gui
```

命令行凭据写在 `.env` 中，格式参考 [`.env.example`](.env.example)。图形界面不使用 `.env`，而是在设置页中填写凭据并由系统安全凭据库保存。

```bash
uv run intervalssync sync --env-file .env
uv run intervalssync upload-workouts --env-file .env --json
uv run pytest
```

## Android 构建

GitHub Actions 工作流 [`.github/workflows/build-android-apk.yml`](.github/workflows/build-android-apk.yml) 使用官方 [Flet Build Action](https://github.com/flet-dev/flet-build-action) 在 `ubuntu-latest` 上构建 APK，并检查：

- APK 真实文件名为 `iGPSPORT同步助手.apk`
- Android 包名为 `app.intervalssync.igpsport`
- 应用显示名称为 `iGPSPORT同步助手`
- 版本号为 `1.1.0`
- 仅包含 `arm64-v8a` 原生库，并使用 Legacy Packaging（`.so` 压缩）
- 不包含 `.venv`、`.git`、`.github`、`tests`、`docs` 等构建垃圾
- 包含橙色循环箭头品牌图标、Android 自适应图标和 Android 13 单色层
- 不包含不必要的存储权限

工作流可通过 `workflow_dispatch` 手动触发，也会在推送到 `feature/new-ui-rebrand` 分支时自动运行。APK 及官方 Flet 归档会作为 `intervalssync-android-apk` Artifact 上传；该分支还会发布一个独立的 GitHub 预发布版本，包含版本化 APK 和 SHA256 校验文件，不覆盖已有正式版或 APK 体积实验版本。

## 许可证

本项目采用 [MIT License](LICENSE)。项目基于 [jorge-huxley/intervalssync](https://github.com/jorge-huxley/intervalssync) 的研究与实现继续开发，并参考了以下项目：

- [kamikadzem22/igpsport-unoffical-api](https://github.com/kamikadzem22/igpsport-unoffical-api)
- [simple4wan/ride-sync](https://github.com/simple4wan/ride-sync)

本项目与 iGPSPORT、intervals.icu 及上述项目均无隶属或官方合作关系。
