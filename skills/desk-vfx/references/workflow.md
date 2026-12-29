# 从拍摄到导出

## 运行环境

推荐用 64 位 Python 3.12、支持 H.264 和 AAC 的 FFmpeg（需含 `ffprobe`）以及带桌面 OpenGL 4.3 的显卡驱动。主测试平台是 Windows。程序要创建隐藏的图形上下文，无显示环境、部分远程桌面以及只提供 OpenGL 4.1 的平台可能无法出图。跟踪步骤可单独在 CPU 上运行。模型、着色器与跟踪代码都在本地，不需要云端渲染或模型密钥。

下列 PowerShell 命令在**包含 SKILL.md 的文件夹**执行，虚拟环境放在用户主目录。已配置其他解释器时，改用同一解释器完成安装和运行。安装依赖时才需要从包源下载。

```powershell
py -3.12 -m venv "$HOME/.venvs/desk-vfx"
$py = "$HOME/.venvs/desk-vfx/Scripts/python.exe"
& $py -m pip install -r requirements.txt
& $py scripts/desk_vfx.py doctor
```

`doctor` 会列出 Python 包版本、FFmpeg 编码器以及 OpenGL 驱动信息。最后应显示 `Ready for a preview.`。更换图形驱动或 Python 环境之后重新检查。

## 先拍一段容易跟踪的画面

1. 选带细节的哑光桌面。靠窗的侧光能让接触阴影更自然。让明暗在整个镜头里尽量保持一致。
2. 横拍或竖拍都可以，先试 720p 或 1080p，固定焦距、曝光和白平衡。缓慢绕拍十几秒，让首帧的一片纹理始终可见。给树梢、楼顶、鲸鱼留出上方空间。
3. 平面跟踪不理解手部或前景物体。手指挡住模型、桌面强反光或移动物体占满选区时，需要另做遮罩或换一段镜头。
4. 单个视频流、恒定帧率、方形像素、标准动态范围，宽高为偶数且短边至少 120 像素。手机的可变帧率和 HDR 转换见[排查说明](troubleshooting.md)。

## 三步复用一条轨迹

将下方 `$job` 改到自己的素材文件夹。下例的选区只是起点，先看画面再定参数。所有输出文件和目录须为新名字。可以使用带空格或中文的路径。

```powershell
$job = "$HOME/Videos/desk"
$src = "$job/desk.mp4"
& $py scripts/desk_vfx.py track $src "$job/track01" --roi .21 .31 .68 .75
& $py scripts/desk_vfx.py preview $src "$job/look01" --track "$job/track01" --effect all --anchor .46 .54
& $py scripts/desk_vfx.py render $src "$job/whale01.mp4" --track "$job/track01" --effect whale --anchor .46 .54
```

若三种效果都要导出，将最后一条换为下列命令。用 `--mute` 可去除**整个输入音轨**。

```powershell
& $py scripts/desk_vfx.py render $src "$job/takes01" --track "$job/track01" --effect all --anchor .46 .54 --mute
```

| 输出 | 怎么检查 |
| --- | --- |
| `track01/check.jpg` | 首尾和四个中间时刻。投影十字应跟住木纹。固定机位模式直接给出原帧。 |
| `track01/motion.npy` | 每帧一张从首帧到当前帧的 3 × 3 平面变换矩阵，按输入文件校验值复用。 |
| `track01/report.json` | 分辨率、帧率、选区和跟踪统计。残差描述参与拟合的点之间的一致性，不能推断绝对三维误差。 |
| `look01/*.jpg` | 每个效果六帧，取样时机各自独立。查看尺度、光线、穿帮和构图。 |
| `look01/report.json` | 记录每个效果的摆放参数及实际缩放系数。 |
| `takes01/*.mp4` | H.264、yuv420p、BT.709，保留输入帧数和帧率。若有原声，默认取第一条音频转码为 AAC。 |

## 调整画面

| 参数 | 用法 |
| --- | --- |
| `--roi X0 Y0 X1 Y1` | 首帧左上、右下，四个数均为 0～1 的比例。默认区域为 `.12 .28 .88 .82`。 |
| `--polygon X0 Y0 X1 Y1 X2 Y2 …` | 依次绕桌面同一平面取至少三个点。避免边界交叉。坐标同上。 |
| `--static` / `--track 文件夹` | 固定相机或复用轨迹。与前两种选区方式四选一。 |
| `--anchor X Y` | 首帧效果中心，默认 `.5 .585`。X 往右增大，Y 往下增大。 |
| `--scale` | 在 0.08～3 内直接指定大小，1 为模型基准尺寸。未填时尝试为整段选择同一个尺度，剧烈运镜下可能出框。 |
| `--angle` | 绕桌面法线旋转的角度，正值令模型的右端转向桌面远端。 |
| `--tilt` / `--roll` | 首帧俯角默认 39°，向下垂直为 90°。顺时针画面滚转默认 0°。 |
| `--focal` | 以像素为单位的焦距。默认约为长边的 0.87 倍。 |
| `--quality draft` | 跳过超采样和快门模糊，加快构图测试。成片默认 `final`。 |
| `--pattern bloom` / `--seed 7` | 只改植物。生长一路铺开并保持，或以非负整数更换随机细节。默认 `original` 使用原片变化节奏。 |
| `--tutorial` | 仅用于原教程镜头。启用其六点选区与每个模型的预设。显式传入的摆放参数优先。 |

算法在首帧选定的桌面上寻找稳定纹理，通过光流跟踪、随机采样剔除离群点，再估计平面单应性。用假设的首帧焦距和朝向构造逐帧投影。模型沿同一桌面运动。该方法适合单平面，无法恢复房间里所有物体的真实深度。三条动画均按原片帧数等比例伸缩，短镜头动作更快。
