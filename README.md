![OpenCareEyes · 在 Windows 桌面陪你专注，也提醒你休息。](docs/images/project-home/cover.png)

# OpenCareEyes

**写到忘了时间？让一只小伙伴提醒你抬头。** 让「蓝色大肥鱼」或白鼬「鼬鼬」陪你学习、写代码。鼠标停在伙伴身上，就能看到离休息还有多久。到了休息时间，可以先收个尾，也可以立刻放下鼠标。只想安静工作时，隐藏伙伴就好，提醒照常运行。

Windows 10 / 11 · 免费开源 · 无需账号 · 核心功能离线可用

*A Windows desktop companion with break reminders, a focus timer and manual screen dimming. [Multilingual edition](docs/multilingual.md) available in seven languages.*

[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-527A8B?style=flat-square)](https://github.com/Odyphus/OpenCareEyes/releases)
[![Windows CI](https://github.com/Odyphus/OpenCareEyes/actions/workflows/windows-ci.yml/badge.svg)](https://github.com/Odyphus/OpenCareEyes/actions/workflows/windows-ci.yml)
[![License](https://img.shields.io/badge/License-Apache--2.0-527A8B?style=flat-square)](LICENSE)

## 选一个版本

下方是已发布的下载包。当前源码为 **v0.10.0b17 预览**，蓝色大肥鱼的 30 个动作和摇晃互动从这个版本开始提供。

| 想怎么用 | 下载 |
| --- | --- |
| 日常使用，保持稳定版 | [v0.9.0 稳定版](https://github.com/Odyphus/OpenCareEyes/releases/tag/v0.9.0) · 白鼬与 13 套造型 |
| 体验双伙伴、连续动作和长休息修复 | **[v0.10.0b16 中文安装版](https://github.com/Odyphus/OpenCareEyes/releases/download/v0.10.0b16/OpenCareEyes_Setup_0.10.0b16.exe)** · [中文便携版](https://github.com/Odyphus/OpenCareEyes/releases/download/v0.10.0b16/OpenCareEyes_Portable_0.10.0b16.zip) |
| Prefer another language? | [v0.10.0b16 Multilingual ZIP](https://github.com/Odyphus/OpenCareEyes/releases/download/v0.10.0b16/OpenCareEyes_Multilingual_0.10.0b16.zip) · English / 简体中文 / Português (Brasil) / Español / Français / Deutsch / 日本語 |

便携版先解压再运行。两个体验版共用设置，切换前从托盘退出程序。[使用说明](使用说明.md) · [版本与校验值](https://github.com/Odyphus/OpenCareEyes/releases/tag/v0.10.0b16) · [反馈问题](https://github.com/Odyphus/OpenCareEyes/issues/new/choose)

## 40 秒看看桌面伙伴和休息提醒

https://github.com/user-attachments/assets/817dff9d-407b-4352-8632-30a5cbd4e185

[下载横版 MP4](https://github.com/Odyphus/OpenCareEyes/releases/download/v0.10.0b16/OpenCareEyes-Film.mp4) · [下载竖版 MP4](https://github.com/Odyphus/OpenCareEyes/releases/download/v0.10.0b16/OpenCareEyes-Vertical.mp4) · 片中双伙伴来自 v0.10.0b16 体验版，使用时可随时切换。

## 先试这三个动作

1. **打个招呼。** 首次启动默认是蓝色大肥鱼，打开「伙伴」可以切换成白鼬。单击摸头，长按拖动，松手看它站稳。
2. **陪它玩一会儿。** 双击蓝色大肥鱼看她跳起来，点点尾巴看她摆尾。按住她快速左右摇两趟，松开后看看她头上的星星。白鼬可以右键选「和伙伴互动 → 玩一会儿」抛球。
3. **给自己留一段休息。** 点「现在休息」，试试低亮度的远眺场景。按 Esc 就能回来。

在首页点「全部动作」或右键桌宠，从小动作、一起玩、小情绪、陪你学习、吃饭和休息里选。进入专注时，她会拿起书。下图使用真实 Qt 控件和演示数据。

![蓝色大肥鱼的 30 个动作](docs/images/project-home/fish-actions.png)

![当前伙伴小屋亮色界面](docs/images/project-home/home-light.png)

<details>
<summary><strong>看看暗色界面和休息场景</strong></summary>

![当前伙伴小屋暗色界面](docs/images/project-home/home-dark.png)

![当前低亮度远眺休息场景](docs/images/project-home/rest-gaze.png)

</details>

## 可以做什么

| 场景 | 功能 |
|---|---|
| 想让桌面有一点陪伴 | 蓝色大肥鱼有 30 个可点播动作，白鼬有 13 套衣橱造型。两位伙伴都可以重置位置或隐藏。 |
| 长时间盯着屏幕 | 配置短休息、长休息与活动加权节奏，选择渐进、全屏或严格提醒；可开始、延后或跳过本次休息。 |
| 夜间阅读或办公 | 从软件打开 Windows 夜间模式，强度与定时在系统设置中调整；软件调暗需要手动开启和调整。 |
| 需要专心一段时间 | 使用专注计时和背景暗化；全屏、演示、锁屏等情境下按规则暂停或让出。 |
| 需要降低屏幕亮度 | 手动开启调暗并调整滑块；不会随时间或应用切换明暗，退出后移除软件遮罩。 |
| 全屏使用时 | 自己选择继续计时并提醒，或暂停计时；退出全屏后接着剩余时间继续。 |
| 随手处理小事 | 从托盘打开倒计时、本地便签和电脑状态。 |

## 安装与第一次使用

1. 在 [版本发布页](https://github.com/Odyphus/OpenCareEyes/releases) 选择安装版或便携版。安装版可创建快捷方式；便携 ZIP 解压后运行 `OpenCareEyes.exe`。
2. 首次启动按欢迎流程选择桌面伙伴、休息节奏和开机自启。全部设置之后都可以调整。
3. 程序驻留托盘：左键图标打开或收起伙伴小屋，右键访问休息、暂停、伙伴和小工具。

**悬停看倒计时，单击互动，长按拖动，右键打开菜单。** 选择“关闭桌面伙伴”后，可以在托盘重新勾选“显示桌面伙伴”；休息提醒仍继续计时。

发布页附有 `SHA256SUMS.txt`，可核对下载文件：

```powershell
Get-FileHash .\OpenCareEyes_Setup_0.10.0b16.exe -Algorithm SHA256
Get-Content .\SHA256SUMS.txt
```

首次运行可能出现 Windows SmartScreen 提示。请核对项目发布页和校验值；校验值不能代替代码签名。详细安装、设置与排错步骤见 [使用说明](使用说明.md)。

## 体验版里有什么

- **桌面动作。** 两位伙伴会眨眼、转头、伸懒腰。蓝色大肥鱼会在待机时走动、打盹，白鼬换装后沿用原造型的动作。
- **长休息。** 倒计时开始后，即使 120 秒没有碰键鼠，也能继续休息。锁屏、睡眠和手动暂停仍有效。
- **检查更新。** 正式版只检查正式版。体验版会同时检查更新的预发布版和正式版。都需要手动点击，不自动下载安装。

[动作和性能](docs/companion-motion.md) · [全屏休息](docs/fullscreen-break-b14.md) · [调暗](docs/manual-dimming-b13.md) · [系统夜间模式](docs/windows-night-light-b12.md) · [完整更新记录](CHANGELOG.md)

## 常见问题

<details>
<summary><strong>关闭宠物，会停止休息提醒吗？</strong></summary>

不会。关闭伙伴只隐藏桌面角色；休息节奏和屏幕偏好单独控制。需要暂时停止所有效果和提醒，可从托盘使用“暂停全部”。

</details>

<details>
<summary><strong>现在怎样调整色温？</strong></summary>

打开“屏幕与休息 → 屏幕”，点击“打开 Windows 夜间模式”，在系统页面设置开启状态、暖色强度和定时。自 v0.10.0b12 起停止软件自己的 Gamma 调色；暂停或退出软件也不改变 Windows 夜间模式。

</details>

<details>
<summary><strong>可以导入其他宠物或用 Live2D 吗？</strong></summary>

两位内置伙伴的动作由 Qt 实时绘制，使用内置素材，无需另装 Live2D。当前不支持导入第三方角色。打开「设置」选择「减少动画」可以保留静态伙伴。

</details>

## 隐私与边界

- 不创建账号，不含广告或遥测；不保存鼠标轨迹、窗口标题、前台应用历史或宠物互动次数。
- 核心功能离线运行；屏幕调暗不使用定时任务或应用例外自动切换。
- 只有主动点击“检查更新”才访问 GitHub，不在启动或后台检查，不自动下载安装。
- 便签本地保存，正文不进入运行日志或诊断包；应用例外只保存 EXE 文件名。

OpenCareEyes 用于屏幕舒适度调节和休息习惯提醒，不是医疗器械，不承诺治疗眼病或减少蓝光伤害。安全问题请按 [SECURITY.md](SECURITY.md) 报告，不要在公开 Issue 中附上个人信息。

## 从源码运行

准备 Python 3.10 或更新版本，在 Windows 上执行：

```powershell
git clone --branch main https://github.com/Odyphus/OpenCareEyes.git
cd OpenCareEyes
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m opencareyes
```

开发与构建：

```powershell
python -m pip install -e ".[dev,build]"
python -m ruff check src tests scripts
python -m pytest
build.bat
```

项目采用 `src/` 布局，先安装包再运行。`pyproject.toml` 是版本与运行依赖的唯一来源；仅构建便携程序可用 `build.bat --exe-only`，安装器需要 Inno Setup 6。

| 部分 | 实现 |
|---|---|
| 桌面界面 | Python、PySide6 / Qt Widgets |
| 宠物 | Qt 关节绘制、透明 PNG 逐帧图集、声明式 JSON |
| 显示与情境 | Windows 夜间模式入口、Win32 原生事件、透明遮罩 |
| 日程与配置 | Astral、本地 QSettings，配置 schema v9 |
| 打包 | PyInstaller、Inno Setup、GitHub Actions |

贡献前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。深入了解可查看 [产品说明](PRODUCT.md)、[设计规范](DESIGN.md) 和 [发布指南](GITHUB_UPLOAD_GUIDE.md)。`main` 是当前源码分支，`master` 仅保留迁移提示。

## 许可证

项目代码采用 [Apache License 2.0](LICENSE)。蓝色大肥鱼的角色图集与原动画来自 **YunYueSama** 的 [https://github.com/YunYueSama/codex-deepseek-pet](https://github.com/YunYueSama/codex-deepseek-pet)。OpenCareEyes 重新编排了图集与动画时序，加入桌面手势、特效和专注联动。角色素材适用[大肥鱼项目署名许可 1.0](licenses/blue-fish-LICENSE.txt)，详见[第三方声明](THIRD_PARTY_NOTICES.md)。
