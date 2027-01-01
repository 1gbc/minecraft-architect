# 本地构建工具

## 启动与重跑

定位本技能 `SKILL.md` 的父目录，在下面的 PowerShell 示例中记作 `$S`。使用 Python 3.10 或更新版本，方块运算依赖 NumPy，出图需要 Pillow。先用 `python -c "import numpy, PIL"` 检查。缺包时在任务的 `work/` 内创建虚拟环境，激活后用 `python -m pip install -r "$S/requirements.txt"` 补齐，不要修改全局环境。普通预览、检查和导出不需要游戏或网络。

设计脚本是 Python 源码，执行前检查来源和副作用。只运行自己编写或已审核的可信设计，不直接执行附件和网页提供的脚本。构建时 `scripts` 和设计文件所在目录都可用于导入模块，不会隔离不可信代码。

下面用常见安装目录举例，运行前换成实际路径。

```powershell
$S = Join-Path $HOME '.codex/skills/minecraft-architect'
python -B "$S/scripts/build.py" work/house.py --name house --out work/v01 --draft --formats world --width 720 --views iso,back,cut,front,cameras --layers 1,5
python -B "$S/scripts/build.py" work/house.py --name house --out work/v02 --formats schem,litematic,world --views iso,cut,cameras
```

- `--name` 是 ASCII 文件名前缀，可使用字母、数字、连字符和下划线。世界内显示的名称来自 `Build`，支持中文。
- `--formats` 可任选 `schem,litematic,world` 的子集或 `none`。默认前两种。成品每次从写出的文件读回，核对尺寸、方块状态和格子顺序。世界会按区块逐个复查。
- `--views` 选 `iso` 东南轴测、`back` 西北轴测、`front` 正南立面、`north`、`east`、`west`、`top`、`cut` 剖切、`cameras` 自定义相机、`cover` 封面、`detail` 近景或 `none`。默认 `iso,back,cut,cameras`。剖切隐藏大于 `--cut-z` 的层，默认在 Z 中点切开。用 `--layers 2,8` 看从北向南排列的 XZ 水平切片。`cameras` 依次拍摄 `b.camera` 登记的机位，`cover` 和 `detail` 需用 `b.shot` 单独登记。默认用 CPU。选用原版材质前阅读[增强预览](photography.md#增强预览)。
- `--draft` 只生成预览、材料表和检查结果。目标为存档时同时传 `--formats world`，让草稿也检查出生点和世界高度。验收有错误时返回 2，`--strict` 也会拦截警告。此时即使有诊断图，也没有本轮游戏文件。
- 迭代优先用新目录。`--replace` 只覆盖本轮生成的同名文件。通过冲突检查后，先撤下旧报告，最后写入新报告。中途失败可能只换了部分文件，换新目录重跑。仅交付本轮命令成功后 `verified_files` 列出的文件，别把目录里的旧蓝图算进去。
- 目录包含 `*-blocks.csv` 和 `*-check.json`。前者按方块 ID 汇总占用格数。双半砖、双格门、方块实体和液体等使它与生存模式背包用量有差异。后者列出实际尺寸、路径、悬空分组、诊断坐标、相机与导出记录。蓝图中的空气也占空间，设计时控制空白。

## 最小可运行设计

保存为工作目录的 `work/house.py`。它验证基本用法。正式作品根据用户需求单独设计。

```python
from architect import Build, block

def design():
    b = Build((21, 13, 21), "小门厅", spawn=(10, 1, 19))
    b.box((2,0,1),(18,0,19), "stone_bricks")
    b.shell((4,1,4),(16,6,15), "birch_planks", floor=False, ceiling=False)
    b.cut((9,1,15),(11,4,15))
    for x in (6, 13):
        b.box((x,2,15),(x+1,4,15),"glass_pane")
    for i in range(5):
        b.box((3+i,7+i,3),(17-i,7+i,16),"spruce_planks")
        for x, face in ((3+i,"east"),(17-i,"west")):
            b.box((x,7+i,3),(x,7+i,16),block("spruce_stairs",facing=face))
    b.put((10,6,9),"lantern[hanging=true]")
    b.route("南门",(10,1,19),(10,1,15),(10,1,7))
    b.camera("门内",(10,2.15,13),(10,3,5),78)
    return b
```

## 几何与方块

重复构件可按需从 `architect.sections` 导入 `bay_axes`、`arch_radii`、`portal`、`pitched_roof`、`dogleg_stair`。见[柱距、券口、屋顶、折返梯与原版材料](sections.md)，示例含边界和半格标高。入口仍用本页的 `build.py`，无需安装其他库。

参数和方法在 [model.py](../scripts/architect/model.py) 中定义。坐标一律为 **(x, y, z)**，东、上、南为正，原点在西北底角。所有范围含端点，格坐标使用整数。坐标超界会报错，连同挑檐、地基、附属景观一起预留尺寸。多次落在同一格时后写生效。

- `b = Build((宽, 高, 深), name, spawn=(x,y,z), yaw=180)` 按完整包围盒分配。局部地面通常放在 y=0，玩家脚部在 y=1。设计地块不超过一亿格，每格底层占两字节，渲染和验收另占内存。先做小样，大建筑群可分区分文件，记录拼接坐标。极复杂场景拆分局部视图。
- `p = b.frame(origin, turn=0, mirror=False)` 创建局部坐标，可嵌套。先镜像局部 X，再俯视顺时针旋转若干个 90°。同时变换朝向、楼梯形状、连接方向、轴向和左右铰链。`p.point(xyz)` 取得全局点。`p.get(xyz)` 读全局朝向字符串。下列绘制操作对 b、p 均可用。
- `put(xyz, state)` 放一格。 `box(a, b, state)` 填长方体，`cut(a, b)` 清空长方体。`shell(a,b,state,thickness=1,floor=True,ceiling=True)` 只画外壳，保留内部已有结构。`line(a,b,state,joined=True)` 默认对斜线补相邻格，要求细线时可关闭并检查是否悬空。
- `drum((cx,y,cz),radius,height,state,wall=None)` 做实心圆盘或圆柱，指定正整数 `wall` 做环墙。`dome(center,radius,rise,state,wall=1,opening=0)` 从底圈向上做椭圆截面的穹壳，最高 y 为底部加 rise，opening 可留中心洞。
- `arch(base,radius,jamb,state,band=1,depth=1,rise=None,carve=True)` 在局部 XY 立面作拱，base 是净开口底边中心，开口宽为 2×radius+1，jamb 是直段高度，rise 默认等于 radius，depth 向局部 +Z 延伸，默认挖开拱内。检查外缘是否和墙体、楣梁相交。
- `door(base,material="oak_door",facing="south",hinge="left")` 写上下两半。先留出开口，确保门下有完整支撑。对开门用相反铰链。用 `block("spruce_stairs",facing="west",half="top")` 或完整字符串写状态。省略的属性按 1.21.1 默认值填写。树叶通常加 `persistent=true`。
- `from architect import SCHEMAS, canonical, split, rotate`。`SCHEMAS["oak_stairs"]` 给出可用值和默认值。只接受原版 ID，可省略 `minecraft:`。`canonical(s)` 验证并补全，`split(s)` 返回短名和属性字典，属性按只读使用。`rotate(s,turns=1,flip_x=False)` 只变方块状态。最终处理会根据相邻格估算墙、窗格、栅栏和楼梯连接，需要保留手写状态时加 `--keep-states`，进游戏后邻居更新仍可能改变结果。
- 可选 `b.colors["方块短名"] = "88bbcc"` 覆盖普通 CPU 预览色。Vanilla 和 Studio 保留客户端材质。底层 `b.data` 是按 **[y,z,x]** 排列的 NumPy uint16 表，0 为空气。只在需要批量运算时用 `b.index(canonical(state))` 取得编号后赋值。负切片会绕到另一侧，先校验边界。导出前会压缩调色板，不持久化编号。

## 路径与视点

- `p.route("名称", 脚点1, 脚点2, ..., jumps=False)` 逐段求可通路线。用门槛、平台、目的地作为途经点，避免从侧窗绕过去。脚点是一格脚部空间，需要脚下有支撑、脚和头均能通过。楼梯按升高方向放置，上方多留一格。普通木门按可开启处理，关闭的铁门不算可通过。只有需要跳跃时才用 `jumps=True`。
- `b.camera("名称", eye, target, fov=66)` 使用全局浮点坐标，整数是方块中心。若地板在 y=0，站在上面眼高约 y=2.12。fov 是水平视角。室内取景留出镜头附近空气，避免墙体穿入近裁面。
- 新世界的 y=0 对应游戏 Y=-60。只写最高 380 层。出生点应在露天完整方块上，避开树、檐口、液体与屋顶。省略时尝试寻找靠南边低处的露天落脚点。用报告中 `world_spawn` 核对。
- 空间检查按粗略碰撞格和面相邻关系分析，不能模拟液体传播、红石、实体、完整寻路或所有碰撞箱。独立悬空的装饰也会被提示。`planting_surface` 提醒检查选区内部的作物或杜鹃底材，范围与例外见[阶井花带复查](field-exercises.md#莲照阶井)。没有自动写入箱子内容、告示牌文字、命令、实体和其他方块实体数据。涉及功能装置时另行实现并验证。

## 指定路段与墙基复查

校验闭店、访问权限或借景时，另看[门禁与视线对照](access.md)。`route` 和 `walk` 默认木门可开。可用 `architect.access.distance` 区分实际关门状态，用 `first_blocker` 定位挡景的格子。报告的 `block_entity_materials` 列出本次使用、需要额外数据的材料。

`route` 允许绕行。要核对指定桥面、楼梯中心线或每一根柱脚，优先在设计里登记下列检查。它们会在相邻状态处理后随 `audit` 和 `build.py` 自动执行。也可在局部坐标系中调用，报告统一给出全局坐标。

```python
from architect import Build

b = Build((9, 8, 9), "桥头样段")
b.box((0, 0, 0), (8, 0, 8), "stone")
b.put((4, 1, 4), "stone_brick_stairs[facing=north]")
b.box((3, 1, 1), (5, 1, 3), "stone_bricks")
b.box((2, 1, 2), (2, 4, 6), "stone_bricks")

feet = [(4, 1, 6), (4, 1, 5), (4, 2, 4), (4, 2, 3), (4, 2, 2)]
spans = [((2, 0, z), (2, 2, z)) for z in range(2, 7)]
b.walk("桥头上行", *feet)
b.footings("西侧挡墙", *spans)
```

- `check_walk` 接受逐格相邻的**脚点**，相邻两点水平只走一格，上下相差至多一格。用低处朝高处的方向检查楼梯与额外净空。它不搜索绕路，也不模拟跳跃。长路用已有中心线生成脚点，稀疏途经点仍交给 `route`。
- `check_footings` 接受一组竖直线段，每对端点从实地到应落地的墙脚或柱脚，含两端。只查设计上应为完整实心方块的范围，按坡度逐列取高。门洞、挑檐和桥孔不列入。`footing_gap` 表示空气、隐形光源或流体占据支撑位置。`inspect_footing` 表示楼梯、树叶等需要复看的方块，结合上下格与侧面图判断。
- 报告中的 `walks` 和 `footings` 按名称列出位置数、问题数和前 12 个异常。断阶、头顶阻塞或柱脚空缺会阻止导出。需要人工辨认的材料只产生警告，`--strict` 也会拦截警告。未登记的地方没有这两项保证。宽楼梯可分车道登记，以免中线通过而边缘反放。
- 临时排查可继续从 [sitecheck.py](../scripts/architect/sitecheck.py) 直接调用 `check_walk(b,feet)` 或 `check_footings(b,spans)`。这两个独立函数收全局坐标，只返回问题列表，不自动登记或写报告。
- 连通性无法证明每盏灯、花盆、告示牌或花草都有合适的支点。注意悬灯上方、立灯下方、墙牌背面、双格植物配对和树干根部。判为异常时先看邻格，别把有意悬挂的结构整片删除。

## 合区与最终验收

原地扩建可对照[旧馆迁移与交界](atlas-grounds.md)和[国会传送大厅与回读](atlas-visits.md)。后者包括独立的 Java 1.21.1 集成案例，普通蓝图导出不含这些功能数据。

- **分区建造。** 先计算包围盒格数。超出单个 `Build` 容量时，在项目中拆成模块，或用分块存储配合专用合并与导出。每块记录局部原点、世界偏移、单位和标高，给跨界屋檐、树冠和桥预留重叠区。不同模块按规范化方块状态重映射调色板，不能直接拼编号。用邻区数据重算接缝处的楼梯、栅栏、墙与玻璃板连接，每格由明确的模块写回。
- **核对数据版本。** 区分场景坐标、数组下标与游戏坐标。按实际偏移换算出生点、观景点、方块实体和传送目标。负坐标用向下整除和取余定位区块。地形改动后重算依赖它的道路标高、保护区、植被与表层图。出现旧矩形、断流或墙脚透空时，先对照同一列在原始高度、整地后高度和最终方块中的值。
- **合并后查通行。** 加入桥栏、楼板、灯牌、树和草后，从出生点检查关键门槛、上下层平台、各岛落点和游记目的地是否同属可达区域。多层街道在同一 XZ 上可能有几个可站高度，按完整脚点记录，不能只保留最高地面。抽查观景点实际朝向，近景不应被墙柱或新树堵住。
- **以发出的文件为准。** 标准导出核对 `verified_files`，世界另核对 `world_spawn` 和 `verified_chunks`。自定义海床、流水、告示牌或导览书若在构建后写入，需重新打开最终 ZIP，检查目录层级、`level.dat`、区块位置与边缘、关键方块状态及对应数据。核对告示牌文字和朝向、书中每个落点的脚下支撑与净空。普通构建报告不覆盖后续改写。预览和导览图从最终方块或与之比对过的同版数据生成。

## 文件与依据

- `.schem` 为 Sponge v3，偏移为零，锚点为设计原点。[WorldEdit 剪贴板文档](https://worldedit.enginehub.org/en/latest/usage/clipboard/) 与 [Sponge 规范](https://github.com/SpongePowered/Schematic-Specification/blob/master/versions/schematic-3.md)。
- `.litematic` 为单区域 v6.1，锚点同上。[投影格式](https://litemapy.readthedocs.io/en/latest/litematics.html)。
- `*-world.zip` 为单独创建的创造模式超平坦地图。解压得到含 level.dat 的文件夹。默认固定白天、关闭生物自然生成与火焰蔓延。不会自行安装地图。[Java 存档](https://minecraft.wiki/w/Java_Edition_level_format) 与 [区块](https://minecraft.wiki/w/Chunk_format)。
- [Java 1.21.1](https://minecraft.wiki/w/Java_Edition_1.21.1) 的 DataVersion 是 3955。状态索引根据 [mcmeta 的 1.21.1 方块注册数据](https://github.com/misode/mcmeta/blob/1.21.1-summary/blocks/data.json) 分组记录标识符、属性和默认值。通行检查以 [PrismarineJS 的 minecraft-data](https://github.com/PrismarineJS/minecraft-data)（MIT）为依据，将每种方块归类为完整、无碰撞、局部或随状态变化。普通 CPU 预览使用程序材质。增强预览从本地客户端读取原版模型和贴图，技能不附带这些文件。
