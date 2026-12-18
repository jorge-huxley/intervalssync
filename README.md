<p align="center">
  <img src="assets/icon.png" width="120" alt="Intervals Sync 图标">
</p>

<h1 align="center">Intervals Sync</h1>

<p align="center">
  <strong>为 iGPSPORT 与 Bryton 用户提供的 intervals.icu 同步工具</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/github/license/jorge-huxley/intervalssync?style=flat" alt="MIT 许可证" /></a>
  <a href="https://github.com/jorge-huxley/intervalssync/releases"><img src="https://img.shields.io/github/v/release/jorge-huxley/intervalssync?style=flat&sort=semver" alt="最新版本" /></a>
  <a href="https://github.com/jorge-huxley/intervalssync/releases"><img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Android-lightgrey?style=flat" alt="支持平台" /></a>
  <a href="https://github.com/jorge-huxley/intervalssync/stargazers"><img src="https://img.shields.io/github/stars/jorge-huxley/intervalssync?style=flat&label=stars" alt="项目星标" /></a>
</p>

<p align="center">
  登录一次，点击同步，即可将 iGPSPORT 或 Bryton Active 中的近期骑行记录上传到 intervals.icu；也可以将 intervals.icu 日历中的计划训练推送到设备厂商平台。
  <br>
  免费、开源，支持 Windows、macOS 和 Android。
</p>

<p align="center">
  <a href="https://github.com/lihui2110/intervalssync/releases/latest">下载</a> &middot;
  <a href="docs/AGENT.md">命令行与自动化</a> &middot;
  <a href="CONTRIBUTING.md">参与贡献</a>
</p>

---

<p align="center">
  <img src="docs/img/demo.gif" alt="将骑行记录同步到 intervals.icu 的演示" width="300">
</p>

<details>
  <summary><b>更多界面截图</b></summary>
  <br>
  <p align="center">
    <img src="docs/img/sync.png" alt="同步页面" width="260">
    &nbsp;&nbsp;
    <img src="docs/img/settings.png" alt="安全凭据设置页面" width="260">
  </p>
</details>

## 功能特性

- 将 iGPSPORT 或 Bryton Active 中的近期骑行记录同步到 **intervals.icu**，上传原始 `.fit` 文件。
- **可选 Dropbox 备份**：可在图形界面中将活动文件同步到 Dropbox 文件夹。
- **训练课程推送**：将 intervals.icu 日历中的计划骑行训练推送到 iGPSPORT 自定义训练或 Bryton Active；之后需通过厂商手机 App 同步到码表。
- 自动跳过已经上传过的活动，重复执行同步也不会重复上传；支持强制重新同步。
- 可设置每次处理的近期活动数量。
- 可在设置中指定训练课程上传日期范围（默认仅上传当天课程）。
- 上传后可设置 intervals.icu 运动类型（例如山地骑行、Gravel）；iGPSPORT 导出的活动默认统一为“骑行”。
- 可选择在上传成功后删除本地 `.fit` 文件。
- 登录凭据保存在操作系统安全凭据库中：Windows Credential Manager、macOS Keychain 或 Android Keystore，不以明文写入文件。
- 检查并提示是否有新版本。
- **同步 iGPSPORT 训练区间**：将 intervals.icu 中的 FTP、LTHR、最大心率、体重以及功率/心率区间同步到 iGPSPORT 个人资料。可在“设置 → iGPSPORT 个人资料”中手动同步，也可在启动时检查差异。
- **命令行模式**：支持活动同步、训练课程推送和 iGPSPORT 区间/阈值同步，可输出 JSON 并返回退出码，便于自动化调用。详见[命令行与自动化](#命令行与自动化)。
- **iGPSPORT 中国区**：使用 [app.igpsport.cn](https://app.igpsport.cn/login) 的账号，请在设置中将地区选择为“中国”；中国区使用独立 API。
- **Bryton 中国区**：中国区 Bryton App 注册的账号使用独立服务端，请在设置中选择“中国”地区。

> 本项目使用 Python 和 [Flet](https://flet.dev) 构建，采用 MIT 开源许可证。欢迎通过 [CONTRIBUTING.md](CONTRIBUTING.md) 参与改进。

## Windows 下载与运行

1. 前往 [Releases 发行页面](https://github.com/lihui2110/intervalssync/releases)，下载最新的 `.zip` 文件。
2. 解压到任意目录，双击运行程序（例如 `intervalssync.exe`）。
3. 首次启动后进入“设置”，填写：
   - iGPSPORT 邮箱和密码；中国区账号可填写手机号，并将地区设为“中国”。
   - 如使用 Bryton Active，填写邮箱、密码并选择对应地区（国际版或中国区）。
   - intervals.icu API Key：登录 intervals.icu，在“Settings → Developer”中获取。
4. 点击“保存”，返回同步页面，点击“同步活动”；如需推送计划训练，点击对应的训练课程上传入口。

密码和 API Key 会保存在 Windows Credential Manager 中，不会以明文形式保存在普通文件里。

## macOS 下载与运行

1. 前往 [Releases 发行页面](https://github.com/lihui2110/intervalssync/releases)，下载最新的 `macos.zip`。
2. 解压；如有需要，可将应用移动到“应用程序”目录。
3. 打开应用，在“设置”中填写账号信息，然后执行同步或训练课程推送。

macOS 使用 Keychain 保存凭据。目前发行版本尚未完成公证，首次打开时可能需要右键应用并选择“打开”。

## Android 下载与运行

1. 前往 [Releases 发行页面](https://github.com/lihui2110/intervalssync/releases)，下载最新的 `.apk` 文件。
2. 在手机上打开 APK。Android 可能要求允许当前浏览器或文件管理器“安装未知应用”，按系统提示授权即可。
3. 打开应用，在“设置”中填写账号信息，然后执行活动同步或训练课程推送。

Android 使用 Keystore 安全保存凭据。应用目前未上架 Google Play，因此安装时出现“未知来源”提示属于正常情况。

## 命令行与自动化

无图形界面的 `intervalssync` 命令行工具支持从 iGPSPORT 或 Bryton 同步活动、向 iGPSPORT 或 Bryton 推送训练课程，以及将训练阈值和区间同步到 iGPSPORT。命令行支持 JSON 输出。详见[命令行/无界面同步说明](docs/AGENT.md)。

安装 [uv](https://docs.astral.sh/uv/) 后，可直接运行 PyPI 上的最新稳定版，无需克隆仓库或手动升级：

```bash
uvx --python 3.13 intervalssync@latest --version
uvx --python 3.13 intervalssync@latest sync --json
```

## 从源码运行

需要先安装 [uv](https://docs.astral.sh/uv/)。

```bash
uv sync
cp .env.example .env    # 可选：为命令行配置凭据；Dropbox 需要 IGPSYNC_DROPBOX_APP_KEY
uv run --env-file .env intervalssync-gui
```

## 构建桌面版本

```bash
uv run flet build windows
uv run flet build macos
```

构建产物分别位于 `build/windows/` 和 `build/macos/`。首次构建时 Flet 会下载 Flutter 工具链；macOS 版本需要在 macOS 主机上构建。

## 后续规划

项目基于 [Flet](https://flet.dev)，同一套 Python 代码目前支持桌面端和 Android；也可以基于同一代码尝试构建 iOS 版本（`flet build ipa`）。

## 支持项目

可通过 [Ko-fi](https://ko-fi.com/jorge_huxley) 支持项目维护，用于资助缺陷修复、版本发布和新功能开发。

## 致谢

本项目参考并基于社区在 iGPSPORT 活动访问和同步方面的工作：

- [kamikadzem22/igpsport-unoffical-api](https://github.com/kamikadzem22/igpsport-unoffical-api)：iGPSPORT 非官方 API 的研究与文档。
- [simple4wan/ride-sync](https://github.com/simple4wan/ride-sync)：不同平台之间骑行活动同步的先前工作（包括 iGPSPORT 中国区）。

本项目为独立项目，与 iGPSPORT、intervals.icu 及上述项目均无隶属或官方合作关系。
