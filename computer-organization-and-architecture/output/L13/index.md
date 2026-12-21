---
schema_version: 1
type: "lecture-index"
title: "L13 SSD 内部结构与闪存管理"
aliases: ["L13 SSD 内部结构与闪存管理"]
course: "coa"
lecture: "L13"
excerpt: "计算机组织与体系结构 L13 SSD 内部结构与闪存管理"
tags: ["计算机组织与体系结构"]
---

# L13 SSD 内部结构与闪存管理

[课程目录](../index.md)

NAND 按页编程、按块擦除，应用为什么还能反复改写同一地址？沿用 L12 的闪存模型，先跟踪逻辑地址 `0x0F` 的几次覆盖写，看控制器如何定位最新数据、断电后如何恢复映射。再比较不同映射方案下改一页要搬多少页，由此判断垃圾回收何时会阻塞写入、如何兼顾写放大与磨损，以及文件删除何时能减少搬运。

## 章节导航

- [01 异地更新与地址翻译](chapters/01-out-of-place-updates.md)：用连续写入解释逻辑页如何改指新物理页
- [02 页映射的更新与恢复](chapters/02-page-mapping-and-recovery.md)：跟踪两次覆盖与一次迁移，按检查点恢复映射
- [03 映射粒度与替换块](chapters/03-mapping-granularity.md)：估算映射表大小，追踪覆盖一页引起的搬运
- [04 日志块相联度与合并](chapters/04-log-block-associativity.md)：从写序列判断合并方式，计算回收要搬的页数
- [05 垃圾回收与写入停顿](chapters/05-garbage-collection-scheduling.md)：按有效页数估算回收耗时，判断后台回收何时有效
- [06 写放大与磨损均衡](chapters/06-write-amplification.md)：用净增空闲页和擦除次数比较受害块选择策略
- [07 文件删除与 TRIM](chapters/07-trim-and-deallocation.md)：判断 TRIM 何时减少页搬迁，区分失效和擦除

## 本讲小结

覆盖写让旧页失效，TRIM 也能让已释放的页失效。两者都能减少下一次回收要搬的页数，但**失效页必须等整块擦除后才能重新写入**。

| 遇到的问题 | 先看什么 | 如何判断 |
| --- | --- | --- |
| [覆盖后读哪一页](chapters/01-out-of-place-updates.md) | 最新已提交的映射 | 读新物理页。断电时用[检查点和后续记录](chapters/02-page-mapping-and-recovery.md)找回映射 |
| [改一页要不要搬整块](chapters/03-mapping-granularity.md) | 块内偏移能否变化 | 纯块映射要保留其余有效页。混合映射可先追加到日志块 |
| [日志块能否直接接替数据块](chapters/04-log-block-associativity.md) | 各页是否对齐、完整 | 全部就位就切换，缺尾部就补齐，位置错乱则重建 |
| [回收会不会阻塞当前写入](chapters/05-garbage-collection-scheduling.md) | 可写空间和下次请求的到达时间 | 空间不足会触发按需回收。后台回收要在新请求到来前腾出足够空间 |
| [该回收哪个块](chapters/06-write-amplification.md) | 有效页数和累计擦除次数 | 少搬页能降低当次开销。若磨损过于集中，可减少随机贪心算法每次抽取的候选块数 |
| [删除文件后能否直接擦块](chapters/07-trim-and-deallocation.md) | 释放是否已生效、同块还有没有有效页 | 只有整块都失效才能免搬运擦除。即使 TRIM 已完成，数据仍可能残留 |

### 核心公式

设一个写满的块有 $P$ 页，其中 $V$ 页有效。若回收前 TRIM 又让其中 $k$ 页失效，就把下表中的 $V$ 换成 $V-k$。回收这个块时就能少搬 $k$ 页，多腾出 $k$ 个可写页。

| 要估算的量 | 公式 | 条件与符号 |
| --- | --- | --- |
| 映射表大小 | $(C/g)s$ | 容量 $C$、每项覆盖范围 $g$、表项大小 $s$ 均用字节，$C$ 可被 $g$ 整除 |
| 串行回收耗时 | $T_{\mathrm{GC}}\approx V(t_r+t_w)+t_e$ | $t_r,t_w$ 是单页读写时间，$t_e$ 是整块擦除时间 |
| 回收并填满新增空间的写放大 | $A_{\mathrm{GC}}=\frac{P}{P-V}$ | $V<P$，只计搬迁开销。统计全盘时用 NAND 总写入量除以主机总写入量 |
| 磨损均衡指数 | $W=\frac{(\sum_i E_i)^2}{N\sum_i E_i^2}$ | $N$ 个块，第 $i$ 块擦除 $E_i$ 次。总次数非零时，越接近 $1$ 越均衡 |

> [!info]- 来源
> - L13-SSD-internal.pdf：PDF p.1–95
> - L13.docx：DOCX body 1–400
