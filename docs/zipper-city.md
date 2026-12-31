# 我的桌子被拉开了

手机拍一段桌面，拉开金色拉链，露出下面的夜景。试做的时候我发现，第一张图里拉链右端搭到了电脑上。碰到这种情况，告诉 AI 往哪儿挪、什么别动就行。

![同一张桌子，拉链刚打开、城市升起和合拢后的小黄车](zipper-city.jpg)

## 先发这句

把视频放到工作区。教程用的文件名是 `桌面.mp4`，换成自己的文件名就行。用能联网、能读写本地文件并运行命令的 AI 助手。下面每段可以单独复制。

```text
去 GitHub 下载这个 Skill，解压到当前工作区。读一下 zipper-city/SKILL.md，帮我看看这台电脑能不能跑。缺什么、怎么装，先告诉我。
https://github.com/DingShengjian-max/desk-vfx/releases/download/city-v1.0.0/zipper-city.zip
```

如果助手不能联网，也可以自己取 [zipper-city.zip](https://github.com/DingShengjian-max/desk-vfx/releases/download/city-v1.0.0/zipper-city.zip)，解压后把 `zipper-city` 文件夹和视频放在一起，再让它读 `zipper-city/SKILL.md`。首次使用时按提示检查 Python、FFmpeg 和显卡。建议 Windows、Python 3.12、带 ffprobe 的 FFmpeg、桌面 OpenGL 4.3 或更高版本。

## 桌子要怎么开

```text
用「桌面.mp4」做《我的桌子被拉开了》。在桌面中间装条金色拉链，从左往右拉。拉到哪儿，桌面就开到哪儿。镜头在动，拉链得贴着木纹走。楼先别往上冒，让我看一眼底下的街。等拉链全拉开了，楼顶再慢慢升上来。先出六张预览图，告诉我存在哪儿，先别导出。
```

先看第一张，拉链两端有没有碰到桌边或电脑。再看第二、三张，拉链下面能不能看见街。第四、五张用来看楼顶和飞机，第六张看桌面收尾。

## 只改位置

![第一张预览的前后对照。左边拉链压到电脑，右边留出了空隙](zipper-city-fix.jpg)

```text
看第一张，拉链右边搭到电脑上了。整条往左挪一点，跟电脑之间留条缝。长度和角度都别动，再给我看一版。
```

换一张桌子，位置也得跟着换。比如桌子上有个杯子，就把参照物改成杯子。如果你的拉链已经放得很合适，直接往下走就好。

## 确认后另存

```text
就用刚才这版。跟原片一样长，保留原声，不加配乐。另存为「我的桌子被拉开了.mp4」，别覆盖原片。
```

这里的街道、楼顶、飞机和黄车都属于同一段预设动画，时长随输入视频等比变化。换个机位可以重选木纹区域、挪动开口、转方向和改大小。另改剧情、逐栋调出场时间等需要改代码。教程里的拉链声、喇叭声和旁白是剪辑时另配的。

## 后面的脚本怎么跑

[Skill 入口](../skills/zipper-city/SKILL.md) · [摆位说明](../skills/zipper-city/references/placement.md) · [源代码](../skills/desk-vfx/scripts/city/) · [示例媒体权利](media.md)

仓库里的两个 Skill 共用渲染脚本。想从仓库自己打包，在仓库根目录运行 `python build_city.py --output zipper-city.zip`。发布包可单独使用。完整实拍视频和录音没有随项目发布。
