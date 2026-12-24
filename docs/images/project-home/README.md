# 项目首页素材

- `desk.png` 和 `desk-night.png` 是 1.0 亮色、深色首页横幅。用应用内的两位角色与悬停控件合成，时间为示例。
- `teaser.webp` 展示悬停看倒计时和桌宠互动，点击动图可下载 40 秒产品宣传片。影片中的场景、光标和计时为演示，实际使用一次显示一位伙伴。

## 界面截图与历史素材

- `companions.webp` 为 b15 首页示意，调用两份内置关节动画并排绘制，6 秒循环。背景为项目配图。实际使用一次显示一位。
- `cover.png`：历史 README 横幅，原版蓝色眼睛图标与 v0.9 白鼬预览，统一缩放排版，不修改角色。
- `social-preview.png`：1280×640 的项目分享封面备用文件。
- `home-light.png`、`home-dark.png` 分别展示 1.1.0 蓝色大肥鱼的日间和夜间首页，均由 Qt 在 980×720 下离屏渲染。倒计时与显示状态来自 `DemoController` 演示数据。
- `fish-actions.png` 展示 1.1.0 蓝色大肥鱼的 30 个动作。使用实际动作页和角色缩略图。
- `rest-gaze.png` 展示 b17 的 1280×720 休息窗口和蓝色大肥鱼的休息姿态，倒计时为演示数据。
- `interactions.gif`：历史 b11 实际摸摸头、玩一会儿帧的带标题预览；按声明时序播放，段落末尾额外停留 600ms。GIF 为固定调色板展示稿，不是桌面录屏，也不替代运行时播放检查。

在 Windows 开发环境执行：

```powershell
python -m scripts.build_project_home
python -m scripts.capture_ui --theme light --pet tide_whale --output docs/images/project-home/home-light.png
python -m scripts.capture_ui --theme light --pet tide_whale --page pet_actions --output docs/images/project-home/fish-actions.png
python -m scripts.capture_ui --theme dark --pet tide_whale --output docs/images/project-home/home-dark.png
python -m scripts.capture_ui --theme dark --pet tide_whale --rest-scene gaze --output docs/images/project-home/rest-gaze.png
python -m scripts.capture_ui --theme dark --page 免打扰 --output build/quiet-rules.png
```

蓝色大肥鱼素材来自 YunYueSama 的 [https://github.com/YunYueSama/codex-deepseek-pet](https://github.com/YunYueSama/codex-deepseek-pet)。项目重新编排了原画和动作时序，加入互动效果。详见[素材来源与许可](../../../THIRD_PARTY_NOTICES.md)。
