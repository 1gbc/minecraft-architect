# 把剖面落到原版方块

只在重复造型或尺度敏感时调用 [architect.sections](../scripts/architect/sections.py)。它随现有 [build.py](toolkit.md) 加载，接受 Build 或 b.frame()。以下片段在 design() 内使用，示例互相独立。坐标均含端点，单位是格。示例是几何近似，不能用来做现实工程的安全判断。

## 从地块算柱网

先从场地宽度中扣掉两侧退界和出檐，得到柱子外缘宽度 W。若有 n 跨、每根柱宽 p，每跨净宽 c[i]，应有 W = (n+1)×p + Σc[i]。两根等宽柱的轴距是 c+p。柱心在格中心还是格缝，要和门、台阶和屋脊的奇偶一起定。

```python
from architect.sections import bay_axes
xs = bay_axes(18, [5, 7, 5], start=3, min_clear=3)
assert xs == (3, 8, 15, 20)
for x in xs:
    b.box((x, 1, 6), (x, 5, 6), "stripped_spruce_log")
b.footings("前柱", *(((x, 0, 6), (x, 5, 6)) for x in xs))  # 已铺实体地面
```

- 工具专用于一格柱，权重是轴距之比，按累计端点取整。结果含首尾两柱，例中净宽 4、6、4，明间双扇门占 X=11、12。给 18 格宽的偶数跨会遇到中柱落在缝上。默认对镜像权重要求镜像结果，改一格宽、用双柱手排或明确允许 `symmetric=False`。净宽不足先减跨，避免把玩家卡死。
- 厚石墩改用上方公式。例 31 格、3 跨、4 根宽 2 的墩，净宽总数 23，可排 7、9、7。地面柱脚若另有凸出，按最窄处复算。前脸的壁柱未必等于后方的独立承重柱。
- 格数紧张时先留不可删的中心线、实走通路和转角。庭院最快的自检是 `两侧内墙间距 − 两边从内墙伸入的全部屋盖宽度`。算出 0 就没有露天天井。走廊和它上方同一片屋盖不重复扣。

## 拱与拱廊

已有 `b.arch` 适合普通椭圆券。要比较形状、砌马蹄拱或叠涩顶时用下面的方法。局部 XY 正面，向 +Z 延伸，base 是净口最下层正中。旋转先用 frame，例中若地面在 y=0，脚点在 y=1。

```python
from architect.sections import arch_radii, portal
r, rise = 3, 7
radii = arch_radii(r, rise, "horseshoe")
assert max(radii) == 4  # 腰部净宽 9，直段净宽 7
portal(b, (10, 1, 4), r, 3, rise, "sandstone",
       kind="horseshoe", depth=2, band=1)
```

- 直段先做 jamb 行，逐行净宽为 2r+1，再做 rise 行曲线，最后合上 band 行。最大外宽为 2×(max(r, max(radii))+band)+1。上例外宽 11，占 X=5…15、Y=1…11、Z=4…5。默认挖空拱内，想保留玻璃或后墙时用 `carve=False`。先做承托、拱与墙，再写内装。相邻券别让后画的开口切掉共用墩。
- `round` 以椭圆截面近似圆券。半径接近矢高时近圆。`pointed` 用起拱线上的两个圆心相交，升高圆拱不等于尖拱。`horseshoe` 在入口上方先放宽再收束，若像素不足以看出回收会报错。两者都要求 rise > r+0.5。`corbel` 模拟逐层挑进和盖石，r=3、rise=3 产生 5、3、1 的净宽。
- 增大 depth 可以生成等截面通道。检查端头、侧墙和跨中。交叉拱顶需要对两个方向的**净空取并集**再包壳，不能连续调用两个会挖空的门洞指令来代替。小尺度双层拱先画上层柱脚对下柱的落点，避免上拱压住下层透孔。

## 屋顶

```python
from architect.sections import pitched_roof
p = b.frame((4, 0, 4))
pitched_roof(p, (-2, 7, -2), 21, range(7),
             "deepslate_tiles", "deepslate_tile_slab",
             hip=2, gable="spruce_planks")
```

- 局部正脊沿 X，origin 是西北角最低檐所在格。宽 21，进深为 2×len(rises)−1，即 13。沿 Z 从北檐走到脊再镜像。rises 从 0 开始，逐项不降，以半格记录**相对檐面**的高度。取值 0 为 y=7 的下半砖，1 为同格整块，2 为 y=8 的下半砖。地表在 y=0 时，例中檐面比地表高 6.5 格，脊面高 9.5 格。最上一排必须落在画布内。
- `hip=0` 形成双坡。前两圈从四面收、上面两坡收，取 `hip=2`，可试歇山。取 `hip=len(rises)-1` 为全四坡，宽深相同则尖顶。宽必须大于 2×hip。两坡山墙填在屋面两端向内 hip 格处，`gable=None` 不补完整山墙。做悬山时单独在靠内的墙线上填三角，别用最外檐线当山墙。
- 例用等坡。试缓檐陡脊可以先用 [0,0,1,2,3,5,7]。外挑、坡势和角部起翘是三件事。工具只生成直檐几何和避免断接的衬层。不自动处理翼角、山花、斗栱、脊饰、厚墙和相交屋面的谷线。先试屋面，再重写接触的檩、梁或饰材，防止衬层覆盖既有木构。大坡度时看斜面背后有无漏空。
- 两栋相接时把碰撞区域画到同一张高度图，先标主脊和汇水的低线，再决定哪里并壳、哪里分开。不要把窗洞后的旧屋面留在走道上方。进游戏可能更新楼梯转角，转角样段要复看。

## 折返楼梯

塔楼、门楼和仓房先扣除梯间，再分配房间。两跑楼梯沿中墙折回，低层入口和高层出口都在同一侧。每跑净宽 w，前后平台进深 d，层高 H 按两层地板方块的 y 差计。占地宽 2w+1，深 2d+⌈H/2⌉，另留外墙、护栏和进出走道。d 小于 w 时转角要共用位置，不能当成全程并排通行的净宽。

```python
from architect.sections import dogleg_stair
from architect.access import distance

for y in (0, 5):
    extent = dogleg_stair(b, (3, y, 2), 5, width=2, landing=2, name=f"西梯{y}")
    assert extent == (5, 7)
assert distance(b, (3, 1, 2), (7, 11, 2)) is not None
```

- 原点取近端左角**地板格**。例中占 x=3…7，z=2…8。近平台 z=2…3，沿 x=3…4 向 +Z 上 3 级，跨过远平台 z=7…8，沿 x=6…7 向 −Z 回升 2 级。奇数层高在返程上口补平一格，再进近平台。中墙位于 x=5、z=4…6。
- 从下往上建。检查前，保留底板，梯间内从 y+1 到 y+H+2 整片留普通空气，别让上层楼板提前封住。函数会重铺近端底板，拒绝占用中的梯井。层高至少 4，默认楼梯与平台用云杉，可用 `stairs` 和 `solid` 改材。转向用 `frame`。每条梯道的去程、回程都已登记。
- 相邻楼层要能在近平台换跑。在外缘补墙或护栏，走廊接在近平台外侧。热闹集市不要把摊位、门扇或垂吊灯放在转角。加梁后再跑检查，并单独验从入口到最顶层目的地的全程。步行通过不代表有防坠护栏，也不保证马匹、村民或矿车能走。

## 材料与尺度

[官方建造示例](https://www.minecraft.net/en-us/article/make-your-houses-better)可查开口深浅，[建造者访谈](https://www.minecraft.net/en-us/article/raeyzeus-top-5-building-tips)可对照材料密度。落地以本机 Java 1.21.1 的 `SCHEMAS` 和用户版本为准。下表列的是候选。遵循[默认用材](../SKILL.md#默认用材)，同一墙面、路面或屋坡选定一种主材连续铺设。整块、半格和收边件在相同光照下对照纹理方向。

| 想表达 | 可试用的本版方块 | 该让方块做什么 |
| --- | --- | --- |
| 黄土、土坯、粉墙 | `packed_mud`、`mud_bricks`、`mud_brick_slab`、`smooth_sandstone`、`calcite` | 整面平抹，沿基脚连续收边。方解石没有楼梯，细部用淡色同明度材。避免用悬空沙或混凝土粉末 |
| 石作、火山岩、石灰岩 | `tuff_bricks`、`polished_tuff_stairs`、`andesite`、`smooth_quartz_slab` | [Java 1.21](https://www.minecraft.net/zh-hans/article/minecraft-java-edition-1-21)有多种凝灰岩构件。墙、台基、边框分清层次。石质材料收口也要试灰度 |
| 梁架与编织 | `stripped_spruce_log[axis=x]`、`bamboo_mosaic`、`oak_trapdoor`、`dark_oak_fence` | 先按方向放梁和柱，再做透空。栅栏会相连，活板门会占通路，竹料可换为本地木材。浅色板或小片干草只借茅草色感 |
| 金属与檐盖 | `waxed_weathered_cut_copper_slab`、`waxed_oxidized_copper_grate`、`iron_bars`、`chain` | 固定铜色选[涂蜡版本](https://www.minecraft.net/en-us/article/caves---cliffs--part-i-out-today-java)。同一片铜顶固定一个氧化阶段。铜格栅透视仍占格，细链不作静态承重柱脚 |
| 幕墙与采光 | `light_gray_stained_glass_pane`、`glass`、`ochre_froglight` | 玻璃板薄，退入柱后。玻璃整块适合顶窗。采光带不能被下一层封死。夜景要有真正的光源。用原版且没光影时，主要靠阴影层次和开口形状辨认 |

**改小与改大。** 先问最小构件需要占几格。门洞若净宽 3，左右各有 1 格边框和 1 格后退的内框，至少留 7 格正面预算。只有 5 格时先并框。小住宅保门前停留和用途，少做一跨。大场馆优先放大结构厚度和次级空间，别把家具等比放成巨物。生存材料受限时保截面与明暗，输出前在实际方块清单里查禁用项。
