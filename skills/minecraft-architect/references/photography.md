# 取景与表面处理

## 把要求落到场地

按需要在工作稿中记下以下内容。能从图和上下文推断的部分直接填，只把关键冲突交给用户决定。

- 场地用世界范围和基准地坪表示。分清主楼外墙、室内净宽、挑檐和环境各占多少格。对照 `Build` 的顺序为 X 宽、Y 高、Z 深。
- 把朝向写成一句能现场核对的话。例如从南街向北看，西侧是书报亭，东侧是花架。反打镜头时左右会互换，改机位后复核。
- 每张参考图负责具体问题。平面图给柱网，街景定天际线，室内照定采光。把不可移动的构件、禁用材料和可发挥区域分别标在图上。指定某张图只参考氛围时保留自己的平面布局。
- 先选玩家从哪里来、去哪里、哪些区域一定要经过。把关键节点分配给 `route`，把连续的窄路、楼梯或边缘线交给 `walk`。详见[指定路段与墙基复查](toolkit.md#指定路段与墙基复查)。

## 让方块本身有层次

先做可读的轮廓与厚度。从侧方看窗台、梁端和屋面下缘的前后关系。让门窗后有可辨认的空间，灯具在存档中有支撑，布置家具以后再走一次路线。实际游戏中需要亮起来的地方要放真实光源。

按[默认用材](../SKILL.md#默认用材)检查连续面。屋瓦沿坡向排齐，檐底沿梁架分区，墙面在转角处收边。把镜头移到能分辨单块贴图的位置，检查整片底色和边线。

## 局部做旧（按需）

默认跳过 `weather()`。只有用户要求做旧或参考实物有清晰痕迹时，才沿具体的落水口、墙脚或接缝限定小范围。先选纹理相容的近色，简单痕迹可手排几格。下面只演示一个落水口下方的墙脚。

```python
from architect import weather

n = weather(b, (4,1,6), (6,3,6), "stone_bricks", "mossy_stone_bricks",
            strength=.4, fade=2, drips=[(5,6)], seed=17)
```

- 两端为全局格坐标，包含边界。只替换范围内指定 ID，连内侧和被覆盖的同类块也会处理，故宜指定窄带或单侧墙面。输入两个不带状态的同类材料，支持属性兼容的完整方块、楼梯、半砖和墙。保留原来的朝向、上下半部和水浸等状态。优先选物理行为相近的材料。
- `strength` 为 0 到 1 的倾向，非固定比例。低处影响从范围下边界起，在 `fade` 格内衰减。`drips` 为可选的世界 XZ 列，适合各自有落水点的墙段。坐标与 `seed` 决定斑块，相同高度基准下分段调用可接续。
- 返回替换格数，报告的 `weathering` 记录各次操作。后画的装饰可能覆盖它们，最终材料统计看 CSV。用户限制材料时先核对两种方块都获准使用。单改 `b.colors` 只影响普通 CPU 预览。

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

## 增强预览

先按想看的内容选机位。普通预览只需 NumPy 和 Pillow。Vanilla 和 Studio 读取 Java 1.21.1 客户端中的模型和贴图，不使用 `b.colors`。选项只影响预览，导出的方块和世界时间不变。

| 要看什么 | 构建选项 | 适用视角 |
| --- | --- | --- |
| 快速检查轮廓、开口和配色 | 默认 CPU，支持 `b.colors` | 所有视角、剖面和分层 |
| 原版材质、方块朝向和晴天平原的自然采光 | `--vanilla`，用 CPU 绘制 | 透视图 `cover,detail,cameras` |
| 日照、投影、玻璃和水面倒影 | `--studio` | 透视和正交 |
| 暮色下的灯位、入口和室内层次 | `--studio --time dusk` | 透视和正交 |
| 暗处的梁柱、台阶和凹槽 | `--studio solid`，补光看结构，不据此判断采光 | 透视和正交 |

Vanilla 和 Studio 二选一。Vanilla 的正交图、所有模式的 `cut` 和 `--layers` 都由普通 CPU 绘制。只登记了 `b.shot` 时，别忘了在 `--views` 中点名 `cover` 或 `detail`。默认的 `cameras` 只拍 `b.camera` 登记的机位。

Vanilla 保留原版模型、贴图和光照传播，远处不裁掉或加雾。拍全景时仍需把建筑放进画幅，细节取决于分辨率。

### 时间、太阳方向与曝光

直接用 `--studio` 拍固定的上午日照（4400 刻）。同一机位可加 `--time` 比较一天里的采光，数字按 24000 刻循环，也可写 `day`（1000）、`noon`（6000）、`dusk`（11100）、`night`（13000）或 `midnight`（18000）。旧写法 `--studio day` 指默认日照，`--studio dusk` 指 11100 刻，另给 `--time` 时以后者为准。

需要移动投影时加 `--sun-elevation`（高度角 −90° 至 90°）或 `--sun-azimuth`（方位角，北 −Z 为 0°，东 +X 为 90°）。可单独设置或与时间组合，例如 `--studio --time dusk --sun-azimuth 240`。未指定的角度跟随时间。太阳在地平线下时由对侧月光照明。

只想调整成片明暗时，用 `--studio --exposure -0.5` 压低高光，或加正值提亮。默认 0 EV，范围 −24 至 +24，增加 1 EV 使曝光量翻倍。每张照片的暗部补偿按同一画面的 0 EV 测得，报告的 `views` 中记录手动值 `exposure` 和实际系数 `lift`。Solid 使用固定补光，和 Vanilla 一样不接受这些摄影参数。无灯的封闭空间可能接近黑色，检查结构请用 Solid。

### 依赖和本地资源

在任务虚拟环境里安装[基础依赖](../requirements.txt)。Vanilla 加装 `numba`，Studio 再加 `"moderngl>=5.8,<6"`，需要能创建独立上下文的 OpenGL 3.3 驱动。无显示器的 Linux 取消设置 `DISPLAY`，用 EGL 启动。Mesa 软件渲染可设 `LIBGL_ALWAYS_SOFTWARE=1`。首次编译需要一些时间，只读安装可把 `NUMBA_CACHE_DIR` 指向可写目录。

1. 用 `--client-jar` 或环境变量 `CLIENT_JAR` 指定原版客户端 JAR，命令行优先。显式路径无效时应先修正，不会另找或下载。
2. 未指定时依次查官方启动器、PrismLauncher 的常见位置和本工具的缓存。便携版可用 `PRISMLAUNCHER_HOME` 指向含 `libraries` 的目录。工具不启动游戏，不改实例。
3. `--offline` 允许读取本地和已缓存的客户端，即使有下载许可也不联网。先用下面的离线草稿检查。缺少资源时，按用户意愿改用普通 CPU 或确认下载许可。

### 下载与撤销

仅在用户明确授权、有游戏使用权、同意 [Minecraft EULA](https://www.minecraft.net/en-us/eula) 并遵守[使用指南](https://www.minecraft.net/en-us/usage-guidelines) 时启用下载。工具从 [Mojang 官方清单](https://piston-meta.mojang.com/mc/game/version_manifest_v2.json) 定位并核验客户端，只供本地预览。不要上传、镜像或分发 JAR、提取的素材或缓存。

- 需要下载时，在增强预览命令中用 `--allow-client-download` 替换 `--offline`。也可以从技能目录执行 `python -B scripts/architect/client.py --download`。单独运行这个脚本时默认只查本地。
- 找到可用客户端就直接返回。否则在请求前按版本记录许可。下载失败后许可仍有效，后续构建遇到缺失或损坏的资源可重新下载。执行 `python -B scripts/architect/client.py --clear` 清理本版本的托管客户端并撤销许可。
- 缓存位于 Windows 的 `%LOCALAPPDATA%`、macOS 的 `~/Library/Caches` 或 Linux 的 `$XDG_CACHE_HOME`（默认 `~/.cache`）下的 `minecraft-architect/clients/1.21.1`。仅授权本次时，把 `MINECRAFT_ARCHITECT_CACHE` 设为本次专用目录的绝对路径，结束时在同一环境执行 `--clear`。

### 批量出图

以下 PowerShell 示例使用已激活的任务环境，`$S` 换成实际技能目录。只用 Vanilla 时跳过 ModernGL。一次列出多个机位可共用场景和渲染缓冲。不同光照用不同输出目录。

```powershell
$S = Join-Path $HOME '.codex/skills/minecraft-architect'
python -m pip install -r "$S/requirements.txt" numba
python -m pip install "moderngl>=5.8,<6"
$build = "$S/scripts/build.py"
$shop = "$S/scripts/examples/river_bookshop.py"
python -B $build $shop --out work/vanilla --vanilla --views cover,cameras --offline --draft --strict
python -B $build $shop --out work/solid --studio solid --views detail,iso,cut --offline --draft --strict
python -B $build $shop --out work/dusk --studio --time dusk --views cover,detail --offline --formats world,schem,litematic --strict
```

普通 CPU 图默认宽 980，增强模式草稿宽 800、正式图宽 2560。`--width` 可设 240 至 3200，分层图另按方块数定尺寸。只有 Studio 接受 `--samples`，草稿默认 4，正式图 9，范围 1 至 256。优先用 4、9、16 等平方数。遇到设备上限先减小宽度或采样。

缺资源、依赖或图形条件不足时，命令行会警告并回退普通 CPU。`--strict` 会拦截带警告的交付。看报告的 `views[].renderer` 确认每张图实际用了 `cpu`、`vanilla` 还是 `studio`。个别状态的近似项列在 `preview_approximations`，不会单独触发整图回退或阻止导出。告示牌无文字，旗帜保留底色，容器默认关闭。复杂透明交叠、液体边缘、反射和动态效果与实机可能不同。

对能配对的双面镂空薄片，Studio 只用朝光面计算接触阴影。离开接触范围后，主阴影图仍叠加两面的投影，细孔可能偏暗。连续移动太阳时，阴影边缘偶有点状跳变。

### 在 Python 里复用场景

让技能的 `scripts` 位于导入路径。下面的 `b` 是已用 `audit` 检查并登记了封面的 `Build`。`Scene.camera` 和 `Studio.render` 与 `b.shot` 一样使用局部方块中心和水平视场角。`Scene.render` 使用绝对世界坐标。

```python
from architect.client import find_client
from architect.preview import Assets, Scene
from architect.studio import Studio

eye, target, fov, _ = b.shots["cover"]
with Assets(find_client(offline=True)) as assets:
    scene = Scene.from_build(b, assets)
    scene.camera(eye, target, fov, size=(1280, 720)).save("vanilla.png")
    camera = dict(width=1280, aspect=16 / 9, eye=eye, target=target, fov=fov)
    with Studio(b, samples=4, scene=scene) as studio:
        for time in (4400, "dusk", "midnight"):
            studio.set_light(time=time)
            studio.render(f"{time}.png", **camera)
        studio.set_light("solid")
        studio.render("solid.png", **camera)
```

只换机位时直接再拍。`Studio(..., exposure=0.5)` 和 `studio.set_light(time=9000, sun_elevation=25, sun_azimuth=215, exposure=0.5)` 都可指定曝光。每次设光都独立，`studio.set_light()` 恢复默认。旧调用 `studio.set_light("day")` 取 4400 刻，`studio.set_light(time="day")` 取 1000 刻。

同一机位只换 EV 时可复用上次测光，换机位或时间后，非零 EV 会多画一遍中性画面。`render(tick=...)` 单独控制动画贴图和波纹。

连续改稿时把两个 `with` 放在循环外，每次改动方块或调色板并检查后，用 `scene = Scene.from_build(b, assets)` 重建场景，再调用 `studio.set_scene(b, scene)`。保留原有的 `origin`、`ground` 等建场参数。不要用旧场景渲染改过的建筑。Studio 在创建它的线程上调用并关闭。
