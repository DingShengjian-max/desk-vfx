---
name: desk-vfx
description: "把用户实拍的桌面视频做成枯木逢春、拉链打开桌下城市、桌下有鲸等三维合成短片。适合需要桌面平面跟踪、镜头匹配、木纹选区、特效预览、位置微调或 H.264 导出的任务。Use for tracking a real tabletop shot and compositing a growing branch, a zipper city or a breaching whale with local OpenGL."
---

# 桌上奇境 · Desk VFX

用本地实拍做底片。一个跟踪结果可以生成三种三维效果。先选效果，再查环境和跟踪质量，最后预览、精调并交付。

## 识别任务

- 将“枯木逢春 / 树枝长出蕨叶”映射为 `fern`，“我的桌子被拉开了 / 拉链城市”映射为 `city`，“桌下有鲸 / 鲸鱼跃出”映射为 `whale`。只在需要全部三种时用 `all`。
- 优先用用户明确指定的那一段实拍。缺视频时只索取拍摄文件或明确路径。没有授权时不要上传素材，也不要覆盖输入或原先的输出。
- 只有原教程同一段、同一构图的素材适合 `--tutorial`。复现或解释原片时读 [原片参数和实拍对照](references/original.md)。换了桌子，先观察画面再选别的参数。
- 使用支持桌面 OpenGL 4.3 的环境。把下面路径改为实际的 Skill 目录和工作目录，确保输出留在用户项目中。用选定的同一个 Python 环境执行各命令。进入 Skill 目录后运行 `python scripts/desk_vfx.py doctor`。缺依赖时查 [操作手册](references/workflow.md)，不要更改系统驱动。

## 操作顺序

1. 看首帧、中间帧和接近结尾的画面。要求连续拍摄、固定焦段、纹理清楚，桌面占画面足够大。多镜头先拆分。遇到遮挡、失焦、变帧率或 HDR，按 [故障排查](references/troubleshooting.md) 处理。
2. 在首帧选一片**同一高度**的桌面。只包木纹等固定纹理，避开电脑、手、反光、桌沿以外的区域。坐标为宽高比例，原点在左上。长方形用 `--roi`，斜桌面用 `--polygon`，真正的三脚架固定镜头才用 `--static`。
3. 先跟踪。下方假定当前目录为 Skill 根目录，`work` 代表用户项目的绝对路径。根据所见画面重设选区，输出目录每次用新名字。

```sh
python scripts/desk_vfx.py track work/desk.mp4 work/track01 --roi .22 .33 .67 .74
python scripts/desk_vfx.py preview work/desk.mp4 work/look01 --track work/track01 --effect whale --anchor .43 .52
```

4. 查看 `check.jpg` 的十字是否跟住同一片木纹。结合 `report.json` 的内点和残差判断轨迹。十字是投影辅助线，不能把它当原始匹配点。相机漂移时重选区，并重新跟踪。没有显卡环境时可交付跟踪诊断，明确完整渲染尚未完成。
5. 查看预览的六帧。树枝应落在接触阴影上，拉链两端应跟住桌子，鲸鱼腾空时头尾不应被画框切断。先调整首帧 `--anchor X Y`，再调 `--scale`、`--angle`。复用轨迹不必重算。用户只要预览时先交预览。用户要成片时，在检查并修正构图后沿用同一组参数导出。

```sh
python scripts/desk_vfx.py render work/desk.mp4 work/whale.mp4 --track work/track01 --effect whale --anchor .43 .52
```

6. 默认音轨来自输入片的第一条音轨。输入静音或指定 `--mute` 时没有音轨。不要承诺自动消除原片里的音乐或自动生成拟音。用 `all` 渲染时目标是新目录，内含三个 MP4。核对时长、首尾帧、特效峰值、音轨及解码结果。向用户给出成品路径、所用参数、限制和有代表性的预览。
