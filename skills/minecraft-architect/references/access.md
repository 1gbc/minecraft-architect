# 交互、闭店和视线

当题目出现“关门仍可穿街”“外人不能进内院”“进门先见树，转身才见塔”时，在合并完的 Build 上加两次对照。[access.py](../scripts/architect/access.py)只读取现有方块，坐标用全局 XYZ。先按[构建工具](toolkit.md)注册正常 route 和 walk。下面的检查可写在设计末尾，或者在工作目录另写测试，对 `audit(b)` 后的状态再测。保留正常验收。

## 开店和闭店

`distance(b, 起点, 终点)` 以玩家脚点为准。两个端点都必须能站，端点本身受阻会报错。可达时返回最短四向步数，不可达返回 `None`。半砖、楼梯沿用本地近似，不模拟跳跃、潜行、载具或寻路实体。

- 默认把原状态 `open=false` 的门当作关闭。要按原有“木门可以打开”的规则，用 `respect_doors=False`。评估铁门、门禁、活板门、栅栏门、红石或双门的实际开向时另测。开着的门在静态模型里仍简化为通透一格。
- `exclude` 接受一批临时禁用的格子，按指定 X、Y、Z 生效。可把它们放在门口脚部或头部，门洞跨几格就封几格。临时格不成为可踩的台阶。想同时封住多层入口时逐层登记。它不会写回原设计。
- 检查“旅客不经过卧室”“居民可以绕开店铺”等要求时，加一条**正向**和一条**反向**测试。临时封住所有不应使用的门，验证仍可通行。再测公共入口到受保护室内的脚点应不可达。端点本身不能放进禁用区，避免把缺地板误认成隐私保护。

```python
from architect import Build
from architect.access import distance, first_blocker

# 可独立运行的街段。完整故事和转弯点见《一条河街的六次改图》。
b = Build((49, 10, 41), "穿厅")
b.box((0, 0, 0), (48, 0, 40), "stone")
b.box((16, 1, 8), (30, 4, 32), "mud_bricks")
a, c = (14, 1, 20), (32, 1, 20)
assert distance(b, a, c) == 44
b.cut((16, 1, 19), (30, 3, 21))
assert distance(b, a, c) == 18
gate = [(16, 1, z) for z in (19, 20, 21)]
assert distance(b, a, c, exclude=gate) == 44
assert distance(b, a, c) == 18
```

上例取[街区练习](urban.md)的平地一层做比较。两条路线都能走通，但使用体验相差 26 步。走道上摆临时货摊后，重新逐格检查最窄处。

## 看见和到达

`first_blocker(b, eye, target)` 返回两点之间最先挡住视线的格子，无遮挡返回 `None`。两端须在场地内。整数代表格心，与 `camera` 一致。脚点在 (x,y,z) 上的站立眼睛可取 (x,y+1.12,z)。起点格和目标格不参与遮挡，目标处可以放实体景物。把门、树冠、塔顶和水面拆成不同目标，各测一次。

```python
# 接上面街段。先见背巷，加玻璃后还能看见，却需要绕路。
eye, target = (14, 2.12, 20), (32, 2.12, 20)
assert first_blocker(b, eye, target) is None
b.box((16, 1, 19), (16, 3, 21), "glass")
assert first_blocker(b, eye, target) is None and distance(b, a, c) == 44
b.put((16, 2, 20), "mud_bricks")
assert first_blocker(b, eye, target) == (16, 2, 20)
```

玻璃、玻璃板及普通染色变体可透视，遮光玻璃不在默认放行表内。其余可见方块保守按整格处理。确实想忽略某种材料可显式设 `through=("water",)`。跳过整个材料会忽略沿途所有同类挡物，不能据此认定栏杆、楼梯、树叶或屏风在实机中无遮挡。结果是单条射线，仍须用玩家眼高预览复核视场。该检查不能测游戏亮度。

## 有顶、露天和开敞要分开验

`overhead(b, 脚点)` 从头顶上方查到场地最高层，返回第一个占用层号，没有就返回 `None`。用 `lower` 和 `upper` 限定层段，首尾都算。可用 `materials` 只认某些屋顶材料，避免把零散的灯链、树冠当成廊顶。传入脚点代表垂直查找的位置，另用 `walk` 确认能站。这是几何覆盖检查，实际挡雨和采光仍看游戏。

```python
from architect import Build
from architect.access import distance, overhead

s = Build((15, 10, 9), "沿街檐下")
s.box((0, 0, 0), (14, 0, 8), "stone")
s.box((0, 1, 4), (14, 4, 4), "bricks")
s.box((0, 5, 4), (14, 5, 7), "spruce_planks")
s.cut((6, 1, 4), (7, 3, 4))
shut = [(6, 1, 4), (7, 1, 4)]
for z in (5, 6):
    assert distance(s, (0, 1, z), (14, 1, z), exclude=shut) == 14
    for x in range(15):
        assert overhead(s, (x, 1, z), lower=5, upper=5, materials="spruce_planks") == 5
assert overhead(s, (8, 1, 2)) is None
```

在试验副本中删一格屋顶，路仍能通行，顶盖断言应报错。反过来，玻璃封顶时射线可能通透，却已不再露天。检查狭长的[町家](east-asia.md)时，将炉灶上方挑空但有顶的火袋与庭院分开判定。镜头也要有能走到的脚点。眼睛正前方若有吊灯，先查灯、梁和视线的相对高度。

## 两个小地块的试题

- **町家书铺加沿街通廊**　将[京都町家的土间](east-asia.md)与[新加坡店屋的街廊](ports.md)放到 15×33 格地块。沿街 Z=29、30 两条线各 15 格，Y=5 用云杉木板或深色橡木横梁盖住。关店后仍能从 X=0 走到 14。将住户区和侧门临时封实，再从正门穿店沿土间到后院。坪庭留 4×3 见天，火袋留 4×5 挑空，其上另有屋面。三个要求分别看封门、露天和顶盖。
- **哥特尖券加近代站棚**　[集市厅下穿](europe-streets.md)的要求配上[站棚](industrial-cities.md)的跨中采光。31×25 格里用半径与矢高不同的[尖券](sections.md#拱与拱廊)，中街 X=13…17，两侧各三间。关六扇木门，先测五条长 25 格的穿街线，再测进店不可达。恢复木门可打开的规则，逐店复查可达。验天窗时应同时确认每个采光列有玻璃、下面没有楼板。只查上方无遮挡会把缺顶误判为合格。

## 材料能不能互动

手搭示例可以直接放木桶、烟熏炉、饰纹陶罐和床。脚本导出要区分方块状态、方块实体数据和普通实体。例见 [Java 1.21.1 的方块实体类型](https://mappings.dev/1.21.1/net/minecraft/world/level/block/entity/BlockEntityType.html)和[方块实体数据说明](https://minecraft.wiki/w/Block_entity_format)。

- 本工具写方块状态。出现 `block_entity_data_not_written` 时，查报告的 `block_entity_materials` 找出涉及的 ID。严格导出会拦截此警告。材料清单只记录实际出现的方块，不能保证箱内有货、告示牌有字或熔炉里有燃料。
- 纯空间试样可用普通书架、整木、石材和活板门表达体积。用户要求功能时保留功能目标，在有数据支持的流程另写对应标签并检查成品。未完成就说明缺项，不能直接换掉功能方块后宣称已完成。
- 水道、投影中的液体、船只转弯、铁轨运行、降雪和树叶更新都要按用途另验。原版外观不要求玩家安装材质包。工具的程序化日暮渲染属于预览。
