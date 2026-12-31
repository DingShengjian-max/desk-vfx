---
name: zipper-city
description: "把实拍桌面合成《我的桌子被拉开了》。适用于金色拉链拉开木桌、桌下街道亮起、微缩城市升起，以及调整拉链的位置、角度和大小。Use for tabletop zipper-city VFX and preview revisions."
---

# 我的桌子被拉开了

用 Desk VFX 的 `city` 场景做实拍合成。解压独立包后直接读取 `zipper-city/SKILL.md`。所有素材处理在本机完成，原片、旧预览和成片分别保存。

## 先找对脚本和镜头

- 独立包以本文件所在的 `zipper-city` 为运行目录。源码仓库中没有随附脚本时，到相邻的 `../desk-vfx` 运行同一组命令，入口为 `../desk-vfx/scripts/desk_vfx.py`。若两处都没有，检查是否只下载了一份说明文件。
- 使用同一个 Python 环境运行 `python scripts/desk_vfx.py doctor`。需要 64 位 Python（推荐 3.12）、`requirements.txt` 中的包、带 ffprobe 的 FFmpeg 和桌面 OpenGL 4.3。缺依赖时列出缺项与装法，尊重用户对安装的要求。若用户只要自检，到此为止。
- 选用户指定的视频。看开头、中间和末尾，找一块始终可见的木纹，避开电脑、手、强反光和桌沿。需要连续镜头、恒定帧率、方形像素与 SDR。需要转码时另存副本并用副本跟踪。效果不会自动处理手或电脑对拉链的遮挡。

## 把要求落到画面里

“从左往右拉开，先看见街，再让楼顶冒出来”选 `--effect city`。这段动画会随输入时长等比例播放，包含飞机掠过、拉链合上和小车留在桌面。指定几秒开合、删掉飞机或换楼宇造型涉及额外制作。遇到这些要求，先说明现成场景能做到哪一步。

按实拍重新设定下面的路径和参数。`work` 代表已有的项目目录，运行时建议换成绝对路径。各次输出均用新名字。用户自己的桌面不要套用 `--tutorial`。

```sh
python scripts/desk_vfx.py track "work/桌面.mp4" "work/track01" --roi .22 .35 .65 .73
python scripts/desk_vfx.py preview "work/桌面.mp4" "work/look01" --track "work/track01" --effect city --anchor .47 .53 --angle -12 --scale .86
```

查看 `track01/check.jpg` 的辅助十字是否跟住同一片木纹。滑动时重选区域，另建轨迹。手持镜头不要用 `--static`。斜桌面可用 `--polygon` 沿桌内纹理区顺序给出至少三对坐标。

给用户看 `look01/city.jpg` 里的六帧预览，写明图片路径。重点看拉链两端、最高楼顶和小车落点。无法读图时请用户指出哪张图哪里需要改。用户说“先看预览”或“我看完再出片”，就停在这一步。

## 根据反馈修正和交付

修改前读取上次的 `report.json`。如“只往左挪，长短和角度别动”，只减小 `--anchor` 的 X，锁定原来的实际缩放和旋转，复用同一条轨迹，另出一版六帧图。具体看[摆位与改稿示例](references/placement.md)。

用户选定版本后，或已明确要求直接出片且预览检查通过，用选定的参数导出。下例演示把 X 从 .47 改为 .40 后的版本。

```sh
python scripts/desk_vfx.py render "work/桌面.mp4" "work/桌下城市.mp4" --track "work/track01" --effect city --anchor .40 .53 --angle -12 --scale .86
```

默认保留原片第一条音轨并编码为 AAC。无音轨时输出静音，`--mute` 会去除全部原声。程序不会自动加拉链声、音乐或单独去掉原片里的配乐。检查成片能否完整解码，核对时长、音轨和关键画面，交付实际路径。
