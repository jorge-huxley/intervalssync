# 参与贡献

感谢你愿意改进 **iGPSPORT同步助手**。本项目只服务于 iGPSPORT 和 intervals.icu，保持界面和功能尽量简单。

## 环境

- [uv](https://docs.astral.sh/uv/)
- Python 3.13（uv 会根据 `.python-version` 自动安装）

## 本地开发

```bash
git clone https://github.com/lihui2110/intervalssync.git
cd intervalssync
uv sync
uv run intervalssync-gui
```

命令行同步说明见 [docs/AGENT.md](docs/AGENT.md)。

## 测试

```bash
uv run pytest
```

测试全部离线运行，网络请求均使用桩对象，不需要真实账号或 API Key。修改行为时请同时更新测试；CI 会在 pull request 上运行测试。

## 项目结构

- `src/intervalssync/igpsport/`：iGPSPORT 活动同步、训练课程推送
- `src/intervalssync/gui/`：Flet 图形界面
- `src/intervalssync/cli/`：无界面命令行工具
- `src/intervalssync/intervals_icu.py`：intervals.icu 共享 API 封装
- `tests/`：离线测试

同步核心逻辑保持独立于 UI，CLI 和 GUI 只做编排。

## 提交更改

1. 从 `master` 创建分支，例如 `feature/new-ui-rebrand`。
2. 修改代码并补充测试。
3. 运行 `uv run pytest`。
4. 使用 Conventional Commits 风格提交，例如 `fix(sync): ...`。
5. 推送分支并创建面向 `master` 的 Pull Request。

## 安全要求

- 永远不要把账号、密码、API Key 或 Token 提交到仓库，也不要写入日志或测试用例。测试中的凭据必须是明显的占位值。
- 图形界面凭据通过 `flet-secure-storage` 保存到系统安全凭据库。
- 不要将真实账号信息写入 `.env.example`、README 或截图。

## Android 构建

- 分支构建工作流：`.github/workflows/build-android-apk.yml`
- 使用官方 `flet-build-action`，在 GitHub 托管的 `ubuntu-latest` 上构建。
- 当前 Android 显示名称为 `iGPSPORT同步助手`，包名为 `app.intervalssync.igpsport`，版本为 `1.1.0`。
- 修改包名、显示名称或版本号时，同时更新 `pyproject.toml`、`src/intervalssync/_version.py` 和工作流中的校验逻辑。
- Android 图标由 `.github/flet-build-template-legacy-0861` 中检入的 Legacy/adaptive/monochrome 资源提供；`flutter_launcher_icons.android` 必须保持关闭，避免覆盖这些资源。
- 不要为了缩小 APK 随意删除 Flet、Flutter 或同步核心所需的依赖。

## 发布

发布由 `.github/workflows/release.yml` 在版本标签上执行，包含桌面应用、Android APK 和 Python 包构建。`feature/new-ui-rebrand` 分支构建使用独立的 `build-android-apk.yml`，构建成功后会发布一个以运行号区分的 GitHub 预发布版本，不覆盖已有正式版或实验版本。

公开版本标签前，请确认：

- `pyproject.toml` 和工作流版本一致；
- APK 内真实包名、应用名称和版本号正确；
- 旧配置仍能读取；
- 测试通过。
