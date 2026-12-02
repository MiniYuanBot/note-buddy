---
schema_version: 1
type: "course-note"
title: "05 TSO 与松弛一致性模型"
aliases: ["05 TSO 与松弛一致性模型"]
course: "coa"
lecture: "L09"
section: "section-5"
excerpt: "TSO 写缓冲与 bypass，PSO/RMO/WC 重排"
tags: ["计算机组织与体系结构"]
---

# 05 TSO 与松弛一致性模型

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：04 内存一致性模型与 SC](04-memory-consistency-model-sc.md) · [下一节：06 总线监听与 MESI 协议](06-bus-snooping-mesi-protocol.md)

> [!abstract] 本节要点
> - 一致性模型的强弱是相对的：若模型 B 允许发生的行为比模型 A 更多，则 A 比 B 强。SC、TSO 属于强模型，RVWMO、Power、RMO、Alpha、Arm 属于松弛模型。
> - TSO 与 SC 在硬件上只差一样东西：每个核一个 FIFO 写缓冲。因此 store→load 不保证程序序，store→store、load→load、load→store 仍然保序；RMW 与 FENCE 在 SC 和 TSO 中都不能重排。
> - TSO 下，`x=NEW; r1=y` ‖ `y=NEW; r2=x` 可以得到 `r1=r2=0`，SC 不允许这一结果。load 可以从本核写缓冲直接取值（bypass），所以本核总能读到自己刚写的值，即使其他核还看不到。
> - PSO 在 TSO 的基础上允许不同地址的 store 互相重排。RMO 四种重排全部允许，需要时靠显式 fence 恢复顺序。WC 只在同步操作处保证一致，barrier 两侧的操作不能跨越，barrier 之间可以任意重排；WC 比 RMO 提出得更早。
> - 每种放宽都对应一种硬件机制：load→load 对应非阻塞 cache + MSHR，load→store 对应 LSQ，store→load 对应写缓冲，store→store 对应按地址分区、多队列并行排空的写缓冲。模型越严格，硬件性能越差；越松散，性能越好，但程序员越容易写错。

## 一致性模型的强弱（Strong vs. Relaxed）

[顺序一致性 SC](04-memory-consistency-model-sc.md) 禁止 load/store 之间的任何重排，所以写起程序来最直观，但硬件代价最大。实际处理器因此采用各种放宽了部分顺序的模型。要比较这些模型，先要有一个“强弱”的标准。

**强模型与松弛模型**（strong / relaxed model）的区分是相对的：如果模型 B 允许发生的行为（可观察到的执行结果）比模型 A 更多，就说 A 比 B **强**，B 比 A **松弛**。[^s2p29] 模型允许的结果越少，程序员要考虑的情况越少，硬件可以做的优化也越少。

> [!tip] 课堂强调
> 不存在绝对意义上的“强一致性”或“弱一致性”。说一个模型强或弱，总是相对于另一个模型而言的。[^s3b7]

常见模型按体系结构的大致分类如下：[^s2p29]

```mermaid
flowchart LR
  MM[内存模型 Memory model] --> S[强模型 Strong model]
  MM --> R[松弛模型 Relaxed model]
  S --> SC[SC：MIPS R10000]
  S --> TSO[TSO：SPARC、x86 Intel/AMD]
  S --> RVTSO[RVTSO：RISC-V]
  S --> ZTSO[zTSO：RISC-V]
  R --> RVWMO[RVWMO：RISC-V]
  R --> PWR[Power Memory Model：IBM]
  R --> RMO[RMO：SPARC]
  R --> ALPHA[Alpha]
  R --> ARM[Other-multi-copy atomic：Arm]
```

原分类图中 RISC-V 的弱模型写作“RVVMO”，RVTSO 一行写作“RISV-V”，都是笔误。正确名称是 RVWMO（RISC-V Weak Memory Ordering）和 RISC-V。[^s2p29]

关于这张图需要记住几点：

- **SC 实际上很少见**，图中对应的是 MIPS R10000 这类很老的架构。
- 今天最常见的 x86（Intel、AMD）用的是 **TSO**，SPARC 也提供 TSO。
- 松弛模型一侧，Arm 属于“其他多副本原子”（other-multi-copy atomic）模型，IBM Power 有自己的 Power Memory Model，SPARC 还提供 RMO。
- **RISC-V 的模型变化最多**：RVTSO、zTSO 是 TSO 的变体，RVWMO 是更弱的模型，与 RMO 属于同一类。[^s3b7]

## TSO 与 FIFO 写缓冲（Total Store Order）

SC 要求每个 store 真正写入内存之后，后面的访存才能继续，处理器经常因此停顿等待。TSO 让 store 先进入一个缓冲区，处理器不必等它写进内存，这样就把 store 的延迟藏了起来，代价是放开了一种顺序。

**全存储序**（Total Store Order，TSO）是使用最广的内存一致性模型。它的简单硬件实现是在 SC 的硬件上，给每个核加一个 **FIFO 写缓冲**（FIFO write buffer），放在核与“选择器”（switch）之间。选择器每次只让一个访存进入内存。[^s2p30]

- **与 SC 的区别**：每个核多了一个 FIFO 写缓冲。
- **TSO 的规则**：store→load 不保证程序序。也就是说，程序中先 store 后 load（不同地址）时，在内存序中 load 可能排在 store 前面。[^s2p30]

一次访存在 TSO 硬件中的处理过程：

1. **store 入队**：核执行 store 时，把结果写进本核的写缓冲，不直接写内存。store 入队就算完成，核继续执行后面的指令，不等这个值对其他核可见。
2. **写缓冲排空**：写缓冲按 FIFO 顺序，经选择器把 store 逐个写入内存，先进入缓冲的 store 先写到内存。
3. **load 查本核写缓冲**：后续 load 的地址如果命中本核写缓冲中尚未排空的 store，就直接取这个值（即 bypass，见后文例二）。
4. **load 访问内存**：如果没有命中，load 经选择器直接访问内存。这时排在它前面的 store 可能还在写缓冲里，于是 load 在内存上比更早的 store 先执行，造成 store→load 重排。[^s3b7]

![TSO 的每核 FIFO 写缓冲结构](../assets/l09-tso-write-buffer.png)

图：TSO 的简单硬件实现是每个核 C1 到 Cn 配一个 FIFO 写缓冲，再由选择器轮流把访问送到内存，右侧问答点明 store-load 顺序不再保证。

为什么其他三种顺序仍然保持：

- **store→store 保序**：两个 store 都进入同一个 FIFO 写缓冲，排空时也是先进先出，所以在内存中的先后与程序序一致。
- **load→load 保序**：load 本身不进入写缓冲，load 之间的关系和 SC 完全相同。
- **load→store 保序**：store 只会被推迟，不会被提前，所以不会越过它前面的 load。

load 从本核写缓冲取数（第 3 步）不改变从 CPU 角度看到的结果：它读到的正是本核程序序中最近一次写入的值。[^s3b7] 下面例二中的 bypass 就是这种取数。

### 例一：store→load 重排导致 r1=r2=0

> [!example] 例：TSO 下 `r1`、`r2` 可能是多少？
> `x`、`y` 初值为 0，两个核分别执行：[^s2p31]
>
> | Core C1 | Core C2 |
> | --- | --- |
> | `S1: x = NEW;` | `S2: y = NEW;` |
> | `L1: r1 = y;` | `L2: r2 = x;` |
>
> 1. C1 执行 S1，`x=NEW` 进入 C1 的写缓冲。C2 执行 S2，`y=NEW` 进入 C2 的写缓冲。两个 store 都还没有写入内存。
> 2. C1 执行 L1，缓冲中没有 `y`，于是访问内存，读到 `y=0`。C2 执行 L2，同样从内存读到 `x=0`。
> 3. 之后两个写缓冲才排空，`x=NEW`、`y=NEW` 写入内存。
> 4. 内存序为 L1 $<_m$ L2 $<_m$ S1 $<_m$ S2：每个核的 load 都排到了自己的 store 前面，因此 `r1 = r2 = 0`。
>
> 写缓冲排空的时机不固定，所以 TSO 下 `(r1, r2)` 为 `(0, NEW)`、`(NEW, 0)`、`(NEW, NEW)`、`(0, 0)` 都有可能。在 SC 下，同一程序不可能得到 `(0, 0)`（见[SC 合法/非法执行的判断](04-memory-consistency-model-sc.md)）。[^s3b8]

```mermaid
sequenceDiagram
  participant C1 as 核 C1
  participant W1 as C1 写缓冲
  participant M as 内存 Memory
  participant W2 as C2 写缓冲
  participant C2 as 核 C2
  C1->>W1: S1: x=NEW 入队
  C2->>W2: S2: y=NEW 入队
  C1->>M: L1: 读 y
  M-->>C1: r1 = 0
  C2->>M: L2: 读 x
  M-->>C2: r2 = 0
  W1->>M: 排空 x=NEW
  W2->>M: 排空 y=NEW
```

这个例子说明，在 TSO 下，一个核的程序序（$<_p$）与最终的内存序（$<_m$）可以不同，程序结果也因此和 SC 下不同。程序序与内存序的记号见[内存一致性模型与 SC](04-memory-consistency-model-sc.md)。

### 例二：bypass 让本核提前看到自己的写

> [!example] 例：TSO 下 `r1`～`r4` 可能是多少？
> `x`、`y` 初值为 0，`r2`、`r4` 初值也为 0。与例一相比，每个核在 store 之后多读了一次自己刚写的变量：[^s2p32]
>
> | Core C1 | Core C2 |
> | --- | --- |
> | `S1: x = NEW;` | `S2: y = NEW;` |
> | `L1: r1 = x;` | `L3: r3 = y;` |
> | `L2: r2 = y;` | `L4: r4 = x;` |
>
> 1. S1、S2 分别进入各自的写缓冲，尚未写入内存。
> 2. L1 读 `x`，命中 C1 写缓冲中的 S1，直接取到 `NEW`（**bypass**），所以 `r1 = NEW`。同理，L3 从 C2 写缓冲取到 `y=NEW`，所以 `r3 = NEW`。
> 3. L2 读 `y`，C1 的写缓冲里没有 `y`，于是访问内存。此时 S2 还在 C2 的写缓冲里，所以 `r2 = 0`。同理 `r4 = 0`。
> 4. 最后 S1、S2 排空到内存。
>
> 结果：`(r2, r4) = (0, 0)`，同时 `(r1, r3) = (NEW, NEW)`。`r2`、`r4` 与例一一样，各种组合都可能出现；`r1`、`r3` 则一定是 `NEW`。[^s3b8]

**旁路**（bypass）指 load 不一定访问内存：如果本核写缓冲中有同地址的、尚未排空的 store，就直接从写缓冲取值。[^s3b8] 于是在这个 store 对其他核可见之前，本核已经读到了它的值。在例二中，C1 已经“看见”`x=NEW`，C2 却仍从内存读到 `x=0`。

![TSO 下写缓冲旁路导致的执行结果](../assets/l09-tso-bypass.png)

图：两个核的写操作暂存在写缓冲中，本核随后的读通过 bypass 直接读到自己写的新值，而读对方地址时对方写尚未进入内存序，最终得到 $(r2, r4) = (0, 0)$ 且 $(r1, r3) = (NEW, NEW)$。带圆点的 bypass 箭头表示 L1、L3 在写缓冲处截取了 S1、S2 的值。

> [!warning] 易错点
> bypass 只发生在本核的写缓冲内，其他核读不到另一个核写缓冲里的值。所以“自己读到了 NEW”并不意味着“别人也能读到 NEW”。例二中 `r1 = NEW` 和 `r4 = 0` 同时成立，正是这个原因。

## 更松弛的模型：PSO、RMO 与 WC

再放宽一些顺序，硬件就有更多优化空间，性能更好；代价是推理程序结果更复杂，需要程序员显式说明哪里必须保序。[^s2p33]

**部分存储序**（Partial Store Order，PSO）与 TSO 类似，但还允许**对不同地址的 store 重排**。[^s2p33]

- 实现方法：写缓冲不再是单一的 FIFO。如果改用普通（非 FIFO）的写缓冲，store 之间就会乱序。
- 效果：模型更弱，性能更好。[^s3b8]

**松弛内存序**（Relaxed Memory Order，RMO）允许 load→load、load→store、store→load、store→store 四种重排全部发生。[^s2p33]

- 需要保序时，程序员必须插入显式的**内存屏障**（fence）。fence 是一个分界点：fence 之前的操作和 fence 之后的操作不能越过它，两侧内部仍可乱序。
- RMO 的 fence 可以只针对某一种顺序。例如只禁止 load→store 重排，其他重排照样允许。[^s3b8]

**弱一致性**（Weak Consistency，WC）只在**同步操作**处保证内存一致；两个 barrier 之间的操作可以任意重排。[^s2p33]

- WC 与 RMO 很像：都允许各种重排，都靠同步指令恢复顺序。
- 区别在于 WC 的 barrier 不区分操作类型：barrier 之前的所有操作，必须在 barrier 之后的所有操作之前完成，不论是 load 还是 store。[^s3b8]

| 对比项 | RMO | WC |
| --- | --- | --- |
| 允许的重排 | load→load、load→store、store→load、store→store | 同步操作之间任意重排 |
| 恢复顺序的手段 | 显式 fence | 同步操作 / barrier |
| 同步指令的粒度 | 可只禁止某一种顺序（如只禁止 load→store） | barrier 前后的全部操作都不能越过 |
| 提出时间 | 较新 | 较早 |

> [!tip] 课堂强调
> 这三个模型虽然按 PSO、RMO、WC 的顺序列出，但 WC 是比 RMO 更早提出的模型，RMO 才是较新的模型。[^s3b8]

## 顺序规则表与硬件机制（Ordering Rules）

用一张表可以清楚地说明一个模型保留了哪些程序序：行是程序序中在前的操作 Op1，列是在后的操作 Op2。**X** 表示必须保序（不允许重排），**B** 表示允许重排。[^s2p34] 表中的 **RMW**（read-modify-write）是原子的“读—改—写”操作，**FENCE** 是屏障指令。

**SC 的顺序规则**：所有格都是 X。

| Op1 \ Op2 | Load | Store | RMW |
| --- | --- | --- | --- |
| Load | X | X | X |
| Store | X | X | X |
| RMW | X | X | X |

**TSO 的顺序规则**：只有 Store→Load 一格是 B，其余都是 X。RMW 与 FENCE 所在的行和列全是 X。[^s2p34]

| Op1 \ Op2 | Load | Store | RMW | FENCE |
| --- | --- | --- | --- | --- |
| Load | X | X | X | X |
| Store | **B** | X | X | X |
| RMW | X | X | X | X |
| FENCE | X | X | X | X |

这说明无论 SC 还是 TSO，原子操作 RMW 和 FENCE 都不允许与其他操作重排。[^s3b8]

把 PSO、RMO 也放进来，并列出每一格 B 需要什么硬件才能产生：[^s2p35]

| 程序顺序 | SC | TSO | PSO | RMO | 产生这个 B 的硬件机制 |
| --- | --- | --- | --- | --- | --- |
| Load → Load | X | X | X | B | 非阻塞 cache + MSHR，多笔 miss 在飞 |
| Load → Store | X | X | X | B | LSQ 乱序，load 与 store 不互相等待 |
| Store → Load | X | B | B | B | 写缓冲：入队即可退休，不等可见 |
| Store → Store | X | X | B | B | 写缓冲按地址分区，多队列并行排空 |

逐行理解这些机制：

1. **Load→Load**：要让后一个 load 先于前一个完成，cache 必须在前一个 load 缺失时继续服务后一个，也就是非阻塞 cache。它用 MSHR 记录多个同时在途的 miss（非阻塞 cache 与 MSHR 见 L06 缓存）。
2. **Load→Store**：靠 LSQ（load/store 队列）乱序执行，load 与 store 不互相等待（LSQ 见 L05 的补充材料）。
3. **Store→Load**：即 TSO 的 FIFO 写缓冲。store 入队即可退休，不等它对其他核可见，后面的 load 就可能先到达内存。
4. **Store→Store**：写缓冲不再是单一 FIFO，而是按地址分成多个队列，并行排空，于是不同地址的 store 可以按任意先后写入内存，这就是 PSO 的来源。[^s3b8]

> [!warning] 易错点
> RMO 一列全是 B，但并不是四种机制都在“写通路”上。只有下面两格（Store→Load、Store→Store）的机制属于写通路（写缓冲）；上面两格来自读通路与乱序执行（非阻塞 cache、LSQ）。[^s2p35]

> [!tip] 课堂强调
> 内存一致性模型说到底是硬件与软件之间关于内存顺序的一份协议。协议要求越严格，底层硬件性能越差；协议越松散，硬件性能越高，但程序员写出错误并发代码的概率也越高。[^s3b8]

> [!question]- 自测：P1 执行 `A=1; B=1;`，P2 执行 `print B; print A;`（A、B 初值为 0）。在 SC、TSO、PSO、RMO 下，能否打印出 B=1 而 A=0？
> SC 和 TSO 下都不可能，PSO 和 RMO 下可能。要打印出 B=1、A=0，必须 P1 的两个 store 在内存中重排（store→store），或者 P2 的两个 load 重排（load→load）。TSO 保留这两种顺序：两个 store 在同一个 FIFO 写缓冲中按序排空，load 不经过写缓冲。PSO 允许不同地址的 store 重排，RMO 允许 store→store 和 load→load 重排，所以都可能出现这个结果。

> [!question]- 自测：在 TSO 例二中，`r1` 有没有可能读到 0？`r2` 呢？
> `r1` 不可能是 0，`r2` 可能是 0。L1 读的是本核刚写的 `x`：如果 S1 还在写缓冲里，L1 通过 bypass 取到 NEW；如果 S1 已经排空，内存中的 `x` 也已是 NEW。`r2` 读的是 C2 写的 `y`，C1 看不到 C2 写缓冲里的值，所以只要 S2 还没排空，`r2` 就是 0。

> [!question]- 自测：在 TSO 例一中，怎样修改程序才能保证不出现 `r1 = r2 = 0`？
> 在每个核的 store 与 load 之间各插入一条 FENCE：`x=NEW; FENCE; r1=y;` 和 `y=NEW; FENCE; r2=x;`。根据 TSO 规则表，Store→FENCE 和 FENCE→Load 都是 X，所以 load 不能越过前面的 store 先到达内存，每个核的 store→load 顺序得以恢复。此时只能得到 SC 允许的结果，`(0, 0)` 被排除。

> [!info]- 来源
> - L09-multiprocessor.pdf：PDF p.29–35
> - L09.docx：DOCX body 193–240

[^s2p29]: L09-multiprocessor.pdf-PDF p.29
[^s3b7]: L09.docx-DOCX body 193-216
[^s2p30]: L09-multiprocessor.pdf-PDF p.30
[^s2p31]: L09-multiprocessor.pdf-PDF p.31
[^s3b8]: L09.docx-DOCX body 217-240
[^s2p32]: L09-multiprocessor.pdf-PDF p.32
[^s2p33]: L09-multiprocessor.pdf-PDF p.33
[^s2p34]: L09-multiprocessor.pdf-PDF p.34
[^s2p35]: L09-multiprocessor.pdf-PDF p.35

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：04 内存一致性模型与 SC](04-memory-consistency-model-sc.md) · [下一节：06 总线监听与 MESI 协议](06-bus-snooping-mesi-protocol.md)
