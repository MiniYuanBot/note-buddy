---
schema_version: 1
type: "course-note"
title: "08 目录式一致性与工业实例"
aliases: ["08 目录式一致性与工业实例"]
course: "coa"
lecture: "L09"
section: "section-8"
excerpt: "目录与分布式目录流程，CBox 到 CHA"
tags: ["计算机组织与体系结构"]
---

# 08 目录式一致性与工业实例

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：07 协议变体与多级缓存](07-coherence-protocol-variants-multilevel.md)

> [!abstract] 本节要点
> - 监听式协议不可扩展：每个缓存都要监听每个处理器的每次访存请求；总线上接入超过约 8 个核时，信号衰减、争用与退避会让效率明显下降。
> - 目录式协议用目录记录“谁有什么”：每个缓存块 1 个 modified 位 + 每个处理器 1 个 presence 位；modified $=1$ 表示有且仅有一个处理器持有该块，且内存中的副本已过时。
> - 集中式目录本身会成为争用点；分布式共享内存（DSM）给每片内存配一个目录，每个地址有唯一的 home 节点，所有一致性请求先找 home。
> - 读缺失（干净）：请求者 → home 发数据 → 更新目录；读缺失（脏）：home 先返回 owner ID，请求者再向 owner 取数，owner 把数据同时发给请求者和 home。写缺失：拿到共享者列表和数据后，必须先失效所有共享者与 home 的副本并收齐 ACK 才能写，网络往返多、通信代价大。
> - Intel Haswell 把 LLC 切成 slice，每个 slice 配一个一致性引擎 CBox，经双向环形总线互连；Skylake 改用 mesh 互连，CBox 更名为 CHA（Caching and Home Agent）。设计一致性要依次决定目标缓存类型、一致性机制（监听/目录）和协议（失效/更新，MSI/MESI/MOESI/MESIF）。

## 目录式一致性（Directory-based Coherence）

前面的 MESI 及其变体都靠总线监听实现（见[总线监听与 MESI 协议](06-bus-snooping-mesi-protocol.md)）。这种做法实现最简单：所有信号都在总线上广播，每个监听器实时抓取并处理。但它**不是可扩展的方案**（not a scalable solution）：所有缓存都必须监听每个处理器发出的每一次访存请求。[^s2p69]

处理器数量一多，监听式会在两个方面出问题：

1. **电气层面**：总线上接入的核超过约 8 个时，信号衰减严重，总线速度上不去。
2. **争用层面**：同一时刻只能有一个设备在总线上发送，多个处理器同时要发请求时，一个发、其余必须退避（back-off）；退避一多，总线效率就大幅下降。[^s3b13]

**目录式一致性**（directory-based coherence）的思路是：不再广播后让所有人监听，而是用一个**目录**（directory）显式记录“谁有什么”（who has what），一致性动作只发给真正持有副本的处理器。它的原理与监听式相同，只是实现方式不同。代价是目录本身需要额外硬件来保存和维护。[^s2p70]

### 目录项的结构

目录放在内存旁边，可以用一块专门的缓存或 SRAM 实现。目录的每一行对应内存中的一个缓存块（cache line），由两部分组成：[^s2p71]

- **修改位**（modified bit）：每个缓存块 1 位。为 0 表示该块未被修改，可能有多个干净副本；为 1 表示该块已被修改。
- **存在位**（presence bits）：每个缓存块、每个处理器各 1 位。第 $i$ 位为 1 表示处理器 $P_i$ 的缓存中有这一块的副本，为 0 表示没有。

因此系统有 $N$ 个处理器时，每个缓存块需要 $1+N$ 位目录信息，而且内存中的**每一个**缓存块都要维护这样一行。

modified 位为 1 时有一个强约束：**有且仅有一个**处理器持有该块（它就是 owner），而且内存里的数据已经过时，不能直接用。[^s3b13]

> [!example] 例：读懂目录行
> 设 presence 位从左到右依次对应 $P_0, P_1, P_2, \dots$，省略号表示中间若干处理器。
>
> | 缓存块 | modified | presence 位 | 含义 |
> | --- | --- | --- | --- |
> | $C(k)$ | 0 | `1 0 0 0 … 1 1 0` | 干净，$P_0$ 与倒数第三、倒数第二个处理器各有一份副本 |
> | $C(k+1)$ | 1 | `0 1 0 0 … 0 0 0` | 已修改，只有 $P_1$ 持有，内存中的值已过时 |
> | $C(k+j)$ | 0 | `0 1 0 0 … 0 0 1` | 干净，$P_1$ 与最后一个处理器各有一份副本 |
>
> 检查 $C(k+1)$：modified 为 1，presence 中恰好只有 1 位为 1，满足“已修改则只有一个副本”。

![目录中修改位与存在位向量](../assets/l09-directory-bits.png)

图：目录为内存中每个缓存块记录 1 个修改位和每个处理器 1 个存在位，例如 C(k+1) 修改位为 1 且只有 P1 持有，C(k) 被多个处理器共享。

> [!warning] 易错点
> 目录本身也不能无限扩展。把所有缓存块的目录集中放在一处时，每个处理器的每次缺失都要访问这一个目录，它会变成新的争用点（contention），所以**集中式目录同样可扩展性差**。[^s2p71] 解决办法是把目录也分布开。

> [!info] 可视化资源
> [CMU 15-418：目录式缓存一致性讲义（2019 春）](https://www.cs.cmu.edu/afs/cs/academic/class/15418-s19/www/lectures/13_directory.pdf)：按 Example 1–3 的编号消息逐步对照下文读缺失（干净/脏）与写缺失的网络往返次数，体会目录协议的通信代价。

## 分布式目录与 home 节点

处理器数量继续增长时，大型多处理器通常采用**分布式共享内存**（Distributed Shared Memory, DSM）：每个处理器节点带一片本地内存，所有节点的内存合起来构成一个全局地址空间（UMA、NUMA 等内存组织方式见[多处理器与共享内存挑战](03-multiprocessor-shared-memory-challenges.md)）。这时节点之间通过一般的**互连网络**（interconnection network）通信，已经不是共享总线，没有“所有人都能听到”的广播介质，所以总线监听式一致性根本无法使用。[^s2p72]

**分布式目录**（distributed directory）的做法是：

1. **每片内存配一个目录**：每个节点的目录只记录本节点那片内存中各缓存块的一致性状态（modified 位与 presence 位），目录的容量和访问压力随节点数一起分散。
2. **每个地址有一个 home**：全局地址必须能映射到具体哪一片内存。一个地址所在的那片内存所属的节点称为它的 **home 节点**（home node，也译作宿主节点），该地址的目录项就保存在 home 节点上。[^s2p72]

于是任何处理器对地址 $Z$ 的一致性请求，第一步都是根据地址找到 $Z$ 的 home 节点，查它的目录，再由目录决定下一步该联系谁。

## 目录协议的读缺失与写缺失

下面的例子都在分布式目录系统中进行：请求者是 $P_0$，数据 $Z$ 的 home 是图中最右边的节点。只追踪 $Z$ 这一块的目录状态。

### 读缺失：数据干净且被共享

**前提**：$Z$ 处于共享状态且干净（未修改），home 目录中 $Z$ 的 modified 位为 0，已有其他处理器持有副本。[^s2p73]

1. **$P_0$ 读 $Z$ 缺失**，向 $Z$ 的 home 节点发请求。
2. **home 发送数据**：内存中的 $Z$ 是最新的，home 直接把 $Z$ 发给 $P_0$。
3. **更新目录**：把 $Z$ 的目录项中 $P_0$ 对应的 presence 位从 0 置为 1，modified 位保持 0。

整个过程只有“请求–回复”一次往返。

### 读缺失：数据已被修改（脏）

**前提**：$Z$ 是脏的，home 目录中 modified 位为 1，presence 位只指向一个 owner，home 内存中的 $Z$ 已过时。[^s2p74]

1. **$P_0$ 读 $Z$ 缺失**，访问 home 节点。
2. **home 返回 owner ID**：home 发现 $Z$ 处于已修改状态，自己的数据不可用，于是把 owner 是谁告诉 $P_0$。
3. **$P_0$ 向 owner 请求数据**。
4. **owner 传数据**：owner 把修改过的 $Z$ 同时发给请求者 $P_0$ 和 home 节点，home 的内存因此得到最新值。
5. **更新目录**：modified 位从 1 清为 0，并把 $P_0$ 的 presence 位置 1。

结束后 $Z$ 变为**干净**状态，并被 3 个节点共享。[^s2p74]

```mermaid
sequenceDiagram
    participant P0 as 请求者 P0
    participant H as Z 的 home 节点
    participant O as owner
    P0->>H: ① 读缺失 Miss Z (read)
    H-->>P0: ② 返回 owner ID
    P0->>O: ③ 请求被修改的 Z
    O-->>P0: ④ 发送数据 Z
    O-->>H: ④ 同时把 Z 发给 home
    Note over H: ⑤ 更新目录：modified 清 0，P0 的 presence 置 1
```

![目录协议下读缺失脏共享块的流程](../assets/l09-directory-read-miss-dirty.png)

图：按编号步骤追踪 P0 读缺失 Z 时先访问宿主节点、获知拥有者、再向拥有者请求数据，拥有者回传后宿主更新目录，Z 变为干净并被 3 个节点共享。

### 写缺失：数据被多个节点共享

**前提**：$Z$ 干净，被若干处理器共享，home 内存和 home 节点上也有副本。[^s2p75]

1. **$P_0$ 写 $Z$ 缺失**，访问 home 节点。
2. **home 返回共享者 ID**：把当前持有 $Z$ 副本的处理器列表（presence 位为 1 的那些）发给 $P_0$。
3. **更新目录**：$Z$ 由 clean 变为 modified（modified 位置 1，失效完成后 presence 位只剩 $P_0$）。[^s3b13]
4. **home 把 $Z$ 发给请求者 $P_0$**。讲义此处原文为“register node”，按上下文应为 requester node（请求者节点），这是讲义笔误。[^s2p75]
5. **先失效共享者**：$P_0$ 向所有持有副本的处理器发失效请求，让它们作废自己的 $Z$。
6. **共享者回 ACK**：各共享者完成失效后向请求者 $P_0$ 发送确认。
7. **失效 home 上的数据块**：home 节点上也有 $Z$ 的副本，同样要作废。
8. **home 回 ACK** 给 $P_0$。
9. **$P_0$ 执行写**：收齐所有确认后，才能把新值写入本地的 $Z$。[^s2p76]

```mermaid
sequenceDiagram
    participant P0 as 请求者 P0
    participant H as Z 的 home 节点
    participant S as 共享者
    P0->>H: ① 写缺失 Miss Z (write)
    H-->>P0: ② 返回共享者 ID
    Note over H: ③ 更新目录：modified 置 1，presence 只留 P0
    H-->>P0: ④ 发送数据 Z
    P0->>S: ⑤ 失效共享者的副本
    S-->>P0: ⑥ ACK
    P0->>H: ⑦ 失效 home 上的数据块
    H-->>P0: ⑧ ACK
    Note over P0: ⑨ 收齐 ACK 后才执行写 Z
```

> [!warning] 易错点
> 写缺失时 $P_0$ 拿到数据（第 4 步）**还不能马上写**，必须等所有共享者和 home 的失效 ACK 都回来（第 6、8 步）。如果提前写，其他节点可能仍在读旧副本，就破坏了“写之前其他副本都已失效”这一写时失效（write-invalidate）的前提。

与总线监听相比，目录协议省掉了广播，但一次写缺失要和多个节点来回通信多轮，每一轮都是一次网络传输，**通信代价大，流程也复杂得多**。[^s3b14] 这就是用通信延迟换取可扩展性。

## Intel 的实现：CBox 与 CHA

### Haswell：LLC 切片与 CBox

从 Sandy Bridge 开始，Intel 微架构重新设计了**末级缓存**（Last-Level Cache, LLC）：不再是一整块统一的 L3，而是切成多个**切片**（slice）。[^s2p78] 以 Intel Xeon E5 v3（Haswell）为例，片上结构如下：

- 4 个核，每个核有私有的 L1 I\$、L1 D\$ 和 L2\$。
- L3 被切成 Slice0–Slice3，分别贴在各个核旁边。
- 每个 L3 slice 配一个 **CBox**（CBox0–CBox3），它是 LLC 的**一致性引擎**（coherence engine），负责核与各 L3 slice 之间的一致性。
- 核与 slice 通过**双向环形总线**（bi-directional ring bus）互连；CPU 之下是 DRAM（易失性内存），再往下是非易失性内存/存储。

Haswell 的一致性仍是基于监听来做的。它的问题在于互连是环形总线：环上节点越多，扩展性越受限。[^s3b14]

### Skylake：mesh 互连与 CHA

Intel Xeon Scalable（Skylake）做了两项改变：[^s2p79]

1. **mesh 互连**：用二维网格（mesh interconnect）取代环形总线。片上排成阵列的每个格点是一个 SKX Core 加一个 “CHA/SF/LLC” 块，四周是 UPI、PCIe、DDR4 内存控制器（MC）等接口，它们都挂在同一张网格上。
2. **CBox 更名为 CHA**：CHA 即**缓存与 home 代理**（Caching and Home Agent）。Skylake 的一致性转向基于目录的思路，需要前文所说的 home 职能，于是把一致性引擎与 home agent 合在一起称为 CHA，功能与 CBox 类似。每个核旁都有一个 CHA，连着本地的 LLC slice；SF 是 snoop filter（见[协议变体与多级缓存](07-coherence-protocol-variants-multilevel.md)）。所有 CHA 与 LLC slice 连起来，构成整个互连的处理器。[^s3b14]

> [!info] 可视化资源
> [Intel 官方：Xeon Scalable（Skylake-SP）技术概览](https://www.intel.com/content/www/us/en/developer/articles/technical/xeon-processor-scalable-family-technical-overview.html)：对比图 4 的环形互连与图 5 的 mesh 互连，并看 CHA 如何把缓存代理和 home agent 合并分布到每个 LLC slice 上。

> [!tip] 课堂强调
> CAS 这类需要“监控某块内存”的原子操作，也依靠 CHA 这样的一致性代理来实现：它会记录哪个处理器在监控这个地址，一旦别的处理器修改了这块内存，就通知监控者。[^s3b14]

## 一致性的设计考量

真实处理器中有多种一致性协议可选（MSI、MESI、MEI、MOESI、MESIF 等），具体选哪一种取决于以下三个层次的决策：[^s2p81]

1. **目标缓存类型**（target cache type）
   - 缓存是写直达还是写回（写直达与写回策略见 L06 缓存）？
   - 是否需要支持多级缓存？
   - 缓存的包含策略（inclusion policy）是什么，例如是否为 inclusive cache（多级缓存与 back invalidation 见[协议变体与多级缓存](07-coherence-protocol-variants-multilevel.md)）？
2. **一致性机制**（coherence mechanism，需要硬件支持）：基于总线监听，还是基于目录？
3. **一致性协议**（coherence protocol）
   - 写操作采取什么动作：**写时失效**（invalidation），还是**写时更新**（update）？
   - 选 MSI / MESI / MOESI / MESIF 中的哪一种，本质是在**状态数**与**通信代价**之间权衡。

| 协议 | 状态数 | 状态存储与逻辑 | 通信代价 |
| --- | --- | --- | --- |
| MSI | 3 | 简单 | 较大 |
| MESIF | 5 | 更复杂 | 小得多 |

这一权衡要结合实际负载的特点来选择。[^s3b14]

> [!tip] 课堂强调
> 缓存一致性可能是整个 CPU 设计中最复杂的部分。[^s3b13] MESI 状态图只画出四个稳定状态，真实实现中还有大量**中间状态**（transient state），例如一个副本已经更新、另一个还没更新的时刻，每种中间状态如何处理都有专门的规范说明。参与工业一致性设计的人画出的完整状态机能写满一整面玻璃墙。[^s3b14]

> [!question]- 自测：某系统有 64 个处理器、缓存块 64 B，用上文的集中式目录（每块 1 个 modified 位 + 每处理器 1 个 presence 位），目录相对内存数据的存储开销是多少？处理器增加到 256 个呢？
> 每块目录位数 $1+N$，每块数据 $64\times8=512$ 位。$N=64$ 时开销 $\frac{65}{512}\approx12.7\%$；$N=256$ 时 $\frac{257}{512}\approx50.2\%$。目录开销随处理器数线性增长，这就是“目录需要硬件开销”的具体含义；集中放置时还要再加上争用问题。

> [!question]- 自测：home 目录中 $Z$ 的行为 modified $=1$、presence 只有 $P_3$ 为 1。此时 $P_0$ 读 $Z$ 缺失，写出消息顺序，以及完成后 $Z$ 的目录行和内存状态。
> 这是脏数据的读缺失：① $P_0$ → home 请求；② home → $P_0$ 返回 owner ID（$P_3$）；③ $P_0$ → $P_3$ 请求数据；④ $P_3$ 把 $Z$ 同时发给 $P_0$ 和 home；⑤ home 更新目录。完成后 modified $=0$，$P_0$ 与 $P_3$ 的 presence 位为 1；home 内存已收到最新值，$Z$ 变为干净的共享块。home 内存不能直接回数据，因为 modified $=1$ 意味着内存副本已过时。

> [!question]- 自测：同样是“$Z$ 被 2 个其他处理器共享，$P_0$ 写 $Z$ 缺失”，总线监听式 MESI 和分布式目录协议分别怎样让其他副本失效？哪一个在 64 核系统上更可行，为什么？
> 监听式：$P_0$ 在总线上广播 BusRdX，所有缓存都监听到，持有者自行失效，一次广播即可，但每个缓存都要处理每个请求。目录式：先问 home 拿共享者列表和数据，再只向这 2 个共享者和 home 定向发失效，收齐 ACK 后才写，网络往返多、延迟大。64 核远超总线约 8 个核的规模限制，没有共享总线可供广播，而且广播的争用不可接受，所以应选分布式目录，用更多的点对点消息换取可扩展性。

> [!info]- 来源
> - L09-multiprocessor.pdf：PDF p.68–81
> - L09.docx：DOCX body 351–391

[^s2p69]: L09-multiprocessor.pdf-PDF p.69
[^s3b13]: L09.docx-DOCX body 351-367
[^s2p70]: L09-multiprocessor.pdf-PDF p.70
[^s2p71]: L09-multiprocessor.pdf-PDF p.71
[^s2p72]: L09-multiprocessor.pdf-PDF p.72
[^s2p73]: L09-multiprocessor.pdf-PDF p.73
[^s2p74]: L09-multiprocessor.pdf-PDF p.74
[^s2p75]: L09-multiprocessor.pdf-PDF p.75
[^s2p76]: L09-multiprocessor.pdf-PDF p.76
[^s3b14]: L09.docx-DOCX body 368-391
[^s2p78]: L09-multiprocessor.pdf-PDF p.78
[^s2p79]: L09-multiprocessor.pdf-PDF p.79
[^s2p81]: L09-multiprocessor.pdf-PDF p.81

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：07 协议变体与多级缓存](07-coherence-protocol-variants-multilevel.md)
