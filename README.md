# Minecraft 建筑师 · Minecraft Architect

把一张参考图或一段描述交给 Codex，搭出能走进去的 **Minecraft Java 1.21.1** 建筑。你可以拿到 WorldEdit 蓝图、Litematica 投影、独立创造模式存档，以及从实际方块生成的多视角预览。

[下载 Skill](https://github.com/1gbc/minecraft-architect/releases/latest/download/minecraft-architect.zip) · [下载示例](#examples) · [单独运行 Python](#python) · [English](#english)

## 在 Codex 里安装

复制下面这句话发给 Codex。

```text
$skill-installer 请从 https://github.com/1gbc/minecraft-architect/tree/main/skills/minecraft-architect 安装 minecraft-architect
```

安装后，在下一条消息里试试这个例子。

```text
$minecraft-architect 在 41 × 35 格的河岸地块上建一座两层茶馆。南面临街，
北面临水。希望站在门口就能看见河，楼上有能走出去的露台。
请检查从街道到露台的路线，给我 Java 1.21.1 存档、正面图和剖面图。
```

生成文件需要 Python 3.10+、NumPy 和 Pillow。首次使用时，可让 Codex 在当前项目的虚拟环境里安装缺少的依赖。普通预览只用 CPU，无需本地游戏客户端。

<details>
<summary>手动安装 ZIP</summary>

下载 [minecraft-architect.zip](https://github.com/1gbc/minecraft-architect/releases/latest/download/minecraft-architect.zip)，把其中的 `minecraft-architect` 文件夹解压到 `~/.codex/skills/`。Windows 默认目录为 `%USERPROFILE%\.codex\skills\`。设置了 `CODEX_HOME` 时使用它下面的 `skills` 目录。已有同名目录请先备份。

确认路径为 `skills/minecraft-architect/SKILL.md`，同层应有 `agents`、`references` 和 `scripts`。如果当前会话没有识别到技能，请新开会话。

</details>

## 世界建筑研习

从[世界建筑索引](skills/minecraft-architect/references/architecture.md)按地点、年代或空间问题选读。想做临街店铺，可以先比较[欧洲街屋](skills/minecraft-architect/references/europe-streets.md)与[日本町家](skills/minecraft-architect/references/east-asia.md)，再用[剖面工具](skills/minecraft-architect/references/sections.md)推敲柱距和屋顶，用[门禁与视线检查](skills/minecraft-architect/references/access.md)核对打烊后的通道。

[世界建筑展建造手记](skills/minecraft-architect/references/atlas.md)记录大型展览里实际遇到的问题。可以查[科隆塔梯和巴黎圣母院的拱顶](skills/minecraft-architect/references/atlas-gothic.md)、[故宫和天坛的轴线](skills/minecraft-architect/references/atlas-courts.md)、[巴黎路口和住宅院落](skills/minecraft-architect/references/atlas-paris.md)，也可以读[迁建](skills/minecraft-architect/references/atlas-grounds.md)和[传送站复查](skills/minecraft-architect/references/atlas-visits.md)。仓库提供这些做法和下方练习，未附大型展览存档。

[四座书馆](skills/minecraft-architect/references/reading-rooms.md)和[六个小工程](skills/minecraft-architect/references/field-exercises.md)各有独立的设计练习，也能组成一座[十座建筑漫游场](skills/minecraft-architect/scripts/examples/atlas.py)。从仓库根目录运行以下命令，即可检索资料、检查动线并生成练习场草稿。

```sh
python -B skills/minecraft-architect/scripts/find_examples.py 街屋 借景
python -B skills/minecraft-architect/scripts/find_examples.py 巴黎 断头路
python -B skills/minecraft-architect/scripts/build.py skills/minecraft-architect/scripts/examples/atlas.py --name studies --out work/studies --formats world --draft --views top
```

完整资料随 `main` 分支安装。手动下载的发行包以对应发布版本为准。

<a id="examples"></a>

## 直接下载建筑

![观澜书屋暮景。书形招牌下是临街入口，屋顶有三扇天窗。](docs/river-bookshop-cover.png)

*观澜书屋 · 河岸店。穿过一层书厅，沿右侧楼梯上楼，从二层走到临河露台。*

| 建筑源码 | 宽 × 高 × 深 | WorldEdit | Litematica | Java 1.21.1 |
| --- | --- | --- | --- | --- |
| [观澜书屋](skills/minecraft-architect/scripts/examples/river_bookshop.py) | 43 × 25 × 39 | [蓝图](https://github.com/1gbc/minecraft-architect/releases/latest/download/river-bookshop.schem) | [投影](https://github.com/1gbc/minecraft-architect/releases/latest/download/river-bookshop.litematic) | [存档](https://github.com/1gbc/minecraft-architect/releases/latest/download/river-bookshop-world.zip) |
| [星潮礼堂](skills/minecraft-architect/scripts/examples/rose_hall.py) | 141 × 84 × 141 | [蓝图](https://github.com/1gbc/minecraft-architect/releases/latest/download/rose-hall.schem) | [投影](https://github.com/1gbc/minecraft-architect/releases/latest/download/rose-hall.litematic) | [存档](https://github.com/1gbc/minecraft-architect/releases/latest/download/rose-hall-world.zip) |

| 星潮礼堂 · 四面门廊和彩色穹顶 | 剖面 · 水池、环廊与吊灯 |
| --- | --- |
| ![星潮礼堂整体](docs/rose-hall-iso.png) | ![星潮礼堂剖视](docs/rose-hall-cut.png) |

**想直接进世界**，请下载对应的存档 ZIP，把含 `level.dat` 的整个文件夹解压到 Java 1.21.1 实例的 `saves` 目录，保留已有世界。想放进自己的地图，可用支持 Sponge v3 的 WorldEdit 导入 `.schem`，或用 Litematica 加载 `.litematic`。两者原点都在设计范围的西北底角。粘贴前建议备份地图。

上面的示例图保留初版的程序材质，剖面用普通 CPU 绘制。两个示例的三种格式已在本地逐格比对，路线按简化碰撞模型检查。尚未在游戏里加载、粘贴或实走。

<a id="python"></a>

## 单独运行 Python

下载并解压[仓库源码](https://github.com/1gbc/minecraft-architect/archive/refs/heads/main.zip)，在仓库根目录、已激活的 Python 3.10+ 虚拟环境内执行。

```sh
python -m pip install -r skills/minecraft-architect/requirements.txt
python -B skills/minecraft-architect/scripts/build.py skills/minecraft-architect/scripts/examples/river_bookshop.py --name shop --out work/shop --formats schem,litematic,world --views cover,cut,detail --strict
```

打开 `work/shop` 查看三个游戏文件、PNG、材料表和 `shop-check.json`。重跑时换一个输出目录。只看草稿可加 `--draft`。交付前确认命令成功，并核对本轮报告的 `verified_files`。

需要原版材质时，见[增强预览](skills/minecraft-architect/references/photography.md#增强预览)。用 `--vanilla` 检查透视图里的贴图和朝向。`--studio` 拍日照，加 `--time dusk` 看暮色和灯光。`--studio solid` 看暗处构造。剖面和分层始终用普通 CPU。

两个增强模式都需要 Numba 和原版 Java 1.21.1 客户端 JAR。**从旧版升级时，Studio 也需要这两项**，另需 ModernGL 5 和 OpenGL 3.3。用 `--client-jar` 或 `CLIENT_JAR` 指定本地文件。下载须明确授权，`--offline` 可禁止本次下载。核对报告中每张图的 `renderer`，确认实际出图方式。

设计文件是会在本机执行的 Python 代码。请只运行自己编写或已审查的脚本。命令行负责构建和检查，按参考图或文字设计的步骤由 Codex 完成。

- [编写第一个设计](skills/minecraft-architect/references/toolkit.md) · [构图与地标复刻](skills/minecraft-architect/references/design.md) · [地形衔接](skills/minecraft-architect/references/landscape.md) · [取景与材质](skills/minecraft-architect/references/photography.md)
- 用 `python -B -m unittest discover -s tests -v` 验证示例、导出和预览。测试不下载客户端。要跑原版材质与 Studio 测试，请装好可选依赖、设置 `CLIENT_JAR` 并核对跳过项。发布文件的 [SHA-256 校验值](https://github.com/1gbc/minecraft-architect/releases/latest/download/SHA256SUMS.txt) 随安装包提供。
- 工具使用 Java 1.21.1 原版方块。[方块数据来源](skills/minecraft-architect/THIRD_PARTY_NOTICES.md) 随包附带。需要 GTNH 1.7.10 的旧版蓝图可使用 [GTNH 建筑师](https://github.com/1gbc/gtnh-architect)。

欢迎所有人下载、安装并用这个技能和示例创作自己的建筑。项目不包含游戏客户端、原版贴图、模组或玩家存档，与 Mojang、Microsoft、WorldEdit 和 Litematica 官方无隶属关系。

<a id="english"></a>

## English quick start

Use the install prompt below in Codex, or extract [minecraft-architect.zip](https://github.com/1gbc/minecraft-architect/releases/latest/download/minecraft-architect.zip) into `~/.codex/skills/`. The [world architecture guide](skills/minecraft-architect/references/architecture.md) links to ten original study designs, section tools and access checks. The guides are in Chinese. Building uses Python 3.10+, NumPy and Pillow. The [Python commands](#python) also work without Codex.

```text
$skill-installer Install https://github.com/1gbc/minecraft-architect/tree/main/skills/minecraft-architect
```

Then try this request.

```text
$minecraft-architect Build a two-story riverside bookshop with a walkable roof terrace.
Check the stairs and export a Java 1.21.1 world ZIP, a .schem and an interior preview.
```

You can also [download the sample buildings](#examples) without installing the skill. The previews are rendered from block data. For textured perspective views, use `--vanilla`. Use `--studio` for daylight, add `--time dusk` for evening light, or use `--studio solid` to inspect the structure. Both modes need Numba and the original Java 1.21.1 client JAR. Studio also needs ModernGL 5 and OpenGL 3.3. Set `CLIENT_JAR` or use `--client-jar` to select a local file. Downloads require explicit opt-in. Use `--offline` to block downloads even after opting in. File checks and static route checks do not guarantee in-game behavior.
