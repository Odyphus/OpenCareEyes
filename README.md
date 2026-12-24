<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/project-home/desk-night.png">
  <img src="docs/images/project-home/desk.png" width="100%" alt="OpenCareEyes · 陪你专注，也提醒你抬头。Windows 10 / 11，免费开源，无需账号。">
</picture>

[**下载 Windows 安装版 · 1.1.0**](https://github.com/Odyphus/OpenCareEyes/releases/download/v1.1.0/OpenCareEyes_Setup_1.1.0.exe)　·　[中文便携版](https://github.com/Odyphus/OpenCareEyes/releases/download/v1.1.0/OpenCareEyes_Portable_1.1.0.zip)　·　[Multilingual ZIP](https://github.com/Odyphus/OpenCareEyes/releases/download/v1.1.0/OpenCareEyes_Multilingual_1.1.0.zip)

[使用说明](使用说明.md)　·　[下载与校验](https://github.com/Odyphus/OpenCareEyes/releases/tag/v1.1.0)　·　[问题反馈](https://github.com/Odyphus/OpenCareEyes/issues/new/choose)

</div>

OpenCareEyes 是 Windows 桌宠和休息提醒工具。写东西时，让蓝色大肥鱼在桌边看书。想知道还能写多久，把鼠标停在她身上，剩余时间就会出现在头顶。移开鼠标，倒计时随即收起。休息到点时，她会做个动作，右下角出现一张提醒卡。

*An offline Windows desktop pet with break reminders, focus sessions and screen dimming. [Setup in seven languages](docs/multilingual.md).*

[![宣传片片段 · 悬停看倒计时，和桌宠一起休息。点击下载 40 秒完整横版。](docs/images/project-home/teaser.webp)](https://github.com/Odyphus/OpenCareEyes/releases/download/v1.1.0/OpenCareEyes-Film.mp4)

<div align="center">

**40 秒完整宣传片**　[下载横版](https://github.com/Odyphus/OpenCareEyes/releases/download/v1.1.0/OpenCareEyes-Film.mp4)　·　[下载竖版](https://github.com/Odyphus/OpenCareEyes/releases/download/v1.1.0/OpenCareEyes-Vertical.mp4)　·　[中文字幕](https://github.com/Odyphus/OpenCareEyes/releases/download/v1.1.0/OpenCareEyes.zh-CN.srt)

</div>

## 第一次见面

**先摸摸她。** 单击互动，双击看她跳起来。按住左右快速摇两趟再松手，看看她头顶会冒出什么。右键打开「全部动作」，可以点播 30 个动作。

![蓝色大肥鱼的动作页，包含小动作、情绪、学习和休息等分类](docs/images/project-home/fish-actions.png)

**想换个伙伴？** 在「伙伴」里选择白鼬「鼬鼬」。默认造型的白鼬会跟着光标看、抬爪揉脸、抛接球，困了还会蜷起来睡觉。打开「百变衣橱」可选 13 套造型。桌面上一次显示一位伙伴。切换伙伴或暂时隐藏桌宠，休息计时都会继续。隐藏桌宠后，仍能在首页点「预览动作」里的缩略图。

## 写完这段，就抬头看看远处

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/project-home/home-dark.png">
  <img src="docs/images/project-home/home-light.png" width="100%" alt="OpenCareEyes 主页，查看休息倒计时、安排专注和调暗屏幕">
</picture>

| 你在做什么 | 可以这样用 |
| --- | --- |
| 写作业、改代码 | 选 20 分钟工作、20 秒休息，也可以自己安排长短休息。提醒到了能马上休息，也能稍后再提醒。 |
| 想静下心 | 点击首页的「专注」选一个时长，圆环会显示进度。开始专注后，蓝色大肥鱼会拿起书。只需要提醒时，在托盘隐藏伙伴即可。 |
| 演示或玩游戏 | 选择全屏时暂停计时，退出后从剩余时间继续。也可以选择全屏时照常提醒。 |
| 夜里看屏幕 | 先看调暗预览，满意后再开启。想调暖色温，从「屏幕与休息」打开 Windows 夜间模式。 |

<details>
<summary><strong>如何安装、升级和校验下载包？</strong></summary>

推荐安装版。升级前先从托盘退出旧版，装到原目录即可。便携版需要先完整解压，再运行 `OpenCareEyes.exe`。多语言版运行 `OpenCareEyes_Multilingual.exe`，支持简体中文、英语、葡萄牙语（巴西）、西班牙语、法语、德语和日语。各版本共用本机设置。

在下载目录运行以下命令，将结果与 [SHA256SUMS.txt](https://github.com/Odyphus/OpenCareEyes/releases/download/v1.1.0/SHA256SUMS.txt) 比对。

```powershell
Get-FileHash .\OpenCareEyes_Setup_1.1.0.exe -Algorithm SHA256
```

[历史版本](https://github.com/Odyphus/OpenCareEyes/releases) · [更新记录](CHANGELOG.md)

</details>

<details>
<summary><strong>希望伙伴安静一点，或只保留提醒？</strong></summary>

「设置」里的「减少动画」会保留静态角色。右键桌宠选择「关闭桌面伙伴」可以单独隐藏她。在托盘重新勾选「显示桌面伙伴」就能找回来。

</details>

<details>
<summary><strong>哪些数据会留在电脑里？</strong></summary>

配置和便签保存在本机。程序不记录鼠标轨迹、窗口标题或互动次数。核心功能可离线使用，点击「检查更新」时才会向 GitHub 查询版本，下载安装由你决定。OpenCareEyes 用于日常休息习惯提醒和屏幕舒适度调节，不提供医疗诊断。发现安全问题请按 [SECURITY.md](SECURITY.md) 报告。

</details>

<details>
<summary><strong>从源码运行和参与开发</strong></summary>

在 Windows 上准备 Python 3.10 至 3.13，打开 PowerShell。

```powershell
git clone https://github.com/Odyphus/OpenCareEyes.git
cd OpenCareEyes
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,build]"
python -m opencareyes
```

使用 `python -m ruff check src tests scripts` 和 `python -m pytest` 检查代码。执行 `.\build.bat` 构建安装版，需 Inno Setup 6。只构建便携程序可用 `.\build.bat --exe-only`。

[贡献指南](CONTRIBUTING.md) · [动作原理](docs/companion-motion.md) · [设计规范](DESIGN.md) · [发布指南](GITHUB_UPLOAD_GUIDE.md) · [Windows CI](https://github.com/Odyphus/OpenCareEyes/actions/workflows/windows-ci.yml)

</details>

## 许可与致谢

项目代码采用 [Apache License 2.0](LICENSE)。蓝色大肥鱼的角色图集与原动画来自 **YunYueSama** 的 [https://github.com/YunYueSama/codex-deepseek-pet](https://github.com/YunYueSama/codex-deepseek-pet)。OpenCareEyes 重新编排了图集与动画时序，加入桌面手势、特效和专注联动。角色素材适用[大肥鱼项目署名许可 1.0](licenses/blue-fish-LICENSE.txt)，详见[第三方声明](THIRD_PARTY_NOTICES.md)。
