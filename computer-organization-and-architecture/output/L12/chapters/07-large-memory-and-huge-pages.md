---
schema_version: 1
type: "course-note"
title: "07 大内存与大页"
aliases: ["07 大内存与大页"]
course: "coa"
lecture: "L12"
section: "section-7"
excerpt: "4 KiB 页的页表与 TLB 困境，大页缩小 512 倍"
tags: ["计算机组织与体系结构"]
---

# 07 大内存与大页

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：06 多级单元与 ISPP](06-multi-level-cell-and-ispp.md) · [下一节：08 保持错误与阵列干扰](08-retention-and-disturbance-errors.md)

> [!abstract] 本节要点
> - SCM/NVM（如 PCM）用作内存后容量变大；若仍用 4 KiB 页，页数会暴增，带来 **TLB 覆盖率过低** 和 **页表过大** 两个 OS 层面的问题。
> - 课程例子：17 GiB 的 Oracle SGA、1000 个进程、TLB 1024 项、4 KiB 页 → 约 $4.25\,\mathrm{Mi}$ 页，TLB 覆盖率约 $0.024\%$，页表约 16 GiB，几乎和数据本身一样大。
> - 大页（hugepage）的大小由页表层级推出：x86-64 虚拟地址 = 4 个 9 bit 索引 + 12 bit 页内偏移；每少用一级页表，偏移多 9 bit，页大小乘 $2^9=512$：4 KiB → 2 MiB（偏移 21 bit）→ 1 GiB（偏移 30 bit）。
> - 换成 2 MiB 页后：页数 $8704$，TLB 覆盖率 $11.76\%$，页表约 33 MiB；页数、页表大小都缩小约 512 倍，覆盖率提高约 512 倍。
> - 1 GiB 超大页用于 PB 级内存（如华为 UB）；研究 NVM、CXL 内存等大内存时，大页如何设置、如何发挥优势并减少缺点是共同的研究问题。

## 大内存带来的问题

本讲前面让内存变大的思路是“同样面积存更多比特”：用多级单元在一个单元里存多位，见[多级单元与 ISPP](06-multi-level-cell-and-ispp.md)。[^s1p90] 但硬件容量上去之后，问题转移到了软件一侧：如果把 PCM 这类存储级内存（SCM）直接当内存用，容量远大于 DRAM，操作系统按什么粒度管理这么大的内存就成了新问题。[^s2b12]

问题出在**页**的数量上。虚拟内存以页为单位把虚拟地址映射到物理地址，映射关系存在**页表**（page table）里；为了不在每次访存都去查页表，CPU 用一个很小的全相联缓存 **TLB**（Translation Lookaside Buffer，快表）缓存最近用过的页表项。页大小固定为 4 KiB 时，内存越大，页数越多：

1. **TLB 覆盖率下降**：TLB 项数是固定的硬件资源（例中最多 1024 项），能“同时覆盖”的内存只有 $\text{TLB 项数}\times\text{页大小}$。页数暴增后，绝大多数访问都要 TLB 缺失、再走页表。
2. **页表变大**：每一页都需要一个页表项，每个进程都有自己的页表；页数 × 表项大小 × 进程数会膨胀到与数据本身同一量级。

这里用的度量是**TLB 覆盖率**（TLB coverage）：TLB 能容纳的表项数占总页数的百分比，

$$
\text{TLB 覆盖率} = \frac{N_{\rm TLB}}{N_{\rm page}} \times 100\%
$$

其中 $N_{\rm TLB}$ 是 TLB 最多能存的表项数，$N_{\rm page}$ 是需要映射的总页数。等价地，它也等于 TLB 能覆盖的内存量 $N_{\rm TLB}\times S_{\rm page}$ 与总内存 $M$ 之比（$S_{\rm page}$ 为页大小）。

页表大小按课程使用的简化模型计算：

$$
\text{页表大小} = N_{\rm page} \times S_{\rm PTE} \times N_{\rm proc}
$$

其中 $S_{\rm PTE}$ 是一个页表项的大小（例中取 4 B），$N_{\rm proc}$ 是进程数（每个进程都映射这块内存、各有一份页表）。[^s1p91]

> [!note] 补充解释
> 这个模型把每个进程的页表看成一张“每页一项”的平铺表，用来估算量级。真实 x86-64 的页表是多级的，表项为 8 B，而且未被访问的区域不必建立下层页表；但只要整块内存都被映射，最后一级表项数仍等于页数，“页表与数据同一量级”的结论不变。Oracle 的 SGA（System Global Area）是数据库实例的共享内存区，每个客户端连接通常对应一个服务进程，每个进程都把 SGA 映射进自己的地址空间，所以页表开销要乘以连接数。

## 例：17 GiB Oracle SGA 的页表开销

> [!example] 例：4 KiB 页下的页数、TLB 覆盖率与页表大小
> 已知：Oracle SGA（Oracle 的内存区域）大小 17 GiB，有 1000 个连接（即 1000 个进程）；TLB 最多容纳 1024 项；页大小 4 KiB；页表项 4 B。求总页数、TLB 覆盖率和页表大小。[^s1p92]
>
> 1. **总页数**：
>    $$N_{\rm page} = \frac{17\,\mathrm{GiB}}{4\,\mathrm{KiB}} = \frac{17\times 2^{30}}{2^{12}} = 17\times 2^{18} = 4\,456\,448 = 4.25\,\mathrm{Mi}$$
>    即讲义写的“4.25 million pages”（这里的 million 是二进制的 $2^{20}$；按十进制约为 $4.4\times10^6$ 页，p94 写作“~4.4M”）。
> 2. **TLB 覆盖率**：
>    $$\frac{1024}{4.25\,\mathrm{M}} \times 100\% \approx 0.024\%$$
>    换个角度：TLB 只能覆盖 $1024 \times 4\,\mathrm{KiB} = 4\,\mathrm{MiB}$，而数据有 17 GiB。（讲义按 $4.25\times10^6$ 页算得 0.024%；用精确页数 $4\,456\,448$ 约为 0.023%，量级相同。）
> 3. **页表大小**：
>    $$4.25\,\mathrm{M} \times 4\,\mathrm{B} \times 1000 \approx 16\,\mathrm{GiB}$$
>    精确地，每个进程 $4\,456\,448\times 4\,\mathrm{B} = 17\,\mathrm{MiB}$，1000 个进程共 $17\,000\,\mathrm{MiB}\approx 16.6\,\mathrm{GiB}$，讲义取整为 16 GiB。
>
> 结论：17 GiB 的数据需要约 16 GiB 的页表。[^s1p92]


这个例子说明，页表这种“描述页的元数据”在小页、大内存时代价极高。17 GiB 还只是 GiB 级；SCM 让内存达到 TB 级时，页表大小会大到不可想象。[^s2b12]

> [!warning] 易错点
> 页表大小要乘进程数。单个进程的页表“只有” 17 MiB，看起来不大；问题在于 1000 个进程各自映射同一块 17 GiB 内存，各有一份页表，才累积到约 16 GiB。

## 大页（Hugepage）

既然问题来自页太小、页太多，直接的办法就是把页变大：用更少的页映射同样多的内存。

**大页**（hugepage）是比基本页（4 KiB）大得多的页；默认的大页大小是 2048 KB，即 2 MiB。系统需要处理的页数减少，因此大页可能带来性能提升。[^s1p93]

> [!info] 可视化资源
> [Linux 内核文档：HugeTLB Pages](https://docs.kernel.org/admin-guide/mm/hugetlbpage.html) 说明了 TLB 是稀缺的地址翻译缓存、x86 支持 4K/2M（以及 1G）页，并介绍如何通过 `/proc/meminfo`、`/proc/sys/vm/nr_hugepages` 和 `hugepagesz=` 启动参数查看与配置大页。

### 为什么是 2 MiB 和 1 GiB

大页的大小不是随意选的，而是由页表的层级结构决定的。x86-64 用 4 KiB 页寻址时，虚拟地址的低 48 位被切成 5 段（更高位标为 Unused，不参与翻译）：

| 字段 | pgd offset | pud offset | pmd offset | pte offset | page offset |
| --- | --- | --- | --- | --- | --- |
| 位数 | 9 | 9 | 9 | 9 | 12 |

前 4 段各 9 bit，分别是 4 级页表（pgd、pud、pmd、pte）中的索引，因此每级页表有 $2^9=512$ 项；最后 12 bit 是页内偏移，$2^{12}\,\mathrm{B}=4\,\mathrm{KiB}$ 就是页大小。翻译时逐级用索引查表，最后一级表项指向 4 KiB 物理页，再加上页内偏移得到物理地址。

大页的做法是**少走一级（或两级）页表**，把省下的索引位并入页内偏移：

1. **2 MiB 页**：去掉最后一级翻译，原来那 9 bit 索引变成偏移的一部分，偏移变为 $12+9=21$ bit，页大小 $2^{21}\,\mathrm{B}=2\,\mathrm{MiB}$。
2. **1 GiB 页**：去掉两级翻译，偏移变为 $12+9+9=30$ bit，页大小 $2^{30}\,\mathrm{B}=1\,\mathrm{GiB}$。

一般地，每少一级页表，页大小乘以一级页表的项数：

$$
S_{\rm page} = 2^{12+9k}\,\mathrm{B},\quad k=0,1,2 \;\Rightarrow\; 4\,\mathrm{KiB},\ 2\,\mathrm{MiB},\ 1\,\mathrm{GiB}
$$

其中 $k$ 是省掉的页表级数，相邻两档之间相差 $2^9=512$ 倍。[^s1p93]

| 页大小 | 页内偏移位数 | 使用的页表级数 | 课堂计数（含页本身） |
| --- | --- | --- | --- |
| 4 KiB | 12 | 4 | 5 层 |
| 2 MiB | $12+9=21$ | 3 | 4 层 |
| 1 GiB | $12+18=30$ | 2 | 3 层 |

课堂上把最终的页也算作一层，于是说 4 KiB 页是“5 层结构”，2 MiB 页“从 5 层变成 4 层”，相当于把末尾两层合并成一层；1 GiB 页“从 5 层变成 3 层”。[^s2b12] 两种计数方式只差一个常数，结论相同：每少一层，页的粒度变大 512 倍。

![4KiB与2MiB页的地址划分](../assets/l12-hugepage-addressing.png)

图：上方 4 KiB 页把地址分为 pgd、pud、pmd、pte 四个 9 bit 索引加 12 bit 页内偏移，下方 2 MiB 页少一级查表、偏移变为 $12+9=21$ bit；注意下方第三个 9 bit 字段标为 pte offset，与蓝框“bypass pmd”的说法不一致，以位数推导为准。

> [!warning] 易错点
> 讲义标注框写“bypass pmd → 21 bits offset（2MB）；bypass pud & pmd → 30 bits（1GB）”，但同页下方 2 MiB 寻址图把剩下的第三个 9 bit 字段标为“pte offset”，两处关于“跳过哪一级”的命名并不一致。记忆时以位数推导为准：2 MiB 页 = 3 个 9 bit 索引 + 21 bit 偏移，1 GiB 页 = 2 个 9 bit 索引 + 30 bit 偏移，不必纠结被跳过那一级的名字。

### 1 GiB 超大页

1 GiB 页面向超大内存。华为的 UB 面向的内存容量可能达到 PB 级，在多个内存之间建立索引时采用 1 GiB 的超大页；如果页粒度不够大，索引（页表）的开销会大到无法接受。[^s2b12]

## 大页的收益

把同一个例子中的页大小从 4 KiB 换成 2 MiB，其他条件不变（17 GiB SGA、1000 个连接、TLB 1024 项、表项 4 B）。[^s1p94]

> [!example] 例：2 MiB 页下的页数、TLB 覆盖率与页表大小
> 1. **总页数**：
>    $$N_{\rm page} = \frac{17\,\mathrm{GiB}}{2\,\mathrm{MiB}} = \frac{17\times 2^{30}}{2^{21}} = 17\times 2^{9} = 8704$$
>    对比 4 KiB 页时约 4.4M 页。
> 2. **TLB 覆盖率**：
>    $$\frac{1024}{8704}\times 100\% \approx 11.76\%$$
>    对比 4 KiB 页时 0.024%。换个角度：TLB 现在能覆盖 $1024\times 2\,\mathrm{MiB} = 2\,\mathrm{GiB}$，$2/17\approx 11.76\%$。
> 3. **页表大小**：
>    $$8704 \times 4\,\mathrm{B} \times 1000 = 34\,816\,000\,\mathrm{B} \approx 33\,\mathrm{MiB}$$
>    对比 4 KiB 页时 16 GiB。[^s1p94]

| 指标 | 4 KiB 页 | 2 MiB 页 | 变化 |
| --- | --- | --- | --- |
| 总页数 | 约 4.4M（$17\times2^{18}$） | 8704（$17\times2^{9}$） | 缩小 512 倍 |
| TLB 覆盖率 | 0.024% | 11.76% | 提高约 512 倍 |
| 页表大小（1000 进程） | 约 16 GiB | 约 33 MiB | 缩小 512 倍 |

三项指标的变化倍数都是 $2\,\mathrm{MiB}/4\,\mathrm{KiB}=2^9=512$，正好是省掉的那一级页表的项数。这也是检查计算的捷径：$16.6\,\mathrm{GiB}/512\approx 33\,\mathrm{MiB}$。

这正是研究 NVM、CXL 内存等大内存系统时都要面对的问题：大页应该怎么设置、系统怎样适配它，才能把大页的优势用起来、把它的缺点降下来。[^s2b12]

> [!note] 补充解释
> 大页常见的代价包括：页内只用一小部分时浪费的空间更多（内部碎片），以及分配大页需要连续且对齐的大块物理内存。这些代价正是“如何设置大页”需要权衡的地方。

> [!question]- 自测：同样是 17 GiB SGA、1000 个进程、TLB 1024 项、表项 4 B，若改用 1 GiB 页，页数、TLB 覆盖率和页表大小各是多少？
> 页数 $17\,\mathrm{GiB}/1\,\mathrm{GiB}=17$；TLB 有 1024 项，远多于 17 页，所有页都能同时放进 TLB，覆盖率为 100%（按公式 $1024/17$ 超过 100%，实际封顶于 100%）；页表 $17\times4\,\mathrm{B}\times1000=68\,000\,\mathrm{B}\approx 66\,\mathrm{KiB}$。

> [!question]- 自测：某 CPU 的 TLB 有 1536 项。用 2 MiB 页时 TLB 能覆盖多少内存？若要让 64 GiB 的工作集被 TLB 完全覆盖，在 4 KiB / 2 MiB / 1 GiB 三档中至少要选哪一档？
> 覆盖量 $=1536\times2\,\mathrm{MiB}=3\,\mathrm{GiB}$。完全覆盖 64 GiB 需要页大小至少 $64\,\mathrm{GiB}/1536\approx 42.7\,\mathrm{MiB}$，2 MiB 不够，只能选 1 GiB（此时只需 64 项）。

> [!question]- 自测：x86-64 的大页为什么下一档是 1 GiB 而不是 4 MiB 或 8 MiB？如果每级页表改为 1024 项，大页的第一档会是多大？
> 大页靠省掉整级页表得到，省掉一级就把该级的索引位全部并入偏移；每级 512 项对应 9 bit，所以相邻两档差 $2^9$ 倍：2 MiB × 512 = 1 GiB。若每级 1024 项（10 bit 索引），省掉最后一级后偏移为 $12+10=22$ bit，第一档大页是 $2^{22}\,\mathrm{B}=4\,\mathrm{MiB}$。

> [!info]- 来源
> - L12-NVM.pdf：PDF p.90–94
> - L12.docx：DOCX body 325–346

[^s1p90]: L12-NVM.pdf-PDF p.90
[^s2b12]: L12.docx-DOCX body 325-346
[^s1p91]: L12-NVM.pdf-PDF p.91
[^s1p92]: L12-NVM.pdf-PDF p.92
[^s1p93]: L12-NVM.pdf-PDF p.93
[^s1p94]: L12-NVM.pdf-PDF p.94

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：06 多级单元与 ISPP](06-multi-level-cell-and-ispp.md) · [下一节：08 保持错误与阵列干扰](08-retention-and-disturbance-errors.md)
