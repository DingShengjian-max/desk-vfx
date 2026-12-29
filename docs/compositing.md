# 从木纹到鲸鱼

先看[同一机位的四格对照](../skills/desk-vfx/references/example.jpg)。把视线放在右侧电脑旁边的木纹上。手机转了一个角度，模型的落点也必须跟着这条木纹走。

## 第一步　找回桌面的运动

在首帧沿木纹圈一个多边形。电脑键盘比桌面高，远处的背景比桌面远，这些位置和桌面有不同的视差，不能混在一个选区里。程序强化局部纹理，用金字塔光流寻找匹配点，再通过 RANSAC 选出符合共同平面变换的点集。

把首帧一点写成齐次坐标 `p = (x, y, 1)`。第 i 帧的映射为 `q = Hᵢ p`。把前两个数分别除以第三个数，就得到这个点在第 i 帧的像素坐标。`Hᵢ` 是 3 × 3 矩阵。它足够描述桌面上位置的变化，描述离开桌面的鲸鱼还要补上高度。

实际检查时，盯住投影十字下方一条有辨识度的木纹，来回看开头、中间和尾段。十字漂了就先修跟踪，调整模型尺寸无法修复这个误差。

源码位置为 [tracking.py](../skills/desk-vfx/scripts/tracking.py) 中的 `track` 和 `_Reference.refine`。

## 第二步　把模型立起来

给定首帧的近似焦距、俯角、滚转角和落点，在桌面上定义两个方向。根据每帧的平面变换重新求这两个方向在相机坐标里的位置，再取叉积，得到桌面向上的方向。相机解算会轻微平滑这个最容易抖动的方向。模型用逐帧的 3 × 4 投影矩阵画到实拍上。

真实世界里的桌宽和模型尺寸很难只用一张图确定。这里把尺寸作为创作选项。`--anchor` 调整首帧落点，`--scale` 调整相对大小，`--angle` 把它沿桌面旋转。整条片子沿用同一个尺度。

源码位置为 [tracking.cameras](../skills/desk-vfx/scripts/tracking.py) 和 [effects.plan](../skills/desk-vfx/scripts/effects.py)。

## 第三步　让三种模型分别和桌面发生关系

### 枯木逢春

沿树枝中心线扫过一串不断收细的截面，生成树干和分枝。苔藓和蕨叶共享一条生长进度曲线，叶片有额外的展开延迟。画面分为底片、阴影和植物。先按阴影强度压暗木纹，再合成带透明度的枝叶。靠近桌面的阴影更实，这样树枝才有重量。

入口为 [botany.py](../skills/desk-vfx/scripts/botany.py)、[renderer.py](../skills/desk-vfx/scripts/renderer.py) 和 `effects.plant_passes`。

### 桌下城市

拉链头移动，两个边缘随之分开。把桌板当作有深度的遮挡面，开口外保留木纹，开口里允许绘制桌下景物。先看到低处的街道和灯光，随后楼顶升过桌面。检查拉链齿、楼顶和桌板之间谁先遮住谁，比单独看楼房更容易发现合成问题。

入口为 [city/render.py](../skills/desk-vfx/scripts/city/render.py)、[city/plate.frag](../skills/desk-vfx/scripts/city/plate.frag) 和 [city/seam.py](../skills/desk-vfx/scripts/city/seam.py)。

### 桌下有鲸

桌面的高度定义为水面。先画水下那部分鲸体，再让水面法线扰动采样位置。鲸鱼露出水面的部分单独着色，不再经过水下折射。水花、水滴和泡沫按动作阶段依次加入。后期剪辑时把第一下声音对准鲸头破水，把第二下重音对准回落撞水。

入口为 [ocean/render.py](../skills/desk-vfx/scripts/ocean/render.py)、[ocean/ocean.frag](../skills/desk-vfx/scripts/ocean/ocean.frag) 和 [ocean/spray.py](../skills/desk-vfx/scripts/ocean/spray.py)。

## 第四步　看完整个动作

预览每个主题的六个时刻，然后回放全片。查最低的枝梢、最高的楼尖和鲸鱼腾空时的头尾。检查遮挡和音轨同步。输出时重新解码验证帧数和音轨，输入文件始终保留。
