# 取景与表面处理

## 把要求落到场地

按需要在工作稿中记下以下内容。能从图和上下文推断的部分直接填，只把关键冲突交给用户决定。

- 场地用世界范围和基准地坪表示。分清主楼外墙、室内净宽、挑檐和环境各占多少格。对照 `Build` 的顺序为 X 宽、Y 高、Z 深。
- 把朝向写成一句能现场核对的话。例如从南街向北看，西侧是书报亭，东侧是花架。反打镜头时左右会互换，改机位后复核。
- 每张参考图负责具体问题。平面图给柱网，街景定天际线，室内照定采光。把不可移动的构件、禁用材料和可发挥区域分别标在图上。指定某张图只参考氛围时保留自己的平面布局。
- 先选玩家从哪里来、去哪里、哪些区域一定要经过。把关键节点分配给 `route`，把连续的窄路、楼梯或边缘线交给 `walk`。详见[指定路段与墙基复查](toolkit.md#指定路段与墙基复查)。

## 让方块本身有层次

先做可读的轮廓与厚度。从侧方看窗台、梁端和屋面下缘的前后关系。让门窗后有可辨认的空间，灯具在存档中有支撑，布置家具以后再走一次路线。实际游戏中需要亮起来的地方要放真实光源。

大墙先留平静的主色区，再沿落水口、墙脚或修补处安排成片近色。屋面两坡分开处理，保护屋脊、天窗与指定花纹。小体量上手排几格通常更好。需要在重跑时保留斑块位置，可在主体完成、特殊构件落位前调用以下工具。

```python
from architect import weather

n = weather(b, (2,1,6), (22,9,6), "stone_bricks", "mossy_stone_bricks",
            strength=.4, fade=4, drips=[(5,6),(19,6)], seed=17)
```

- 两端为全局格坐标，包含边界。只替换范围内指定 ID，连内侧和被覆盖的同类块也会处理，故宜指定窄带或单侧墙面。输入两个不带状态的同类材料，支持属性兼容的完整方块、楼梯、半砖和墙。保留原来的朝向、上下半部和水浸等状态。优先选物理行为相近的材料。
- `strength` 为 0 到 1 的倾向，非固定比例。低处影响从范围下边界起，在 `fade` 格内衰减。`drips` 为可选的世界 XZ 列，适合各自有落水点的墙段。坐标与 `seed` 决定斑块，相同高度基准下分段调用可接续。
- 返回替换格数，报告的 `weathering` 记录各次操作。后画的装饰可能覆盖它们，最终材料统计看 CSV。用户限制材料时先核对两种方块都获准使用。单改 `b.colors` 只影响预览。

## 一张看全貌，一张看构造

以下机位来自[河岸书店](../scripts/examples/river_bookshop.py)，用自己的尺寸和视线替换坐标。

```python
b.shot("cover", (36,7.9,65), (20.5,12.35,22), 61,
       left_right=((19,10,32),(32,11,31)))
b.shot("detail", (20.5,4.15,28), (20.1,4.6,16), 91)
```

- 两个名字各可用一次，互相独立。`eye` 和 `target` 与 `camera` 一样指向方块中心坐标，最后一个数是水平视场角。固定 16:9。单独请求 `--views cover`、`--views detail` 或与原有视图混用。主图可用场外镜头，玩家视角在可站点取景。
- 可选 `left_right` 是两个必须按画面左右出现的实际方块。检查非空气、相机前方、投影在画内和次序。报告 `shots` 的 `screen_xy` 以左上为 (0,0)，右下为 (1,1)。声明不符会使验收失败。仍需目视确认标志物身份、遮挡、完整轮廓和留白。
- 封面先保住主体与地面联系，再检查屋脊、树冠、前景和边缘。近景选能看见材料交接或室内用途的位置。玻璃后看不清时，检查窗后实际家具、光源和玻璃层数。轮廓或构件错了回设计里修，同一视角复拍。

## 日景与暮景

普通预览沿用 NumPy 和 Pillow。想检查侧光、灯位、阴影和倒影时，可选用 `--studio day` 或 `--studio dusk`。需要可创建独立上下文的 OpenGL 3.3 驱动和 Python 包 `moderngl`。先检查当前任务环境，缺包时用任务内虚拟环境。以下 PowerShell 示例在工作目录运行，已有环境可复用。

```powershell
$S = Join-Path $HOME '.codex/skills/minecraft-architect'
python -m venv --system-site-packages work/preview-env
$py = 'work/preview-env/Scripts/python.exe'
& $py -m pip install numpy pillow moderngl
& $py -B "$S/scripts/build.py" "$S/scripts/examples/river_bookshop.py" --name shop --out work/test --draft --formats world --views iso,cut,cameras,cover,detail --studio day
& $py -B "$S/scripts/build.py" "$S/scripts/examples/river_bookshop.py" --name shop --out work/final --formats world,schem,litematic --views cover,detail --studio dusk
```

- 默认草稿宽 800、每像素 4 次采样，正式图宽 2560、24 次采样。`--width` 范围 240 至 3200，`--samples` 范围 1 至 256。剖切和分层始终走 CPU，报告 `views` 记录每张图的方式。两种光照用不同目录。照明选项只控制预览，世界时间按存档设置。
- 按实际方块逐格计算可见面、直射阴影和邻近灯光。内置的是程序纹理和简化形状，密集灯位会抽样，透明材质、叶片、反射及间接光均近似。说明为“方块数据渲染，程序材质”。不能据此宣称实机、原版贴图或 Blender 效果。
- 显存、尺寸或驱动不适用时，改用小分区试拍或去掉 `--studio` 和 `--samples` 用 CPU 出图。不要为预览改动游戏目录。看过主图和细节后，与同次导出的 `verified_files` 一起核对。
