# 寒地住居与极地站 · 一年里，谁要搬家

先画两条线。一条从屋外穿过地面、炉边和屋顶，另一条跟着人从夏天走到冬天。第一条帮你定楼层，第二条决定要留院子、水路，还是能拖走整间屋子的空地。下文**试搭**均为原版 Java 1.21.1 的格数推演，未进游戏实测。平面含墙，地面方块算第 0 层，净高只数空格。

## 1　日本北海道大船遗址 · 站在屋外看不见地板

约公元前 3500 至前 2000 年，绳文居民在函馆临海的台地上反复建屋。[遗址说明](https://jomon-japan.jp/learn/jomon-sites/ofune)记载有些坑底深逾 2 米。[函馆市调查报告的 B 型](https://www.city.hakodate.hokkaido.jp/docs/2024061900039/file_contents/section3.pdf#page=5)平面呈长椭圆，四根或六根主柱围着小石炉。报告的[图 3-4](https://www.city.hakodate.hokkaido.jp/docs/2024061900039/file_contents/section3.pdf#page=6)把各期柱位和炉位分开画。

**试搭**　先把台地抬到场地 y=3，沿长轴挖 11 排，居中取宽 3、5、5、7、7、7、7、7、5、5、3，坑底比台地低 2 格。第 4、6、8 排各立两柱，柱间净空 3 格。第 6 排中央嵌熄灭的营火，四邻换圆石。短端补两级木楼梯，柱上搭低斜顶，均为游戏改编。下梯绕炉一周再出来，跨门槛时头顶至少空 2 格。缩小时改用四柱，保住下沉和长短轴的区别。

## 2　瑞士坎德施泰格 · 牛和制酪人各走一层

1780 年建于 Unter-Allmen 高山牧场的[奶酪作坊](https://ballenberg.ch/en/guide/theme-zones/alpine-economy/1361/)把畜栏放在石砌底层。牧人和制酪人住在上层朝谷一侧。大锅可随吊臂转离炉火，牛奶、盐水浴和工具各有侧室。

**试搭**　外廓 11×13。下图横切锅心，每个符号占一格。`S` 为圆石，`W` 为云杉木板，`R` 为深色橡木板，`C` 为炼药锅，`I` 为锁链，点号留空。

```text
9 ....RRR....
8 ..RRRIRRR..
7 RRR..I..RRR
6 W..W.I.W..W
5 W..W.I.W..W
4 W..W.C.W..W
3 WWWWWSWWWWW
2 S.........S
1 S.........S
0 SSSSSSSSSSS
```

从谷侧起沿屋脊排 13 次，锅和吊链只留第 7 排。两端按轮廓封墙。朝谷端下层正中开 3 宽、2 高的畜门，山侧上层开 1 宽、2 高的门，外接三级楼梯。第 6 排两道内墙各开 2 格高的门。朝谷端的侧室放床。试从山侧提奶进左间，再绕锅送到右间，全程不进畜栏。缩短屋深时可合并侧室，别把上层工作间压成阁楼。

## 3　冰岛 Glaumbær 农庄 · 顺着一碗饭找到起居室

临院可见六座山墙。现存厨房和食品间可追溯至 18 世纪中叶，[临院的部分房屋到 1879 年才建](https://www.glaumbaer.is/en/visit/protected-and-listed-buildings/glaumbaer)。看[编号航拍图](https://www.glaumbaer.is/static/files/Gagnabanki/xxiii-reading-the-landscape-netutgafa.pdf#page=12)，从 12 号入口进 1 号走廊，尽头才是全家共用的 baðstofa。[当地博物馆的生活展](https://www.glaumbaer.is/en/visit/exhibitions/life-in-turf-houses-in-the-19th-century)记录了家人把食物分碗送到床边的过程。

**试搭**　沿院并排搭三座 5×7 木山墙小屋，各开院门。中屋往后接净宽 1、净高 2、长 9 的走廊，两侧错接 5×5 厨房和食品间，尽端横放 9×5 起居室。各屋单独起脊，坡顶铺草方块。手持碗从食品桶走到后屋床边，沿途不淋雪。缩小可减临院屋数，别把并排的屋脊合成一张大坡。

## 4　加拿大魁北克 Kangiqsujuaq · 给食物单做一个穹顶

[努纳维克公园的雪屋记录](https://nunavikparks.ca/assets/documents/2025-R%C3%A9cits-de-conservation-IU-EN.pdf#page=10)收有当地约 1910 年的成排雪屋照片，也介绍了 2024 年冬季传习活动。因纽特家庭冬营用的 illuvigaq 有主室、门厅和储食间三座穹顶，邻户可由门厅相通。

**试搭**　为容纳玩家，把约 3.5 米直径的家庭主室放大到 9×9。削去四角，第 1、2 层砌一格厚的雪块墙。第 3、4 层各向内收 1 格，转折处搭住下一圈，第 5 层封口，每层转角补格，确保上下圈有共同投影。南面接 5×5 门厅，东面接同大的储食间，两处都留净高 2 的通口。主室中心向西移 12 格，镜像搭第二户，用有顶短廊连两家门厅。进门转右取食，再去邻家，途中不必露天。缩小时仍给储食间独立的顶，别拿一只桶代替整间房。

**灯下试样**　[雪块](https://www.minecraft.net/en-us/article/block-week-snow)可做壳，强光下也能保留。[细雪](https://www.minecraft.net/en-us/article/caves---cliffs--part-i-out-today-java)会让没穿皮革靴的玩家陷入，主路避开。[普通灯笼发光 15 级，灵魂灯笼 10 级](https://www.minecraft.net/en-us/article/taking-inventory--lantern)。在无其他光源的室内把两盏灯隔开八格，两侧紧挨灯摆一层雪和普通冰。普通灯笼旁的雪层和冰都可能融化，单靠灵魂灯笼不会。留在近处观察，别凭刚放下灯的一瞬间判断。

## 5　芬兰拉普兰 · 同一家人，两处靠岸

1946 至 1948 年，战时撤离故土的斯科尔特萨米人 Semenoff 一家在[科塔湖夏居](https://www.luontoon.fi/en/articles/skolt-homesteads-of-suomujoki)搭起架高粮仓。洗衣锅在岸边，桑拿用的烧水锅在浴屋外。八月底全家乘船前往相距 12 公里的[奥斯卡林科斯基急流冬居](https://www.luontoon.fi/en/articles/luttojoki-skolt-homestead)，次年五月返回。

**试搭**　把水程压到 64 格，水道净宽 5，沿途转弯一次。湖边从洗衣锅走 6 格到 5×5 浴屋，在门外放第二口锅。旁边立四根高 2 格的去皮原木，架 3×3 粮仓。湖边补一座 7×7 木屋，河岸另建 7×9 冬屋。先试船，再从每处下船走到屋门。返程时能从水面认出架高的小仓，才容易找到夏居的泊位。地块再小也用一段林岸隔开两地，免得季节迁居看起来像在院里换房。

## 6　南极布伦特冰架 · 要搬的是整座哈雷六号站

2013 年全面投入运行的研究站供科研和后勤人员使用。[设计事务所](https://hbarchitects.co.uk/projects/halley-vi-british-antarctic-research-station)把舱列垂直于主风向布置，两段各有能源中心，中间以桥相接。[工程团队](https://aecom.com/without-limits/?dpsfa_article=article-created-at-1491159804)记录了八舱的分工。液压腿下装有钢制滑橇，[英国自然环境研究委员会年报](https://assets.publishing.service.gov.uk/media/5a81fd31e5274a2e87dc08f3/nerc-annual-report-accounts-2016-17-web.pdf#page=11)记载全站于 2017 年 2 月完成了 23 公里的迁移。

**试搭**　从左到右排宿舍、红厅、桥、设备舱、实验室。蓝舱各 7×11，红厅 9×15，做两层，桥两头各用一对熔炉表示供能设备。用铁块支腿和石台阶滑橇把舱底架空 3 格，桥面净宽 2，桥下留出横穿雪地的路，两端外接楼梯。从床铺经餐桌走到实验台，再下到雪面，从桥下横穿。缩小可省舱内设备，保留桥缝和架空层。滑橇只作静态表达。
