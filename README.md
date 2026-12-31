# 桌上奇境 · Desk VFX

一段手机实拍，一条桌面跟踪轨迹，三种三维特效。用 Codex Skill 或本地命令行，让枯枝长出蕨叶，拉开桌面露出微型城市，或者让鲸鱼从木纹里跃出来。

![手机实拍、枯木逢春、桌下城市和桌下有鲸的四幅实拍对照](skills/desk-vfx/references/example.jpg)

上面四格来自同一次拍摄。仓库提供实拍对照图和合成演示，完整实拍原片及录音保留在本地。标注的 F 是帧号，从 0 开始。右上、左下和右下是这个版本的渲染结果，分别选取每种效果最适合观察的瞬间。

[下载 Skill 压缩包](https://github.com/DingShengjian-max/desk-vfx/releases/latest/download/desk-vfx.zip) · [下载 15 秒实拍演示](https://github.com/DingShengjian-max/desk-vfx/releases/latest/download/desk-vfx-demo.mp4) · [查看原片参数](skills/desk-vfx/references/original.md) · [排查问题](skills/desk-vfx/references/troubleshooting.md)

## 只想做《我的桌子被拉开了》？

[复制这期的四段对话](docs/zipper-city.md) · [下载城市专用 Skill](https://github.com/DingShengjian-max/desk-vfx/releases/download/city-v1.0.0/zipper-city.zip)

也可以把这段话和下面的链接一起发给能在本地运行命令的 AI 助手。

```text
去 GitHub 下载这个 Skill，解压到当前工作区。读一下 zipper-city/SKILL.md，帮我看看这台电脑能不能跑。缺什么、怎么装，先告诉我。
https://github.com/DingShengjian-max/desk-vfx/releases/download/city-v1.0.0/zipper-city.zip
```

## 我能用它做什么

| 效果 | 画面 | 最应该检查的细节 |
| --- | --- | --- |
| `fern` 枯木逢春 | 程序生成的树枝、苔藓和蕨叶依次生长 | 树枝的接触阴影有没有贴住木纹 |
| `city` 桌下城市 | 拉链把桌子打开，微缩夜景升起，飞机穿过画面 | 桌面能不能正确挡住位于下方的楼房 |
| `whale` 桌下有鲸 | 先看见鲸影，随后水面破开，鲸鱼跃起再落回水里 | 水下折射、出水轮廓和回落水花能不能衔接 |

代码用 OpenCV 跟踪桌面，在本地通过 OpenGL 渲染网格和着色器，最后交给 FFmpeg 编码。模型由代码生成，不需要额外下载模型、调用生成式视频接口或安装 Blender。

## 开始使用

**先看运行条件**　推荐 Windows、64 位 Python 3.12、有本地图形桌面的 OpenGL 4.3 驱动，系统 PATH 中有 `ffmpeg` 和 `ffprobe`。FFmpeg 需要 libx264 和 AAC。训练模型与云端密钥都不需要。手机负责拍摄，合成在电脑上完成。

### 1　安装 Skill

下载上面的 `desk-vfx.zip` 并解压。将内层含有 `SKILL.md` 的 `desk-vfx` 文件夹放进 `~/.codex/skills/`。自定义了 `CODEX_HOME` 则放进它的 `skills` 子目录。已有同名文件夹时先保留旧版，避免互相覆盖。

也可以下载[完整源代码](https://github.com/DingShengjian-max/desk-vfx/archive/refs/heads/main.zip)，在解压后的仓库根目录运行以下两行。两种方式任选其一。安装脚本只复制清单中的文件，不会安装 Python 包。

```powershell
py -3.12 install.py --dry-run
py -3.12 install.py
```

### 2　检查电脑能不能渲染

在 PowerShell 中进入安装位置，创建独立环境。若设置过 `CODEX_HOME`，把第一行换成你的实际路径。只想用命令行也可以直接进入源码里的 `skills/desk-vfx` 文件夹。

```powershell
Set-Location "$HOME/.codex/skills/desk-vfx"
py -3.12 -m venv "$HOME/.venvs/desk-vfx"
$py = "$HOME/.venvs/desk-vfx/Scripts/python.exe"
& $py -m pip install -r requirements.txt
& $py scripts/desk_vfx.py doctor
```

看到 `Ready for a preview.` 后，重新打开 Codex 会话，附上桌面视频并输入下面这句话。使用独立环境时，把解释器路径一并告诉 Codex。

> 用 $desk-vfx 把我这段桌面实拍做成《桌下有鲸》。先选木纹跟踪，给我看六帧预览。鲸鱼腾空时保留头尾，确认后再导出。用 ~/.venvs/desk-vfx 里的 Python。

### 3　也可以直接运行

把自己的桌面视频放在 `$HOME/Videos/desk/desk.mp4`，或者修改下方前两行。示例数字只适合木纹在画面中央的镜头。请先根据首帧改选区。每次运行用新的输出名称。

```powershell
$job = "$HOME/Videos/desk"
$src = "$job/desk.mp4"
& $py scripts/desk_vfx.py track $src "$job/track01" --roi .21 .31 .68 .75
& $py scripts/desk_vfx.py preview $src "$job/look01" --track "$job/track01" --effect all --anchor .46 .54
& $py scripts/desk_vfx.py render $src "$job/whale01.mp4" --track "$job/track01" --effect whale --anchor .46 .54
```

先看 `track01/check.jpg` 里各个十字是否固定在同一片木纹上，再看 `look01` 里的三张六帧预览。要三个成片，把最后一行的输出改成新文件夹 `"$job/takes01"`，再改为 `--effect all`。输入有原声时默认保留第一条音轨，`--mute` 可静音。没有自动配乐或自动拟音。

## 怎样拍得更稳

用手机绕有纹理的桌面慢慢走一小段。保持焦距和曝光不变，让画面始终能看到同一块木纹。选区要避开桌外背景、手、笔记本电脑和镜面反光。给模型上方留些空间。

处理一条连续、恒定帧率、方形像素的 SDR 镜头。新手建议从十几秒的 720p 或 1080p 视频开始。渲染保留输入分辨率、帧率和时长。换了构图要重新选区。复杂前景遮挡、剧烈变焦、滚动快门和显著反光可能导致滑动，需要另做遮罩、校正或重新拍摄。

- [操作手册](skills/desk-vfx/references/workflow.md) 介绍坐标、焦距、缩放和各项参数。
- [跟着原片复现](skills/desk-vfx/references/original.md) 给出手持实拍的六点选区和各效果的专用参数。`--tutorial` 只用于同一镜头和原始构图。
- [合成原理](docs/compositing.md) 解释木纹、投影、接触阴影、开口和水面之间的关系。

## 测试与贡献

使用已装好依赖的解释器在仓库根目录运行。默认测试覆盖安装、跟踪、网格及音画同步。本机图形环境下可再打开显卡测试。

```powershell
& $py -m unittest discover -s tests -v
$env:DESK_VFX_TEST_GL = "1"
& $py -m unittest discover -s tests -v
```

反馈问题时请说明系统、显卡、输入规格、运行命令和第一段错误信息。先移除私人路径等信息。无需公开自己的原视频。

## 来源与许可

本项目把作者三条桌面实拍短片的独立 Python / OpenGL 制作流程整理为一个可复用的 Skill。GitHub 也有使用 Blender Cycles 的相关作品，例如 [branch-revival](https://github.com/KyrieAI-Lab/branch-revival)。本项目的代码和模型来自这三条短片自己的制作工程。

代码、着色器及配套文字采用 [MIT 许可证](LICENSE)。作者拍摄的视频、实拍截图和演示成片单独保留权利，详见[媒体说明](docs/media.md)。
