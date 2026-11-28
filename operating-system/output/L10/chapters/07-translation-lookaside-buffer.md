---
schema_version: 1
type: "course-note"
title: "07 快表 TLB"
aliases: ["07 快表 TLB"]
course: "os"
lecture: "L10"
section: "section-7"
excerpt: "TLB 并行查找加速转换，PCID/ASID 免去切换刷新"
tags: ["操作系统"]
---

# 07 快表 TLB

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：06 地址转换与页错误](06-address-translation-and-page-faults.md) · [下一节：08 缺页处理与驻留集](08-page-fault-handling-and-resident-set.md)

> [!abstract] 本节要点
> - 页表使一次访存变成两次及以上（单级 2 次、四级 5 次），CPU 越快越拖后腿；依据局部性原理引入快表 TLB。
> - TLB 是相联存储器，按内容并行查找，保存正在运行进程页表项的子集；容量很小（Core i7：L1 d-TLB 64 项、L1 i-TLB 128 项、L2 统一 TLB 512 项），位于 MMU 中、与 CPU 同一芯片。
> - 传统做法进程切换时 TLB 全部刷新，新进程开头一串 miss，是上下文切换的间接开销；PCID（x86）/ASID 给表项加地址空间标识，匹配时 ID 与 tag 都要相同，切换时不必刷新。
> - MMU 同时查 TLB 和页表，TLB 命中即停止查页表；两者都失败（不在内存或权限违规）才产生 Page Fault 由 OS 接管。
> - 得到物理地址后还要查 cache，未命中才访问内存；Page Fault 之前的全过程都由硬件完成。

## 为什么需要快表

页表放在内存中，查页表本身就要访问内存：没有 TLB 时，单级页表每次访存至少 **2 次**内存访问，四级页表要 **5 次**（推算见[从地址空间到虚存](01-from-address-space-to-virtual-memory.md)）。[^s3b7]

CPU 的指令处理速度与内存访问速度差异很大，每条指令都要多访问几次内存，CPU 的速度就得不到充分利用，而且 CPU 越快，访存拖后腿越明显。如何加快地址映射速度？依据**程序访问的局部性原理**：一段时间内程序反复访问的是少数几页，只要把这几页的页表项放在一个很快的部件里，大部分转换就不必查内存中的页表。这个部件就是快表。[^s2p25]

## TLB 的结构与工作原理

**快表**（Translation Look-aside Buffer，TLB）是保存**正在运行进程的页表的子集**（部分页表项）的相联存储器，作用是加快地址映射速度、改善系统性能。[^s2p26] “look aside”的意思是“瞥一眼就明白”：不必去翻整张页表，看一眼就得到结果。[^s3b8]

- **相联存储器**（associative memory）：按内容并行查找。给出一个虚页号，它同时与所有表项比较，一次比较就能得出是否命中，这种方式称为联想映射技术。[^s2p26]
- **分类与分级**：和 cache 一样，TLB 也分指令 TLB 和数据 TLB，也分级。以 Core i7（ICS 教材中的数据）为例：L1 数据 TLB（d-TLB）64 项、L1 指令 TLB（i-TLB）128 项、L2 统一 TLB 512 项。容量都不大。[^s3b8]
- **位置**：TLB 在 MMU 中，由 MMU 访问；MMU 与 CPU 在同一块芯片上。
- **置换**：TLB 很小，满了就要把某些表项换出去，需要置换算法，原理与 cache 置换相同（组成原理、ICS 中已学）。[^s3b8]

## TLB 的刷新问题与 PCID/ASID

TLB 表项本身只记录“虚页号 → 页框号”，并不标明属于哪个进程。不同进程的同一个虚页号映射到不同页框，所以换了进程以后旧表项不仅没用，还会给出错误的转换。传统做法是在**进程切换时把 TLB 全部刷新（清空）**。[^s3b8]

代价是：新进程开始运行时 TLB 是空的，会先出现**一串 TLB miss**，只能一次次查页表、慢慢把 TLB 填满，之后才有命中。这正是 L06「04 进程切换与上下文切换」所说的上下文切换的**间接开销**之一（TLB、cache 被“冲掉”）。[^s3b8]

现在的硬件给 TLB 表项增加了地址空间标识：

- **PCID**（Process-Context Identifier，进程上下文标识符），x86 使用；
- **ASID**（Address Space Identifier，地址空间标识符），其他体系结构使用。[^s2p26]

有了 ID 以后，每个 TLB 表项都标明它是哪个地址空间（进程）的页表项。查找时除了 tag（虚页号）要匹配，**ID 也必须与当前进程的 ID 匹配**，两者都匹配才算命中。不同进程的表项可以共存于 TLB，进程切换时就**不必刷新**，切回来时原来的表项可能还在。给表项加进程标识，与反转页表中加 PID 字段的思想一样（见 [多级页表与反转页表](05-multilevel-and-inverted-page-tables.md)）。[^s3b8]

> [!tip] 课堂强调
> TLB 的大小、位置、置换都是已学内容，本讲“要强调的是快表的刷新的问题”：传统切换要刷新 TLB，PCID/ASID 让切换不必刷新。[^s3b8]

> [!note] 补充解释
> PCID 的全称有时被误写为“Process Cpntest IDentifier”，正确写法是 **Process-Context Identifier**。ASID 是 ARM、RISC-V、MIPS 等体系结构中对同一机制的称呼。x86 中 PCID 需由 CR4.PCIDE 位启用，当前 PCID 存放在 CR3 的低 12 位，参见 [Intel SDM](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html) 第 3 卷“Process-Context Identifiers”一节。

> [!warning] 易错点
> 有了 PCID/ASID 只是“切换时不必刷新”，并不是 TLB 永远不刷新：TLB 满了仍要置换；操作系统修改了某个页表项（例如换出一页、改变权限）后，对应的 TLB 表项仍须作废，否则 TLB 会给出过时的映射。

## 有 TLB 时的地址转换过程

引入 TLB 后，完整的转换过程如下：

1. 虚拟地址分为页号（Page #）和偏移（Offset）。MMU 用虚页号**同时触发两路**：一路按内容并行查 TLB，另一路查页表。
2. **TLB hit**：直接得到页框号，页表那一路立即停止；页框号（Frame #）与偏移拼成实地址（Real Address）。
3. **TLB miss**：页表那一路继续，查到页表项（页在内存）就得到页框号，同样拼成实地址。
4. **页表也失败**：页面不在内存或权限不符，产生 **Page fault**，由操作系统接管：从辅存（Secondary Memory）把页面装入（Load page）主存、修改页表信息，然后借助 CR2 等把流程衔接起来，**重新执行**这条指令。[^s3b8]

![使用 TLB 的地址转换流程](../assets/l10-tlb-lookup-flow.png)

图：虚拟地址的 Page # 先并行比较 TLB，命中则直接得到 Frame #；TLB miss 时查页表；页表中也不在内存则产生 Page fault，从 Secondary Memory 装入页面到 Main Memory。

前三步（查 TLB、查页表、拼成实地址）都是硬件完成的，只有第 4 步由操作系统完成（Page Fault 的三种情况和返回方式见 [地址转换与页错误](06-address-translation-and-page-faults.md)）。

> [!info] 可视化资源
> - [OSTEP 第 19 章 快速地址转换 TLB（PDF）](https://pages.cs.wisc.edu/~remzi/OSTEP/vm-tlbs.pdf)：看图 19.1 TLB 控制流、图 19.2 小数组访问例子体现局部性带来的命中，以及图 19.4 MIPS TLB 项（含 ASID）。

## TLB 与 cache：一次访存的全链路

得到物理地址并不是终点，数据还要从存储体系中取出。把 TLB 操作与 cache 操作串在一起，一次访存的完整过程是：

1. **TLB Operation**（下图左上虚框）：虚页号查 TLB，hit 则得到页框号；miss 则查页表（Page Table）得到页框号。
2. 页框号与偏移拼成**实地址**（Real Address）。
3. **Cache Operation**：实地址分为 Tag 与 Remainder，硬件用它查 cache；**hit** 直接得到数据（Value）。
4. **cache miss**：用实地址访问主存（Main Memory），取得数据。[^s3b8]

![TLB 操作与 Cache 操作](../assets/l10-tlb-and-cache.png)

图：TLB Operation 中 Page # 查 TLB，命中或经页表得到的页框号与 Offset 组合成 Real Address；随后在 Cache Operation 中以 Tag + Remainder 查 Cache，命中返回 Value，未命中再访问 Main Memory。

```mermaid
flowchart TD
  VA["虚拟地址：页号 + 偏移"] --> TLB{"查 TLB"}
  TLB -->|"hit"| RA["实地址：页框号 + 偏移"]
  TLB -->|"miss"| PT{"查页表"}
  PT -->|"找到且权限符合"| RA
  PT -->|"不在内存或权限违规"| PF["Page Fault：OS 接管"]
  PF -->|"调入页面、改页表后重新执行"| VA
  RA --> C{"查 cache"}
  C -->|"hit"| V["得到数据"]
  C -->|"miss"| MEM["访问主存"] --> V
```

整条链路上，只要 TLB 或页表能给出物理地址，从查 TLB、查页表到查 cache、访存**全部由硬件完成**，所以很快；只有 TLB 和页表都没有结果（页不在内存，或有权限问题）时，才引发 Page Fault 进入内核，由操作系统接管。[^s3b8]

> [!question]- 自测：四级页表、没有 TLB 时一次取数要访问几次内存？若有 TLB 且命中、cache 也命中，又要访问几次内存？
> 无 TLB 时 5 次（4 次查页表 + 1 次取数据）。TLB 命中且 cache 命中时 0 次内存访问：页框号由 TLB 给出，数据由 cache 给出，全程不访问主存。

> [!question]- 自测：A、B 两个进程交替运行，都频繁访问虚页 0x400。没有 PCID 时 TLB 必须在切换时刷新，为什么？有了 PCID 后，B 运行时 TLB 中还留着 A 的 0x400 表项，会不会被 B 误用？
> 没有 PCID 时，TLB 表项不标明属于哪个进程，B 查 0x400 会命中 A 的表项而得到 A 的页框，所以必须刷新。有了 PCID 后，命中要求 tag 与 PCID 同时匹配，A 的表项 PCID 不同，B 查找时不会命中，因此不会误用；切回 A 时这个表项还可能直接命中。

> [!question]- 自测：TLB miss 是否一定导致 Page Fault？
> 不一定。TLB miss 后硬件继续查页表，只要页表项有效且权限符合就能得到物理地址，只是慢一些；只有页表这一路也失败（页面不在内存、非法或被保护）才产生 Page Fault。

> [!info]- 来源
> - slides06.pdf：PDF p.25–28
> - L10.docx：DOCX body 166–220

[^s3b7]: L10.docx-DOCX body 166-196
[^s2p25]: slides06.pdf-PDF p.25
[^s2p26]: slides06.pdf-PDF p.26
[^s3b8]: L10.docx-DOCX body 197-220

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：06 地址转换与页错误](06-address-translation-and-page-faults.md) · [下一节：08 缺页处理与驻留集](08-page-fault-handling-and-resident-set.md)
