---
schema_version: 1
type: "course-note"
title: "07 协议变体与多级缓存"
aliases: ["07 协议变体与多级缓存"]
course: "coa"
lecture: "L09"
section: "section-7"
excerpt: "四种协议变体的取舍与 snoop filter"
tags: ["计算机组织与体系结构"]
---

# 07 协议变体与多级缓存

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：06 总线监听与 MESI 协议](06-bus-snooping-mesi-protocol.md) · [下一节：08 目录式一致性与工业实例](08-directory-coherence-case-studies.md)

> [!abstract] 本节要点
> - 一致性协议的状态数是一种权衡：状态少，每行要存的状态位少，但某些访问模式只能用额外的总线事务或内存更新来弥补；状态多，通信代价小，但协议更复杂。
> - **MEI**（PowerPC 755）没有 S：读一个已被别的处理器读过的块时，MESI 只需 I→S（BusRd），MEI 必须发 BusRdX 使对方副本失效，自己进入 E；多个处理器反复读同一数据时代价很大。
> - **MSI**（RISC-V）没有 E：首次读进入 S，之后本地写必须发 BusRdX 失效其他副本（S→M）；MESI 中 E→M 是 PrWr/--，不产生总线操作。
> - **MOESI**（AMD Opteron、UltraSPARC）加 Owned：M 块被其他处理器读时 M→O（BusRd/--），不像 MESI 那样 Flush 到内存；**MESIF**（Intel Nehalem）加 Forward：多个共享者中只有 F 态处理器发送数据，发送后 F 转给新请求者、原 F 变 S。Flush\* 的去重是概率性的，F 是确定的。
> - 多级缓存用 **snoop filter**：L2 包含 L1（inclusive），L2 没有的块不必转发给 L1；L2 行被逐出时强制逐出对应 L1 行（back invalidation）；L1 必须是写直达，否则 L1 与 L2 的内容不一致。

## 状态数的取舍

MESI 并不是唯一的缓存一致性协议，实际处理器中存在许多变体。理解它们最有效的方法是以 MESI 为基准，看每个变体**删掉或增加一个状态**之后，哪一条状态转换变了、代价出现在哪里。MESI 的四个状态、总线事务（BusRd、BusRdX）与 Flush/Flush\* 的含义见[总线监听与 MESI 协议](06-bus-snooping-mesi-protocol.md)，本节直接使用这些记号。

作为对照基准，MESI 中与本节比较相关的几条转换是（以处理器 1 的视角，蓝色为本处理器发起，红色为监听到其他处理器的事务）：[^s2p62]

- I --PrRd/BusRd(S)--> S：读缺失且其他缓存有副本，进入 S；
- I --PrRd/BusRd(not-S)--> E：读缺失且没有其他副本，进入 E；
- E --PrWr/---> M：本地唯一副本被写，不需要任何总线操作；
- M --BusRd/Flush--> S：别的处理器读本处理器已修改的块，要把数据 Flush 回内存（同时更新内存），自己降为 S。

取舍的一般规律是：[^s3b11]

1. **状态越少**：每个缓存行需要保存的状态位越少，硬件越简单；但有些访问场景无法用现有状态精确表达，只能付出额外的总线事务或内存访问作为惩罚（penalty）。
2. **状态越多**：可以针对特定场景省掉通信或内存更新，代价是协议更复杂。[^s3b14]

| 协议 | 相对 MESI 的变化 | 代表处理器 | 关键差异的转换 | 结果 |
| --- | --- | --- | --- | --- |
| MEI | 去掉 S | PowerPC 755 | 读别人已读过的块：I --PrRd/BusRdX--> E（MESI：I --PrRd/BusRd--> S） | 开销：每次读都要失效他人副本 |
| MSI | 去掉 E | RISC-V | 首次读进入 S；写：S --PrWr/BusRdX--> M（MESI：E --PrWr/---> M） | 开销：私有数据的首次写也要广播失效 |
| MOESI | 增加 O | AMD Opteron、UltraSPARC | 别人读脏块：M --BusRd/---> O（MESI：M --BusRd/Flush--> S） | 收益：不必更新主存 |
| MESIF | 增加 F | Intel Nehalem | 多个共享者时只有 F 态缓存响应 BusRd 并发送数据 | 收益：去掉重复数据传输 |

## 去掉一个状态：MEI 与 MSI

### MEI 协议（PowerPC 755）

**MEI 协议**（MEI protocol）只有 Modified、Exclusive、Invalid 三个状态，没有 Shared。没有 S 意味着同一个块在任何时刻最多只能存在于**一个**处理器的缓存中（外加内存中的那份）：一旦某个缓存持有它，就是 E 或 M，即“唯一副本”。[^s2p63]

比较两种协议在两种读场景下的行为：

1. **首次读**（还没有任何处理器读过）：MEI 和 MESI 的初始状态都是 I，读缺失后都得到唯一副本，没有区别。
2. **读一个已经被别的处理器读过的块**：
   - MESI：发 BusRd，对方保留副本，自己从 I 进入 S，两份副本共存；
   - MEI：没有 S 可进入，只能进入 E，而 E 要求“只有自己有唯一副本”，所以必须发 BusRdX，把其他处理器的副本全部失效，然后自己从 I 进入 E。图中这条 I --PrRd/BusRdX--> E 正是被标为 Overhead 的转换。[^s2p63]

代价出在**多个处理器反复读同一数据**时：处理器 A 读，B 的副本被失效；B 再读，又要把 A 的副本失效并重新从内存（或 A 处）取数据……每次读都变成一次带失效的总线事务和一次重新取数。MESI 允许多个处理器同时以 S 态在本地缓存同一个块，反复读都在本地命中；MEI 中数据最多两份（内存一份、某一个处理器一份），无法让多个处理器同时保有副本，代价很大。[^s3b12]

### MSI 协议（RISC-V）

**MSI 协议**（MSI protocol）只有 Modified、Shared、Invalid 三个状态，没有 Exclusive。没有 E 意味着读缺失时无法区分“只有我有”与“别人也有”，一律进入 S。[^s2p64]

1. **首次读**：MESI 发现没有其他副本，进入 E（unique copy）；MSI 进入 S。
2. **随后本地写**（local copy update）：
   - MESI：E --PrWr/---> M，只在本地改状态，不需要任何总线事务，也不需要更新内存；
   - MSI：处于 S 的缓存不知道别人是否也有副本，只能保守地发 BusRdX（“invalidate signal”），把其他所有副本失效后才能 S --PrWr/BusRdX--> M。这条转换在图中被标为 Overhead。[^s2p64]

也就是说，缺少 E 时，即使数据实际上只被一个处理器使用（私有数据），“先读后写”也要多一次失效广播。

> [!warning] 易错点
> 两种“少一个状态”的开销发生在不同的访问模式上，判断方法是看被删掉的状态原本负责什么：
> - 删掉 **S**（MEI）：伤害的是**多个处理器共享读**同一块的场景；
> - 删掉 **E**（MSI）：伤害的是**单个处理器先读后写**私有数据的场景。

## 增加 Owned 状态：MOESI

在 MESI 中，处理器持有 M 块时若有其他处理器来读，M 块必须 Flush：数据既发给请求者，也写回内存，自己降为 S。内存很慢、缓存很快，频繁写回会拖慢性能。[^s3b12]

**MOESI 协议**（MOESI protocol）在 MESI 基础上增加 **拥有态（Owned, O）**：当其他处理器读一个处于 M 的块时，持有者把状态从 M 改为 O，而不把数据 Flush 到内存。[^s2p65]

两种协议对同一事件（本处理器持有 M 块，监听到其他处理器的 BusRd）的反应：

1. **MESI**：M --BusRd/Flush--> S，Flush 同时更新主存，这是图中标为 Overhead 的转换；
2. **MOESI**：M --BusRd/---> O，不需要 Flush 到内存，只在本地修改状态。

收益是**不必更新主存**，减少不必要的底层内存更新，从而提升性能。[^s2p65]

![MOESI 与 MESI 处理 M 态被读的对比](../assets/l09-moesi-vs-mesi.png)

图：其他处理器读取已修改块时，MOESI 中 M 经 BusRd/-- 转入 O 态而不必写回内存，MESI 中 M 经 BusRd/Flush 转入 S 态需要写回内存，这正是标注的 Overhead。虚线表示由其他处理器的总线事务引发的转换。

> [!note] 补充解释
> 课程只给出 M→O 这一条转换。按 MOESI 的一般定义，O 态表示“本缓存的数据是最新的、内存中的是旧的，但其他缓存可能以 S 态共享这份数据”；因此 O 态的缓存负责在后续读请求时提供数据，并在自己被替换时把数据写回内存。可参考 [MOESI protocol（Wikipedia）](https://en.wikipedia.org/wiki/MOESI_protocol)。

## 增加 Forward 状态：MESIF

当一个块被多个处理器以 S 共享时，一个新处理器读缺失并广播 BusRd。在 MESI 中，所有持有 S 副本的处理器都可能响应并把数据发回，同一份数据在互连网络上被重复传输多次。[^s3b12]

**MESIF 协议**（MESIF protocol）是 Intel 在 MESI 基础上的改进，增加 **转发态（Forwarding, F）**：在共享同一块的多个处理器中，只有一个处于 F 态，由它作为代表（representative）响应新的访问并发送数据。[^s2p66]

以下图为例，处理器 1 为 F、处理器 2 和 4 为 S、处理器 3 为 I，处理器 3 读该块：

1. **广播请求**：处理器 3 发出 BusRd，这一步仍是广播，到达所有处理器。
2. **唯一响应**：只有 F 态的处理器 1 把数据发给处理器 3；处理器 2、4 不需要做任何响应。数据传输是一条单一链路。
3. **转移 F 态**：发送完成后，处理器 1 从 F 变为 S，处理器 3 从 I 变为 F。[^s2p66]

```mermaid
sequenceDiagram
  participant P3 as 处理器3（I）
  participant P1 as 处理器1（F）
  participant P2 as 处理器2（S）
  participant P4 as 处理器4（S）
  P3->>P1: BusRd（广播）
  P3->>P2: BusRd（广播）
  P3->>P4: BusRd（广播）
  P1-->>P3: Send data（只有 F 态响应）
  Note over P1: F → S
  Note over P3: I → F
```

为什么把 F 交给新的请求者？因为处理器 3 是最近访问这块数据的，按**时间局部性**（temporal locality），它的副本更可能在后续仍保留在缓存中，由它担任下一次的响应者更合适。收益是**去掉了重复的数据传输**，减少了互连网络上不必要的传输代价。[^s3b12]

![MESIF 指定转发者与 MESI 的对比](../assets/l09-mesif-forwarding.png)

图：Processor3 读缺失并发出 BusRd 时，MESIF 中只有被指定的那个共享者回送数据，而 MESI 中所有处于 S 态的处理器都回送数据，造成重复传输。左图中 Processor1 已显示为发送后的 S 态。

> [!info] 可视化资源
> [Vivio：MESIF 协议交互动画](https://www.scss.tcd.ie/Jeremy.Jones/VivioJS/caches/MESIFHelp.htm)：观察多个共享者中只有 F 态缓存回应数据、发送后 F 转移给新请求者的过程，对应 MESIF 去掉重复传输的设计。

### F 态与 Flush\* 的区别

MESI 中的 Flush\* 也有类似的去重效果。Flush\* 有两个作用：其一，不写内存，只把数据发给请求者；其二，一旦某个处理器已经用 Flush\* 送出了数据，其他收到请求、尚未发送的共享者就不必再发送。[^s3b12]

区别在于确定性：

- **Flush\***：哪个共享者先响应、其他共享者是否来得及取消，取决于时序，去重是**概率性**的；运气好时只有一个处理器发送，运气不好时仍有多份重复传输。
- **F 态**：任何时刻有且只有一个处理器会向请求者发送数据，去重是**确定**的。

因此 Flush\* 的效率仍不如 MESIF。

> [!warning] 易错点
> MESIF 省掉的是**数据回复**的重复，不是请求的广播：BusRd 仍然广播到所有处理器，只是只有 F 态处理器回复数据。

## 多级缓存中的一致性与 snoop filter

前面的协议都假设每个处理器只有一层缓存。实际处理器有多级缓存（L1、L2……），总线上的监听请求需要知道某个块是否存在于任一级缓存中，这就是**多级缓存一致性**（coherence in a multi-level cache hierarchy）问题。[^s2p67]

**朴素方案**（naïve solution）是监听所有缓存层级：每收到一个总线请求，每一级缓存都检查一遍自己是否有对应副本，再据此处理。这样每个请求都要打扰 L1，而 L1 正忙于为处理器提供访存服务。

**Intel 的方案：snoop filter**。**监听过滤器**（snoop filter）用 L2 来过滤不必要的 L1 监听请求，前提是：[^s2p67]

1. **L2 包含 L1**：L1 是 L2 的包含式缓存（inclusive cache），L1 中的所有块在 L2 中都有，并且 L2 中这些块的内容与 L1 一样新。包含式缓存的概念见 L06。
2. 于是**若 L2 中没有被请求的块，L1 中一定也没有**，总线请求无需转发给 L1；只有 L2 中有该块时才需要进一步交给 L1 处理。L2 中可以用额外的位记录哪些块也在 L1 中。[^s3b12]

```mermaid
flowchart LR
  BUS[总线监听请求] --> L2{L2 中有该块?}
  L2 -- 否 --> DROP[过滤：L1 也一定没有，不转发]
  L2 -- 是 --> L1[转发给 L1 处理]
```

为了维持“L2 包含 L1”这一前提，还需要两条约束：

1. **back invalidation**：L2 的某一行被逐出时，强制逐出 L1 中的对应行；否则 L1 有而 L2 没有，过滤就会出错。[^s3b13]
2. **L1 必须是写直达缓存**（write-through）：若 L1 是写回缓存（write-back），处理器写 L1 后新数据只在 L1 中，L2 中的块是旧的，L1 与 L2 的内容不一致，L2 就无法代替 L1 回答监听请求。写直达与写回策略见 L06。[^s2p67]

![用 L2 作监听过滤器的多级缓存](../assets/l09-snoop-filter.png)

图：两核各有私有 L1 I\$、L1 D\$ 和 L2，只有 L2 连在共享总线上充当监听过滤器，因此要求 L1 写直达且 L2 逐出时同步逐出 L1。

> [!tip] 课堂强调
> 这里只是最基本的方案，真实处理器中的多级缓存一致性要复杂得多。缓存一致性可能是整个 CPU 设计中最复杂的部分。[^s3b13]

监听式协议本身还有可扩展性问题，由目录式协议解决，见[目录式一致性与工业实例](08-directory-coherence-case-studies.md)。

> [!question]- 自测：处理器 A、B 交替读同一个块 $X$ 各 3 次（A、B、A、B、A、B），从未写过，开始时两者均为 I。MESI 和 MEI 各需要多少次总线事务？
> MESI：A 第一次读发 BusRd 进入 E；B 第一次读发 BusRd，A 降为 S、B 进入 S；之后 4 次读都在本地命中。共 **2 次**。
> MEI：没有 S，每次读都发现对方持有唯一副本，必须发 BusRdX 使对方失效后自己进入 E，6 次读全部缺失，共 **6 次**（且每次都要重新取数据）。这正是 MEI 在“多个处理器反复读同一数据”时的开销。

> [!question]- 自测：处理器 P 读一个没有其他缓存持有的块，然后连续写它 2 次。MESI 和 MSI 分别产生哪些总线事务？
> MESI：读缺失发 BusRd，进入 E；第一次写 E --PrWr/---> M，无总线操作；第二次写在 M 中命中。共 1 次（BusRd）。
> MSI：读缺失发 BusRd，进入 S；第一次写 S --PrWr/BusRdX--> M，必须广播失效；第二次写在 M 中命中。共 2 次（BusRd + BusRdX），多出的 BusRdX 就是缺少 E 的代价。

> [!question]- 自测：某处理器的 L1 采用写回策略，L2 用作 snoop filter。处理器写块 $Y$（L1 命中）后，另一核发 BusRd 读 $Y$，L2 命中并直接用自己的数据回复。会出什么问题？
> 回复的数据是旧值。写回 L1 中的新数据还没有写到 L2，L1 与 L2 不一致，L2 不能代替 L1 回答监听请求。所以 snoop filter 方案要求 L1 是写直达缓存，并用 back invalidation 保证 L2 始终包含 L1。

> [!info]- 来源
> - L09-multiprocessor.pdf：PDF p.61–67
> - L09.docx：DOCX body 299–391

[^s2p62]: L09-multiprocessor.pdf-PDF p.62
[^s3b11]: L09.docx-DOCX body 299-323
[^s3b14]: L09.docx-DOCX body 368-391
[^s2p63]: L09-multiprocessor.pdf-PDF p.63
[^s3b12]: L09.docx-DOCX body 324-350
[^s2p64]: L09-multiprocessor.pdf-PDF p.64
[^s2p65]: L09-multiprocessor.pdf-PDF p.65
[^s2p66]: L09-multiprocessor.pdf-PDF p.66
[^s2p67]: L09-multiprocessor.pdf-PDF p.67
[^s3b13]: L09.docx-DOCX body 351-367

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：06 总线监听与 MESI 协议](06-bus-snooping-mesi-protocol.md) · [下一节：08 目录式一致性与工业实例](08-directory-coherence-case-studies.md)
