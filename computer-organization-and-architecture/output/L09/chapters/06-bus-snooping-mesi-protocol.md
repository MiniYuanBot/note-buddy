---
schema_version: 1
type: "course-note"
title: "06 总线监听与 MESI 协议"
aliases: ["06 总线监听与 MESI 协议"]
course: "coa"
lecture: "L09"
section: "section-6"
excerpt: "总线监听、VI 协议与 MESI 全部转换"
tags: ["计算机组织与体系结构"]
---

# 06 总线监听与 MESI 协议

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：05 TSO 与松弛一致性模型](05-tso-relaxed-consistency-models.md) · [下一节：07 协议变体与多级缓存](07-coherence-protocol-variants-multilevel.md)

> [!abstract] 本节要点
> - 缓存一致性关心的是**单个缓存块**上各次访问的局部顺序；做法是“每个缓存块加状态位 + 每个缓存配一个总线监听器（bus snooper）”，监听器捕获总线事务并修改本地块状态。
> - 写直达 VI 协议：写操作同时更新内存，别的缓存监听命中（snoop hit）就把该块置为 I；之后访问 I 块即缺失，从内存重新取并回到 V。
> - 写回缓存不更新内存，必须显式在总线上广播失效；MESI 四态：M（唯一且比内存新）、E（唯一且与内存相同）、S（可能有多份）、I（本地副本已过时）。
> - 处理器侧转换：I 读缺失按有无共享者进入 E 或 S，I 写缺失经 BusRdX 进入 M；E 写静默升级为 M；S 写发 BusRdX 进入 M；各态读命中不变，M 读写都不变。
> - 监听侧转换：捕获 BusRd 时 E、M、S 都降为 S，捕获 BusRdX 时都变为 I；只有 M 用 Flush（同时更新内存），其余用 Flush\*（只给请求者，内存不写）。

## 缓存一致性的核心思路

多个处理器都缓存了同一地址的副本时，一个处理器只在本地更新，其他处理器读到的仍是旧值。例如内存和三个缓存里都是 $X=-100$，某处理器把自己缓存中的 $X$ 改成 $505$，另两个处理器再读 $X$ 时得到的还是 $-100$，系统进入不一致状态。[^s2p37]（为什么多处理器会出现本地副本问题，以及它与内存一致性的区别，见[多处理器与共享内存挑战](03-multiprocessor-shared-memory-challenges.md)。）

缓存一致性（Cache Coherence）讨论的是**对每个缓存块访问的局部顺序**（local ordering of accesses to each cache block）。[^s2p36] 它的目标是：某个副本一旦被更新，其他所有副本都能“看到”这次更新，即持续跟踪本地缓存中数据块的状态，并在所有本地缓存之间做同步。[^s2p38]

实现上需要两样东西：

1. **缓存块状态**：给每个缓存块（cache line）增加额外的状态位，标明这个副本当前处于什么情况，例如是否有效、是否独占、是否被修改。
2. **总线监听器**（bus snooper）：一个额外的硬件，持续“侦听”共享总线。它捕获本处理器或其他监听器发到总线上的存储事务（memory transaction），并据此修改本地缓存中数据块的状态。[^s2p38]

两者结合，就能保证某个处理器的本地副本更新后，其他处理器的本地副本随之失效或更新。下图中 P1 把 $X$ 写为 $505$，这次写作为事务出现在总线上；P0 的 snooper 捕获（capture）该事务，并据此修改自己缓存中 $X$ 所在块；内存中仍是 $X=-100$。

![总线监听器捕获总线事务](../assets/l09-bus-snooper.png)

图：P0 与 P1 的缓存旁各有一个 Snooper，它捕获总线上其他处理器的事务并据此修改本地缓存块状态，注意每个缓存行末尾的状态位。

> [!tip] 课堂强调
> 原理很简单，实际实现比这复杂得多。最简单的情形是写直达缓存，写回缓存上的 MESI 则复杂得多。[^s3b9]

## 写直达缓存的 VI 协议

写直达（write-through）与写回（write-back）策略见 L06 缓存。写直达缓存每次写本地副本时都会同时更新主存，所以内存总是最新的，一致性协议只需要处理“别人的缓存还留着旧副本”这一个问题。

**写直达一致性协议**（WT coherence protocol）中，snoop controller 的规则是：[^s2p40]

1. 若某数据块被**其他**处理器更新，而本地缓存中也有该块，就称为**监听命中**（snoop hit）。监听命中时，把本地这个块置为失效。
2. 处理器访问已失效的块时，必须到（全局的）主存去取数据。

每个块只需要两种状态：

- **V（Valid）**：缓存内容 = 内存内容。
- **I（Invalid）**：缓存内容 ≠ 内存内容。

```mermaid
stateDiagram-v2
  V --> I : 监听到其他处理器的写（snoop hit）
  I --> V : 本地访问缺失，从主存取数
  V --> V : 本地读写（写同时更新主存）
```

> [!example] 例：STORE 与 LOAD 场景
> 初始：P1、P2 的缓存都保存 `Hi`，状态都是 V；主存中也是 `Hi`。
>
> **STORE**：[^s2p41]
> 1. P1 把 `Hi` 改为 `Bye`。
> 2. 由于写直达，主存立即被更新为 `Bye`。
> 3. P2 的 snooper 捕获总线上的这个写信号，把自己的块置为 I。此时 P1 为 V `Bye`，P2 为 I `Hi`。
>
> **LOAD**：[^s2p42]
> 1. P2 访问该数据，块是 I，于是发生缓存缺失。
> 2. P2 从主存加载 `Bye`。
> 3. P2 的块状态改为 V。此时 P1、P2 都是 V `Bye`。

> [!info] 可视化资源
> [Vivio：写直达（VI）一致性协议交互动画](https://www.scss.tcd.ie/Jeremy.Jones/vivio/caches/writeThroughHelp.htm)：先玩这个 VI 动画，看一次写如何同时更新内存并使其他缓存失效，再对比下面 MESI 中写回带来的 M 态和额外总线事务。

## 写回缓存与 MESI 四状态

写回缓存（write-back cache）中，处理器更新本地副本时**不会**更新主存。[^s2p44] 内存可能是旧的，别的缓存也就无法靠“观察内存写”得知更新，因此 snoop controller 必须**显式**通知其他 snoop controller，即通过总线发送失效（invalidate）信号。

写回缓存上经典的协议是 **MESI**，每个块处于以下四种状态之一：[^s2p44]

| 状态 | 含义 | 本缓存是否唯一副本 | 与内存是否相同 |
| --- | --- | --- | --- |
| **M 已修改**（Modified） | 该块已被本处理器修改 | 是：整个系统中只有这里是最新的 | 否：内存是旧值 |
| **E 独占**（Exclusive） | 唯一的缓存副本，内容与内存相同 | 是：缓存中只有这一份 | 是：本缓存与内存都是最新的 |
| **S 共享**（Shared） | 不是唯一副本，被别的缓存共享 | 否：可能有多个缓存持有最新副本 | 是 |
| **I 无效**（Invalid） | 数据已被其他处理器更新 | — | 本地副本已过时 |

M 与 E 的区别在于内存：两者都是缓存中的唯一副本，但 M 的副本比内存新，E 的副本和内存一样新。I 只说明**本地**副本是旧的；最新的数据可能在别的处理器缓存里，也可能在内存里。[^s3b9]

> [!tip] 课堂强调
> MESI 是经典协议，但不同人有不同实现，网上搜索或询问 AI 工具会得到不同的版本。这里采用带 Flush/Flush\* 的版本，状态转换以下文为准。[^s3b9]

## 处理器请求、总线事务与 Flush/Flush\*

状态转换由两类事件驱动。**处理器请求**是本处理器主动发起的，只有两种：[^s2p45]

- **PrRd**：处理器读（processor read）。
- **PrWr**：处理器写（processor write）。

**总线事务**由 bus snooper 发到总线上，共三种：[^s2p45]

- **BusRd**：PrRd 在缓存中缺失时发出，请求读取数据。
- **BusRdX**：对一个**不处于 E 或 M 状态**的块发出 PrWr 时发出，即“为写而读、要求独占”（X 表示 exclusive）。它的作用是让其他副本全部失效；块处于 I（写缺失）或 S（写共享副本）时都要发。
- **BusWB**：因替换（replacement）而写回。缓存满了要把某些行写回内存时使用；它**不影响**状态，所以状态图里没有它。

另外，snooper 响应别人的请求时有两种供数操作：[^s2p45]

- **Flush**：把数据放到总线上，**内存和请求者都接收**这份拷贝。
- **Flush\***：只由**供数者**（data supplier）发出，其他共享者不动作，**只有请求者**接收这份拷贝，内存不更新。

最早的实现只有 Flush，Flush\* 是后来加入的硬件优化，带来两点好处：[^s3b10]

1. 内存访问慢，每次 Flush 都写内存会有额外开销。很多时候并不需要更新内存（例如供数方的数据本来就和内存相同），Flush\* 只把数据交给请求者，不访问内存。
2. 可能有多个处理器同时持有最新副本，第一个响应的处理器发出 Flush\* 后，其他持有相同数据的处理器就不必再发送，减少重复通信。

状态图里，转换标签写成“事件 / 动作”：斜杠左边是发生的事件，右边是本处理器或其 snooper 采取的动作，`---` 表示不发出任何总线事务。蓝色边是 P1 自己发起的请求（处理器侧），红色虚线边是 P1 的 snooper 对其他处理器总线事务的反应（监听侧）。状态 M、E、S、I 都指 cache1 中该块的状态。[^s2p46]

![MESI 协议状态转换图](../assets/l09-mesi-state-diagram.png)

图：MESI 四状态转换图，蓝色实线是本处理器发出的 PrRd 或 PrWr 引起的转换，红色虚线是监听到其他处理器的 BusRd 或 BusRdX 引起的转换；只有 M 态被监听命中时用 Flush（数据同时写回内存），其余监听响应都用 Flush\*（只把数据交给请求者）。

## MESI 状态转换

### 处理器侧（蓝色）转换

蓝色边共 8 条，按当前状态列出如下。[^s2p46]

| 当前状态 | 事件 / 动作 | 新状态 | 说明 |
| --- | --- | --- | --- |
| I | PrRd / BusRd (not-S) | E | 读缺失，且没有其他缓存持有该块，从内存取数 |
| I | PrRd / BusRd (S) | S | 读缺失，其他缓存持有该块，由其供数 |
| I | PrWr / BusRdX | M | 写缺失，取得独占数据后写入 |
| E | PrRd / --- | E | 读命中 |
| E | PrWr / --- | M | 写命中，静默升级，不发总线事务 |
| S | PrRd / --- | S | 读命中 |
| S | PrWr / BusRdX | M | 写共享副本，先让其他副本失效 |
| M | PrRd, PrWr / --- | M | 唯一最新副本就在本地，读写都无需通知别人 |

BusRd 后的 (S) / (not-S) 表示总线上是否有其他缓存回应“我持有该块”：有其他缓存的 snooper 发出共享信号（shared signal）并供数时为 (S)，否则为 (not-S)，数据来自内存。[^s2p52]

### 监听侧（红色）转换

红色边共 6 条，只有 M 态的两条用 Flush。[^s2p46]

| 当前状态 | 捕获的事务 / 动作 | 新状态 | 内存是否更新 |
| --- | --- | --- | --- |
| E | BusRd / Flush\* | S | 否（本来就相同） |
| M | BusRd / Flush | S | 是，内存同时更新为最新值 |
| S | BusRd / Flush\* | S | 否 |
| E | BusRdX / Flush\* | I | 否 |
| M | BusRdX / Flush | I | 是 |
| S | BusRdX / Flush\* | I | 否 |

记忆规则：别人**读**，我降为 S；别人**写**（BusRdX），我变为 I；只有我处于 M（数据比内存新）时用 Flush 把内存一起更新，其余情况用 Flush\*。I 状态不持有数据，不响应。

> [!warning] 易错点
> - **E→M 不发总线事务**：E 已保证缓存中没有别的副本，写时不必通知任何人。S→M 则必须发 BusRdX，因为别的缓存可能还有副本。
> - **BusRdX 不只在写缺失时发**：凡是对不处于 E/M 的块写（I 或 S）都要发。
> - **M 捕获 BusRdX 后用 Flush 更新了内存，内存仍然不是最新的**：请求者随后会写入新值并进入 M，内存再次落后。
> - **BusWB 不改变状态**，只是替换时的写回，不要在状态图上给它画边。

### 逐场景推演

以下场景均从 P1 的视角描述，“P1 状态”指 cache1 中该块的状态；DataN 表示数据的第 N 个版本。

**P1 自己发起的请求（蓝色边）**

1. **冷缺失（not-S）**：P1、P2 都是 I，内存中为 Data0。P1 发出 PrRd 但冷缺失，P2 也没有该数据。P1 的 snooper 发出 BusRd，从内存读取 Data0；P1 状态 I→E（唯一缓存副本且与内存相同）。[^s2p47]
2. **读本地副本（E）**：P1 为 E Data0，发出 PrRd 并命中，状态保持 E，不做任何操作（PrRd / ---）。[^s2p48]
3. **写本地副本（E）**：P1 为 E Data0，发出 PrWr，把缓存内容改为 Data1，状态 E→M（PrWr / ---）。此时 P1 拥有唯一且比内存新的副本，内存仍为 Data0；整个过程不发任何总线事务。[^s2p49]
4. **本地副本（M）上的读写**：P1 为 M Data1，再发 PrRd 或 PrWr（例如写成 Data2），状态保持 M。唯一最新副本就在本地，其他缓存都是 I，无需告诉任何人。[^s2p50]
5. **写缺失**：P1 为 I，P2 为 E Data0。P1 发出 PrWr 但冷缺失。P1 的 snooper 发出 BusRdX，P2 的 snooper 捕获它，发出共享信号并把 Data0 通过总线交给 P1，随后 P2 置为 I（P1 将成为最新副本的唯一持有者）。P1 状态 I→M，再把数据写为 Data1。[^s2p51]
6. **冷缺失（S）**：P1 为 I，P2 为 E Data0。P1 发出 PrRd 但冷缺失。P1 的 snooper 发出 BusRd，P2 的 snooper 捕获它，发出共享信号并供数；P2 由 E→S（因为这只是读），P1 由 I→S。现在有两份 S 副本。[^s2p52]
7. **读共享副本**：P1、P2 都是 S Data0，P1 发出 PrRd 命中，状态保持 S，不做任何操作。[^s2p53]
8. **写共享副本**：P1、P2 都是 S Data0，P1 发出 PrWr。P1 的 snooper 发出 BusRdX，让其他副本全部失效（P2→I）；P1 状态 S→M，写为 Data1。[^s2p54]

> [!tip] 课堂强调
> 写共享副本时，P1 本地已有 S 状态的数据，因此不需要等 P2 把数据发过来，只需让其他副本失效即可。[^s3b11]

**P1 的 snooper 捕获他人事务（红色边）**

9. **捕获 BusRd（S）**：P1 为 S Data0，另设 P3 也持有 Data0（S）。P2 读缺失，其 snooper 发出 BusRd。P1 的 snooper 捕获后用 Flush\* 把数据交给 P2，内存不更新；P1 保持 S，P2 装入 Data0 并进入 S。[^s2p55]
10. **捕获 BusRd（E）**：P1 为 E Data0，P2 读缺失并发出 BusRd。P1 的 snooper 捕获后 Flush\* 供数；因为数据与内存相同，内存不需要更新。P1 由 E→S，P2 也进入 S。[^s2p56]
11. **捕获 BusRd（M）**：P1 为 M Data1，内存为旧的 Data0。P2 读缺失并发出 BusRd。P1 的 snooper 捕获后用 **Flush** 把 Data1 放到总线上，P2 和内存同时接收，内存更新为 Data1。P1 由 M→S，P2 为 S Data1。[^s2p57]
12. **捕获 BusRdX（E）**：P1 为 E Data0，P2 写缺失并发出 BusRdX。P1 的 snooper 捕获后用 Flush\* 把 Data0 交给 P2，并把本地块置为 I。P2 拿到 Data0 后写为 Data1，进入 M。[^s2p58]
13. **捕获 BusRdX（M）**：P1 为 M Data1，内存为 Data0。P2 写缺失并发出 BusRdX。P1 的 snooper 用 **Flush** 把 Data1 同时交给内存和 P2，P1 由 M→I。P2 随后把 Data1 更新为 Data2 并进入 M。此时内存是 Data1，仍不是最新，最新值只在 P2。[^s2p59]
14. **捕获 BusRdX（S）**：P1、P3 都是 S Data0，P2 写缺失并发出 BusRdX。P1 的 snooper 用 Flush\* 把 Data0 交给 P2（数据与内存相同，不必写内存），P1 由 S→I。P2 把 Data0 更新为 Data1 并进入 M。[^s2p60]

以上 14 个场景覆盖了 MESI 状态图中的全部转换。

> [!info] 可视化资源
> [Vivio（都柏林圣三一学院）：MESI 交互动画](https://www.scss.tcd.ie/jeremy.jones/VivioJS/caches/MESIHelp.htm)：亲手点 CPU 的读写按钮，观察 I→E→M、被 BusRd 监听后 M→S 并由缓存供数等转换；注意该动画的变体中写 S 态行采用写直达，与上文的 BusRdX 处理略有不同。

> [!example] 例：三处理器访问序列的完整推演
> 三个处理器 P1、P2、P3 的写回缓存初始都不含块 $X$（全为 I），内存中 $X$ 为 D0。依次执行：P1 读 → P2 读 → P2 写（得 D1）→ P1 读 → P3 写（得 D2）。
>
> | 步骤 | 总线事务 / 响应 | P1 | P2 | P3 | 内存 |
> | --- | --- | --- | --- | --- | --- |
> | 初始 | — | I | I | I | D0 |
> | P1 读 | BusRd (not-S)，内存供数 | E | I | I | D0 |
> | P2 读 | BusRd；P1 Flush\* | S | S | I | D0 |
> | P2 写 | BusRdX；P1 S→I（Flush\*） | I | M（D1） | I | D0 |
> | P1 读 | BusRd；P2 Flush（M→S） | S（D1） | S（D1） | I | D1 |
> | P3 写 | BusRdX；P1、P2 S→I（Flush\*） | I | I | M（D2） | D1 |
>
> 1. 第 3 步 P2 从 S 写，必须发 BusRdX；如果 P2 当时是 E，就会静默变为 M。
> 2. 第 4 步 P2 处于 M，响应 BusRd 用的是 Flush，所以内存从 D0 变为 D1。
> 3. 第 5 步后内存为 D1，最新值 D2 只在 P3 中，直到 P3 被别人读（Flush）或替换写回（BusWB）。

> [!question]- 自测：P1 的块处于 E，P1 写它；若换成 P1 处于 S 时写它，两者在总线上有什么不同？
> E 时：PrWr / ---，直接 E→M，总线上什么都不发，因为 E 保证没有其他缓存副本。S 时：PrWr / BusRdX，S→M，必须发 BusRdX 让其他 S 副本失效（它们用 Flush\* 响应并变为 I）；P1 本地已有数据，不必等待别人供数。

> [!question]- 自测：P1 为 M（Data1），内存为 Data0。P2 先读该块，P3 再写该块（写为 Data2）。每一步后 P1 的状态和内存内容是什么？
> P2 读：P2 发 BusRd，P1 处于 M，执行 BusRd / Flush，内存和 P2 都拿到 Data1；P1 变为 S，内存为 Data1。P3 写：P3 发 BusRdX，P1、P2 都处于 S，执行 BusRdX / Flush\*，变为 I；P3 进入 M 并写为 Data2。此时 P1 为 I，内存仍为 Data1，最新值 Data2 只在 P3。

> [!question]- 自测：写直达 VI 协议里，P2 的块是 I，P1 又对同一块写了一次。P2 下次读时数据从哪里来？为什么写回缓存不能照搬这个做法？
> 从主存来：写直达时每次写都立即更新主存，所以 P2 读缺失后从主存加载最新值，状态回到 V。写回缓存的写不更新内存，内存可能是旧值，而且别人无法通过观察内存写得知更新；因此需要 snooper 显式广播失效（BusRdX），并由持有最新副本的缓存用 Flush/Flush\* 供数。

> [!info]- 来源
> - L09-multiprocessor.pdf：PDF p.36–60
> - L09.docx：DOCX body 241–323

[^s2p37]: L09-multiprocessor.pdf-PDF p.37
[^s2p36]: L09-multiprocessor.pdf-PDF p.36
[^s2p38]: L09-multiprocessor.pdf-PDF p.38
[^s3b9]: L09.docx-DOCX body 241-271
[^s2p40]: L09-multiprocessor.pdf-PDF p.40
[^s2p41]: L09-multiprocessor.pdf-PDF p.41
[^s2p42]: L09-multiprocessor.pdf-PDF p.42
[^s2p44]: L09-multiprocessor.pdf-PDF p.44
[^s2p45]: L09-multiprocessor.pdf-PDF p.45
[^s3b10]: L09.docx-DOCX body 272-298
[^s2p46]: L09-multiprocessor.pdf-PDF p.46
[^s2p52]: L09-multiprocessor.pdf-PDF p.52
[^s2p47]: L09-multiprocessor.pdf-PDF p.47
[^s2p48]: L09-multiprocessor.pdf-PDF p.48
[^s2p49]: L09-multiprocessor.pdf-PDF p.49
[^s2p50]: L09-multiprocessor.pdf-PDF p.50
[^s2p51]: L09-multiprocessor.pdf-PDF p.51
[^s2p53]: L09-multiprocessor.pdf-PDF p.53
[^s2p54]: L09-multiprocessor.pdf-PDF p.54
[^s3b11]: L09.docx-DOCX body 299-323
[^s2p55]: L09-multiprocessor.pdf-PDF p.55
[^s2p56]: L09-multiprocessor.pdf-PDF p.56
[^s2p57]: L09-multiprocessor.pdf-PDF p.57
[^s2p58]: L09-multiprocessor.pdf-PDF p.58
[^s2p59]: L09-multiprocessor.pdf-PDF p.59
[^s2p60]: L09-multiprocessor.pdf-PDF p.60

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：05 TSO 与松弛一致性模型](05-tso-relaxed-consistency-models.md) · [下一节：07 协议变体与多级缓存](07-coherence-protocol-variants-multilevel.md)
