---
schema_version: 1
type: "lecture-index"
title: "L11 页面置换与内存映射"
aliases: ["L11 页面置换与内存映射"]
course: "os"
lecture: "L11"
excerpt: "操作系统 L11 页面置换与内存映射"
tags: ["操作系统"]
---

# L11 页面置换与内存映射

[课程目录](../index.md)

缺页时如果没有空闲页框，操作系统必须决定换出哪一页、在什么范围内换，以及怎样让换页尽量少。本讲先界定置换范围与页面锁定（01），沿 OPT 基准、FIFO、第二次机会、时钟、NRU 到 LRU 及其近似算法展开（02–03），用手算例题和 Belady 现象巩固（04）；再分析影响缺页次数的因素，引出工作集与驻留集（05–06），转向现代系统“提前置换、保有干净空闲页框”的清除策略与页缓冲（07），最后在虚存机制上重新认识 mmap、共享对象与写时复制（08）。前置知识：L10 的页表项（有效位、$R$/$M$ 位）、缺页处理与驻留集，以及 ICS 中的 Cache 置换和 fork/exec。

## 章节导航

- [01 置换范围与页面锁定](chapters/01-replacement-scope-and-page-locking.md)：局部与全局置换、置换目标与页面锁定
- [02 经典置换算法](chapters/02-classic-page-replacement-algorithms.md)：OPT 基准、FIFO、第二次机会、时钟与 NRU
- [03 LRU及其近似算法](chapters/03-lru-and-its-approximations.md)：LRU、矩阵硬件实现、NFU 与老化算法
- [04 置换算法计算与Belady现象](chapters/04-replacement-exercises-and-belady-anomaly.md)：手算 FIFO/LRU/OPT 缺页与 Belady 现象
- [05 影响缺页次数的因素](chapters/05-factors-affecting-page-faults.md)：四个因素、颠簸、页面大小与 W 点
- [06 工作集与驻留集](chapters/06-working-set-and-resident-set.md)：工作集模型、驻留集与缺页率算法
- [07 清除策略与页缓冲](chapters/07-cleaning-policy-and-page-buffering.md)：守护进程保有干净空闲页框，页缓冲低成本找回
- [08 内存映射文件与写时复制](chapters/08-memory-mapped-files-and-copy-on-write.md)：mmap、共享对象、私有 COW 与 fork 优化

## 思考题汇总

- [03 LRU及其近似算法](chapters/03-lru-and-its-approximations.md)：为什么 LRU 矩阵硬件实现中行值最小者就是最近最久未用页

## 本讲小结

### 概念脉络

```mermaid
flowchart TD
  PF["缺页：需要一个页框"] --> SC["置换范围与锁定约束（01）"]
  SC --> ALG["选页算法：OPT 基准、FIFO、SCR、Clock、NRU（02）"]
  ALG --> LRU["LRU 及其近似：矩阵、NFU、老化（03）"]
  LRU --> CALC["手算缺页次数与 Belady 现象（04）"]
  CALC --> FAC["影响因素：页大小、编程方式、页框数与 W 点（05）"]
  FAC --> WS["工作集、驻留集与缺页率算法（06）"]
  WS --> CL["守护进程提前置换、页缓冲（07）"]
  CL --> MM["page fault 的更多用途：mmap 按需调页、COW（08）"]
```

主线是同一个问题的逐层展开：先问“换谁”（算法），再问“给多少页框”（工作集、缺页率），最后问“什么时候换”（守护进程提前换），并发现 page fault 不只是“页不在内存”，还承担着按需调页、找回空闲页框和写时复制等职责。

### page fault 的几种情形

| 触发情形 | PTE / 区域状态 | 处理 | 是否读盘 |
|---|---|---|---|
| 页从未调入或内容已被覆盖 | 有效位为 0 | 分配页框（必要时运行置换算法），从磁盘读入 | 是 |
| 页框在空闲池或页缓冲链表中、尚未被覆盖 | 有效位为 0，PFN 与内容仍在 | 移出空闲池，有效位置回 1 | 否 |
| 首次访问 `mmap` 映射的文件区域 | 区域已建立，PTE 无效 | 按页从文件读入，文件是后备存储 | 是 |
| 首次访问匿名区域（`.bss`、堆、栈） | `MAP_PRIVATE \| MAP_ANON` | 分配全 0 页框 | 否 |
| 写私有 COW 页（如 fork 之后） | 页标为只读，区域标为私有 COW | 复制该页到新页框，改本进程 PTE 为可写 | 否 |

### 核心公式

| 公式 | 含义 |
|---|---|
| $C_i(t)=\left\lfloor C_i(t-1)/2\right\rfloor + R_i(t)\cdot 2^{n-1}$ | 老化算法：$n$ 位计数器先右移一位，再把本周期 $R$ 位放到最高位；缺页时换出值最小的页 |
| $W(t,\Delta)$ | 工作集：过去 $\Delta$ 个虚拟时间单位内访问过的页面集合 |
| $\text{age}=\text{当前虚拟时间}-\text{最后访问时间}>T$ | 工作集算法：$R=0$ 且年龄超过 $T$ 的页在工作集之外，可置换 |
| $P=\sqrt{2se}$ | 最优页面大小；按 Tanenbaum 的推导，$s$ 为进程平均大小、$e$ 为页表项大小（补充解释） |

## 不确定事项

- 思考题 q1 课上和后续讲次均未给出答案，解答为据课程内容整理的推理。
- 最优页面大小 $P=\sqrt{2se}$ 中 $s$、$e$ 的含义在幻灯片与转录中都没有给出，按 Tanenbaum 的推导补充并已标注。
- 讲义 p47 老化图中页 2 在 tick 3/4 的数值与规则不符，笔记按规则更正；无法确认原图是否另有约定。
- 课堂上把 fork 后触发 COW 的写操作归因于 exec，笔记以易错点形式更正，依据是通用的 Linux 实现知识，不是课程材料。
- 讲义 p54（程序编制方法）没有通过核验的裁剪图，相关代码已在正文中完整给出。

> [!info]- 来源
> - slides06.pdf：PDF p.31–78
> - L11.docx：DOCX body 1–222
