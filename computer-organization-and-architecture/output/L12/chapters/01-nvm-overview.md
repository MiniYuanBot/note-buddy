---
schema_version: 1
type: "course-note"
title: "01 非易失存储器概览"
aliases: ["01 非易失存储器概览"]
course: "coa"
lecture: "L12"
section: "section-1"
excerpt: "易失存储局限、NVM 分类、新兴技术定位与 SCM"
tags: ["计算机组织与体系结构"]
---

# 01 非易失存储器概览

[本讲目录](../index.md) · [课程目录](../../index.md) · [下一节：02 电阻态与数据表示](02-resistance-states-and-data-representation.md)

> [!abstract] 本节要点
> - SRAM（6T，交叉耦合反相器自保持）和 DRAM（1T1C，电荷泄漏，需每约 64 ms refresh）断电即丢数据，属于**易失性**存储器；**非易失存储器**断电后仍能保存数据。
> - 传统 MOS 存储器：易失侧是 RAM（SRAM 不需刷新、DRAM 需刷新）；非易失侧是 ROM，分固定的 Mask ROM 和可写的 PROM，PROM 又分紫外线擦除的 EPROM 和电擦除的 EEPROM，Flash（NAND 型、NOR 型）属于 EEPROM。
> - 新兴 NVM 主要有四种：Flash、PCM、MRAM、FeRAM。PCM 被看作 DRAM 的替代（密度高几倍、延迟稍长），MRAM 被看作 SRAM 的替代（容量高几倍、延迟比 L3 SRAM 略高），Flash 延迟远高于 DRAM，但容量约为 DRAM 的 100 倍。
> - NVM 又称**存储级内存 SCM**：在“每 GB 成本—访问时间”图上，它填补易失内存和传统存储之间的空档。Flash 更靠近存储一侧，PCM 位于内存与存储之间。SCM 的各项“优点”只是相对而言，并非每种 NVM 都具备。
> - 讲义对比表：PCM 读 20–70 ns，与 DRAM 的 10–50 ns 接近，同时又像 Flash 一样非易失；Flash 读 25,000 ns、写 200,000 ns，耐久只有 $10^3$–$10^6$ 次。

## 易失性存储器的局限

前面各讲中的 SRAM 和 DRAM 有一个共同弱点：一旦断电，所存数据全部丢失。这类存储器称为**易失性存储器**（volatile memory），意思是只有在通电时才能保持信息。[^s1p2]

- **SRAM**：每个单元由 6 个晶体管组成，其中两个交叉耦合的反相器各用 2 个晶体管，另外 2 个是由 wordline 控制的访问管，连接一对互补 bitline $b$ 和 $\bar b$。写入时，两条 bitline 分别送入 1 和 0，两个反相器互相驱动，单元随即锁住这个值，只要不断电就一直保持，**不需要刷新**。[^s2b1]
- **DRAM**：每个单元只有 1 个晶体管加 1 个电容（1T1C），数据由电容中存储的电荷量表示：充电写 1，放电写 0。电容会漏电（data leak），放着不管电荷就会散失，因此必须周期性地做 **refresh**：先把电容中的数据读出，再原样写回。刷新周期约为 **64 ms**[^s2b1]。这个值不是绝对的，温度越高，需要刷新得越频繁。DRAM 单元与破坏性读的细节见 L08《02 DRAM 单元与破坏性读》。

DRAM 靠刷新可以对抗漏电，但刷新本身也要供电，所以 SRAM 和 DRAM 都无法在断电后保存数据。

## 非易失存储器的需求与历史

很多信息需要长期保存，不能一断电就消失（"We do not want to let information disappear!"）。**非易失存储器**（non-volatile memory, NVM）的定义是：断电后仍能保持已保存数据的存储器。[^s1p6]

最直观的例子是闪存 SSD：把它从电脑上拔下来放一段时间，再插回去，数据仍然在（能保存多久并非无限，见[保持错误与阵列干扰](08-retention-and-disturbance-errors.md)）。SSD 的内部组织留到后两讲专门讲，本讲只讨论 NVM 这一更大的类别。

从广义上看，只要“不通电也能长期保存信息”就算非易失，所以非易失介质几乎和人类历史一样长：

- **岩画、木简、纸**：最早的“不插电也能保存”的记录介质。
- **磁介质**（如磁带、软盘）：利用磁效应存储，磁化状态不会自行消失。
- **光盘**：通过光学或化学作用改变介质的反射特性来记录数据。
- **半导体（硅）**：出现得最晚。到半导体时代，“非易失”具体指能把电阻状态长期保留下来，这一点在[电阻态与数据表示](02-resistance-states-and-data-representation.md)中展开。

半导体非易失存储器有两个关键时间点[^s1p8]：

1. **1967 年**：Dawon Kahng（讲义拼作 Daewon Kahng）与施敏（Simon Sze）发明了第一个半导体非易失存储器，基于 P-MOSFET 和铝栅（Al-gate）工艺。施敏偏重理论，Kahng 负责把器件做出来，一般认为两人共同发明。
2. **1980 年**：舛冈富士雄（Fujio Masuoka）发明了**闪存**（flash）。闪存与 1967 年的第一个非易失存储器在结构上还有区别。

```mermaid
timeline
  title 非易失存储介质的演进（据讲义时间轴）
  早期 : 岩画 Petroglyphs
       : 木简 Mokkan
  105 年起 : 纸 Paper
  1967 : 第一个半导体非易失存储器（Kahng 与施敏）
  1980 : 舛冈富士雄发明闪存
       : 磁介质 Magnetic（1980~）
  1990 : 光盘 Optical Disk（1990~）
  2002 : 硅 Silicon（2002~，如 microSD 卡）
```

## 传统 MOS 存储器分类

今天的半导体存储器大都属于 **MOS 存储器**（MOS memory）。MOS 是金属（Metal）、氧化物（Oxide，一般看作绝缘体）和半导体（Semiconductor）三种材料的缩写，也就是“导体—绝缘体—半导体”叠成的结构。MOS 存储器按断电后能否保存数据，分为易失和非易失两支[^s1p9]：

1. **易失支：随机访问存储器 RAM**（Random Access Memory）。“随机访问”指访问任意位置的数据，延迟都相同。
   - **SRAM**：不需要刷新（No Refresh），1970 年由 Intel 推出。
   - **DRAM**：需要刷新（Refresh），同样在 1970 年由 Intel 推出。
2. **非易失支：只读存储器 ROM**（Read Only Memory）。最早的非易失半导体存储器只能读、不能写，所以叫“只读”。
   - **掩膜只读存储器 Mask ROM**（MROM，固定，Fixed）：数据在芯片流片时就直接做进去，之后不能修改。它结构最简单、成本最低，最早出现。典型用途是电动玩具里指甲盖大小的黑色小圆点芯片，里面存着固定的数据。
   - **可编程只读存储器 PROM**（Programmable ROM，可写，Writable）：只读不够用时，人们希望也能写入，于是有了 PROM。它按擦除方式又分两种：
     - **EPROM**（UV-erase，紫外线擦除）：芯片顶部有一个透明小窗，平时贴着遮光胶带。要擦除时，把芯片从电路板上拔下，撕掉胶带，用紫外线灯照射约 3 小时，擦除后再插回电路板重新 program。
     - **EEPROM**（Electrical Erase，电擦除）：不用紫外线灯，直接用电擦除再重新写入，方便得多。EEPROM 又分为传统 EEPROM（Conventional）和 **Flash**。Flash 可以看作 EEPROM 的一种，分 **NAND 型**和 **NOR 型**。笔记本电脑 SSD 用的闪存颗粒是 NAND 型。两者的阵列结构与用途见[闪存与 PCM 阵列](05-flash-and-pcm-arrays.md)。

![传统MOS存储器分类树](../assets/l12-semiconductor-memory-hierarchy.png)

图：MOS 存储器先分为易失的 RAM（SRAM 无需刷新、DRAM 需刷新）与非易失的 ROM，ROM 再分为固定的 Mask ROM 与可写的 PROM，沿 PROM → EPROM（紫外擦除）/EEPROM（电擦除）→ Flash（NAND/NOR 型）看非易失存储的演进。

图中左下角的照片是 EPROM 芯片在紫外线灯下擦除的情形，芯片中央的透明窗口清晰可见。

> [!info] 可视化资源
> [Wikipedia：EPROM](https://en.wikipedia.org/wiki/EPROM) 收录了带石英紫外擦除窗口的 EPROM 芯片照片和浮栅剖面图，可以对照理解“撕开遮光贴、紫外照射擦除、再重新 program”的流程。

> [!warning] 易错点
> - **“ROM = 只能读”是历史名称，不是现实性质。** PROM、EPROM、EEPROM、Flash 都能写入，只是写之前需要擦除，或者擦除代价很高。判断一种存储器是否易失，看断电后能否保存数据，不要看名字里有没有 “Read Only”。
> - **RAM 与 ROM 不是“随机访问”与“顺序访问”的对立。** 按字面，“随机访问存储器”的反义词应是“顺序访问存储器”，但 MOS 存储器的分类实际上是按易失 / 非易失划分的，ROM 这个名字只是沿用了最早“只读”的特点。
> - EPROM 和 EEPROM 的区别只在**擦除方式**：EPROM 要拆下芯片用紫外线照射，EEPROM 用电擦除。

## 新兴 NVM 及其定位

传统分类是几十年前的格局。当前 NVM 的发展方向是“非易失随机访问存储器”（Non-Volatile Random Access Memory），代表技术有四种：**Flash**、**PCM**、**MRAM** 和 **FeRAM**。[^s1p10]

- **Flash（闪存）**：最常见的 NVM，主要厂商有三星、SK 海力士、美光等，讲义配图是三星 3D V-NAND 芯片。
- **相变存储器（Phase Change Memory, PCM）**：Intel 的傲腾（Optane）内存用的就是 PCM 材料，产品技术名称叫 3D XPoint。
- **磁阻存储器（Magnetoresistive RAM, MRAM）**：通过改变磁化方向来改变电阻大小，再用电阻大小表示 1 或 0。最有名的厂商是 Everspin。
- **铁电存储器（Ferroelectric RAM, FeRAM）**：名字里的“铁”并不表示材料含铁。它用的是钙钛矿（perovskite）氧化物。结构和 DRAM 很像，也是 1 个晶体管加 1 个电容，只是电容换成了铁电材料，设计初衷同样是替代 DRAM。但 FeRAM 离量产还有各种挑战，是这四种介质中真正进入实际应用最难的一种。讲义中的图片是 Ramtron 的 FeRAM 芯片。

MRAM 和 FeRAM 靠什么物理机制保存电阻态，见[电阻态与数据表示](02-resistance-states-and-data-representation.md)。本讲后面只深入 Flash 和 PCM。

这几种 NVM 想取代的层次各不相同[^s2b2]：

| 技术 | 视为谁的替代 | 容量 / 密度 | 访问延迟 | 现状与代表 |
| --- | --- | --- | --- | --- |
| PCM | DRAM | 比 DRAM 高几倍 | 比 DRAM 稍长 | Intel 傲腾（3D XPoint），已停产 |
| Flash | 不与 DRAM 竞争，靠近存储 | 约为 DRAM 的 100 倍 | 远高于 DRAM | 三星、SK 海力士、美光等，已大规模量产 |
| MRAM | SRAM | 比 SRAM 高几倍 | 比 L3 cache 的 SRAM 略高 | Everspin |
| FeRAM | DRAM（结构类似 1T1C） | — | — | 量产难度最大 |

PCM 做内存在实践中的处境可以用傲腾说明[^s2b14]：

- **已经停产。**
- **性能不如纯 DRAM**：傲腾要占用内存的 DIMM 插槽，插了傲腾，这些槽就不能再插 DRAM，而它本身又比 DRAM 慢，所以很多场景下用傲腾的性能反而不如全用 DRAM。
- **适用面窄**：目前主要是数据库在用（例如阿里），大模型这类场景基本不用。

> [!warning] 易错点
> Flash 在传统分类里属于 EEPROM，在新兴 NVM 层次里也单列一项，两种说法并不矛盾：前者按擦除方式划分，后者按当前的技术路线划分。

## 存储级内存 SCM

在 DRAM 和 HDD 之间，延迟和每 GB 成本都相差好几个数量级，层次中间留下了一个大空档。NVM 的目标就是填补这个空档。

**存储级内存**（storage-class memory, SCM）和 NVM 指的是同一类东西：它当作**内存**使用，同时又具备**存储**的特性，即非易失、容量大。所以有人说 SCM，有人说 NVM，讲的是同一回事。[^s1p11]

讲义上的“每 GB 成本—访问时间”图（两轴均为对数刻度）可以这样读：

1. **坐标**：横轴是每 GB 成本（\$/GB），越往右越贵；纵轴是访问时间（秒），越往上越慢。
2. **两端**：SRAM 和 DRAM（易失，黄色）位于右下角，成本高、访问快，圈为 Memory。HDD（非易失，绿色）位于左上角，成本低、访问慢，圈为 Storage。按图读数，SRAM 约在 $10^{-9}$ s、每 GB 数百美元量级，DRAM 约在 $10^{-8}$ s、每 GB 约十美元，HDD 约在 $10^{-3}$ s、每 GB 几美分。
3. **中间**：NAND（Flash）约在 $10^{-5}$–$10^{-4}$ s，仍落在 Storage 圈内，更接近存储。PCM 约在 $10^{-7}$–$10^{-6}$ s、每 GB 约 1 美元，正好落在介于内存与存储之间的 Storage-Class Memory 圈中。

![SCM在成本与访问时间图上的位置](../assets/l12-scm-position.png)

图：横轴为每 GB 成本、纵轴为访问时间（均为对数刻度），注意 PCM 落在 Storage 与 Memory 两个圈之间的 Storage-Class Memory 区域，右侧方框列出 SCM 期望具备的五项特性。

上图右侧列出了 SCM 通常追求的五项特性：

- **可扩展性**（scalability）。
- **高可靠性**（high reliability）。
- **长寿命**（long endurance），即可承受更多次写入。
- **单元可编程多种电阻态**（multiple programming resistance states）：例如 PCM 允许在一个单元里写入多个电阻状态，从而存多个比特，见[多级单元与 ISPP](06-multi-level-cell-and-ispp.md)。
- **器件间差异小**（low device-to-device variation）：不同器件之间的特性变化较小，一致性更好。

> [!warning] 易错点
> 这五项特性都是**相对的**，不能指望每种 NVM 都同时满足。某种 NVM 有这几项，另一种有那几项。比如说一个 NVM“不支持多电阻态”，它照样属于 SCM / NVM。

### 定量对比：NVM 技术对比表

> [!info] 依据讲义整理
> 本小节的 NVM 技术对比表（讲义 p119–p120）课上没有讲解，以下根据讲义整理。

前面关于定位的说法大多是定性的，例如“延迟稍长”“容量高几倍”。讲义最后用一张表从七个维度量化比较了四种非易失技术和两种传统介质，数据来自 H. Bahn 2020 年的论文。[^s1p119]

| 指标 | Memristor | STT-MRAM | PCM | DRAM | Flash | HDD |
| --- | --- | --- | --- | --- | --- | --- |
| 成熟度 | 原型 | 原型 | 产品 | 产品 | 产品 | 产品 |
| 读时间（ns） | < 10 | 10–30 | 20–70 | 10–50 | 25,000 | $5\text{–}8\times10^{6}$ |
| 写时间（ns） | 20–30 | 13–95 | 50–500 | 10–50 | 200,000 | $5\text{–}8\times10^{6}$ |
| 每比特面积（$F^2$） | 4 | 14–64 | 8–16 | 6–8 | 4–8 | n/a |
| 每比特能耗（pJ） | 0.1–3 | 0.1–1 | 2–100 | 2–4 | $10^{1}\text{–}10^{4}$ | $10^{6}\text{–}10^{7}$ |
| 保持时间 | > 10 年 | 数周 | < 10 年 | < 1 秒 | 约 10 年 | 约 10 年 |
| 耐久（次） | 约 $10^{12}$ | $10^{15}$ | $10^{7}\text{–}10^{8}$ | $> 10^{17}$ | $10^{3}\text{–}10^{6}$ | $10^{15}$? |
| 3D 能力 | 有 | 无 | 无 | 无 | 有 | n/a |

![六种存储技术对比表](../assets/l12-nvm-comparison-table.png)

图：按成熟度、读写时间、每比特面积、每比特能耗、保持时间、耐久度与 3D 能力对比 Memristor、STT-MRAM、PCM、DRAM、Flash 与 HDD，红框强调 Memristor 与 STT-MRAM 仍处于原型阶段；再看 PCM 读写为几十到几百纳秒、接近 DRAM，而保持时间接近 Flash。

原表用颜色标示优劣：绿色较好，黄色居中，红色较差。逐行读表可以得到以下结论：

1. **成熟度**：Memristor（忆阻器）和 STT-MRAM 目前还没有作为真正的产品发布。讲义注明市面上有 STT-MRAM 产品，但似乎尚不成熟。PCM、DRAM、Flash、HDD 都已是产品。
2. **读写速度**：PCM 读 20–70 ns，与 DRAM 的 10–50 ns 同一量级，这正是讲义的结论“PCM 像 Flash 一样非易失，性能却接近 DRAM”的依据[^s1p120]。PCM 写 50–500 ns，明显慢于读，读写不对称；原因见[相变存储单元](04-phase-change-memory-cell.md)中的 SET/RESET 脉冲。Flash 读 25,000 ns（25 µs）、写 200,000 ns（200 µs），比 DRAM 慢三到四个数量级。HDD 读写都在毫秒级（$5\text{–}8\times10^{6}$ ns）。
3. **每比特面积**：面积越小，密度越高。Memristor 为 $4F^2$，Flash 为 $4\text{–}8F^2$，最紧凑。DRAM 为 $6\text{–}8F^2$，PCM 为 $8\text{–}16F^2$，STT-MRAM 为 $14\text{–}64F^2$，最大。
4. **每比特能耗**：Memristor 和 STT-MRAM 最低（约 0.1 pJ 量级起），DRAM 为 2–4 pJ，PCM 为 2–100 pJ，Flash 为 $10^{1}\text{–}10^{4}$ pJ，HDD 高达 $10^{6}\text{–}10^{7}$ pJ。
5. **保持时间**：DRAM 不到 1 秒，所以必须周期性刷新。STT-MRAM 仅数周。PCM 不到 10 年，Flash 和 HDD 约 10 年，Memristor 超过 10 年。
6. **耐久**：Flash 只有 $10^{3}\text{–}10^{6}$ 次，是表中最差的（擦写次数的含义见[多级单元与 ISPP](06-multi-level-cell-and-ispp.md)中的 P/E 周期）。PCM 为 $10^{7}\text{–}10^{8}$ 次，比 Flash 好，但远不如 DRAM 的 $>10^{17}$ 次。
7. **3D 能力**：只有 Memristor 和 Flash 能做三维堆叠。Flash 已有 3D NAND 产品，这也是它容量能远超 DRAM 的原因之一。

> [!note] 补充解释
> $F$ 是工艺的**特征尺寸**（feature size），即该工艺能做出的最小线宽。把每比特面积写成 $F^2$ 的倍数，不同工艺节点的芯片就能直接比较单元本身的紧凑程度。

> [!warning] 易错点
> 这张表里 STT-MRAM 标为“原型”，而前面的新兴 NVM 层次中已经有 Everspin 的 MRAM 芯片，两者并不冲突：表格作者也注明 STT-MRAM 有产品，只是还不成熟。另外，PCM 的读延迟接近 DRAM，不等于它能全面替代 DRAM：它的写延迟和耐久都明显落后于 DRAM。

> [!question]- 自测：为下面三个场景各选一种存储器，并说明理由。（1）电动玩具里存一段固定的提示音，要求成本最低；（2）几十年前的设备固件偶尔要升级，愿意把芯片拔下来处理；（3）希望在同样面积下把末级缓存做大几倍，可以接受延迟略高于 SRAM。
> （1）Mask ROM：数据在流片时就做进芯片，不需要改写，结构最简单，成本最低。（2）EPROM：可以重新编程，但擦除时必须拔下芯片，撕掉透明窗口上的遮光贴，用紫外线照射约 3 小时。（3）MRAM：它被定位为 SRAM 的替代，容量比 SRAM 高几倍，延迟只比 L3 SRAM 略高。

> [!question]- 自测：按对比表估算：某个数据单元被一个热点变量反复改写，每 1 µs 写一次。如果它存放在 PCM 中，最快多久会达到耐久上限？存放在 DRAM 中呢？由此看，“PCM 读延迟接近 DRAM”能说明它可以直接替换 DRAM 吗？
> 每秒写 $10^{6}$ 次。PCM 耐久上限按 $10^{8}$ 次计，约 $10^{8}/10^{6}=100$ 秒就会写到上限；按 $10^{7}$ 次计只要 10 秒。DRAM 超过 $10^{17}$ 次，约需 $10^{11}$ 秒以上，大约三千年，实际上不必担心。所以不能直接替换：PCM 只是读延迟接近 DRAM，写延迟（50–500 ns）和耐久都明显落后。

> [!question]- 自测：同学甲说：“DRAM 也能长时间保存数据，只要按 64 ms 刷新就行，所以它其实也算非易失。”同学乙说：“某种新器件不支持一个单元存多个电阻态，所以它不算 SCM。”两人的说法各错在哪里？
> 甲错：刷新本身要供电，一断电就无法刷新，电容电荷漏光、数据丢失，所以 DRAM 是易失的。对比表中 DRAM 的保持时间不到 1 秒，正说明它离不开刷新。乙错：SCM 的五项特性（可扩展、高可靠、长寿命、多电阻态、器件间差异小）都是相对的，不要求每种 NVM 全部具备。只要能当内存用、又非易失且容量大，就属于 SCM / NVM。

> [!info]- 来源
> - L12-NVM.pdf：PDF p.2, 6, 8–11, 119–120
> - L12.docx：DOCX body 1–87, 370–407

[^s1p2]: L12-NVM.pdf-PDF p.2
[^s2b1]: L12.docx-DOCX body 1-41
[^s1p6]: L12-NVM.pdf-PDF p.6
[^s1p8]: L12-NVM.pdf-PDF p.8
[^s1p9]: L12-NVM.pdf-PDF p.9
[^s1p10]: L12-NVM.pdf-PDF p.10
[^s2b2]: L12.docx-DOCX body 42-64
[^s2b14]: L12.docx-DOCX body 370-407
[^s1p11]: L12-NVM.pdf-PDF p.11
[^s1p119]: L12-NVM.pdf-PDF p.119
[^s1p120]: L12-NVM.pdf-PDF p.120

[本讲目录](../index.md) · [课程目录](../../index.md) · [下一节：02 电阻态与数据表示](02-resistance-states-and-data-representation.md)
