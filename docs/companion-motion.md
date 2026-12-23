# 两位桌面伙伴的动作

在「伙伴」页选「小汐 · 蓝鲸」或「鼬鼬」，勾选「在桌面显示伙伴」。如果白鼬穿着衣橱造型，先恢复默认外观。把光标从左侧移到右侧，再右键点「和伙伴互动 → 玩一会儿」。白鼬会接抛小球，小汐会捧起饭团。拖动和松手时，头部、胳膊和身体会分别摆动。

## 为什么换装后动作不同

默认伙伴有独立的身体部件。白鼬的图层来自 [rig-parts.png](../artwork/companion/rig-parts.png)，小汐的图层来自 [xiaoxi.svg](../assets/motion/xiaoxi.svg)。13 套衣橱造型只有完整的帧图，继续按各自的动作和时序播放。关闭连续动画后，白鼬使用原图集，小汐使用随包静态姿态。切换角色不会启动第二只桌宠。

## 动作的实现

- [PetAnimator](../src/opencareyes/ui/pet_animator.py) 管理一个单次计时器。换动作时保留当前姿势，[CompanionRig](../src/opencareyes/ui/companion_motion.py) 根据实际经过时间计算下一帧，前 160 毫秒逐步接入新动作。眨眼和呼吸有各自的节奏。
- 图层只在选中时载入，按窗口大小与屏幕像素比绘制。互动间隔约 33 毫秒，静止时通常是 83 毫秒，入睡后约 160 毫秒。实际频率还受系统负载和窗口状态影响。
- 光标坐标只用于当前视线。隐藏窗口时暂停推进，恢复时不会补播。开启「减少动画」直接显示静态姿态。程序没有引入游戏引擎或额外的模型播放器。
- 内置两套关节资源路径由程序指定，不扩展宠物包接受的文件类型。图层不可用时仍可使用随包姿态。

## 开发与验证

完成开发依赖安装后可在仓库根目录运行以下检查。

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
python -m pytest -q tests/test_joint_motion.py tests/test_app_onboarding.py tests/test_calm_experience.py
```

测试从窗口加载实际宠物包，检查隐藏、恢复、减少动画、角色切换和衣橱切换。另对两个角色的 12 种动作各抽取 21 个时间点，检查有效像素和画布边缘。动作名称含兼容事件，右键仍打开菜单。修改小汐的矢量图或关节算法后，运行 `python scripts/build_xiaoxi.py` 重新导出静态姿态。

设计时参考了 [VPet 的动作衔接](https://github.com/LorisYounger/VPet/blob/main/VPet-Simulator.Core/Display/MainDisplay.cs)、[Live2D 示例中的独立眨眼和呼吸](https://github.com/Live2D/CubismNativeSamples/blob/develop/Samples/OpenGL/Demo/proj.win.cmake/src/LAppModel.cpp)和 [Spine 的动作混合](https://esotericsoftware.com/spine-applying-animations)。实现和素材均在本仓库。
