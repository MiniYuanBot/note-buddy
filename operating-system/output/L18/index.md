---
schema_version: 1
type: "lecture-index"
title: "L18 信号量与同步问题"
aliases: ["L18 信号量与同步问题"]
course: "os"
lecture: "L18"
excerpt: "操作系统 L18 信号量与同步问题"
tags: ["操作系统"]
---

# L18 信号量与同步问题

[课程目录](../index.md)

延续 L17 的并发与临界区问题，假定你已能区分运行、就绪和阻塞，并能追踪进程切换。一个进程在等什么，谁能让它继续，哪些共享数据又必须独占？先对照两种信号量实现，再从有界缓冲区和读写者推导 $P$、$V$ 的位置。接着用前趋、通行、广播和成批放行等练习，检验程序在队满、队空、被抢占和最后一人离开时的行为。

## 章节导航

- [01 信号量与原语](chapters/01-semaphore-primitives.md)：从计数变化判断谁阻塞、谁获准继续执行
- [02 有界缓冲区](chapters/02-bounded-buffer.md)：从空槽和数据许可推导入队、出队顺序与死锁条件
- [03 读者与写者](chapters/03-readers-and-writers.md)：从首位申请、末位释放推导读者优先与计数保护
- [04 前趋关系与排队公平](chapters/04-precedence-and-fairness.md)：按前趋边配置信号量，区分互斥、无饥饿与先来先服务
- [05 配套销售与单向通行](chapters/05-paired-sales-and-one-way-traffic.md)：用差额许可限制库存，用分组计数控制通行
- [06 理发店与消息分发](chapters/06-barber-and-message-delivery.md)：区分单人叫号与广播，按接收者通知、按槽确认
- [07 成批准入与资源配对](chapters/07-batch-admission-and-matching.md)：区分唤醒与获准，推演两种交接和整对取料

## 本讲小结

写下每个 $P$ 时，先说清它要取得什么，再找出谁能执行配对的 $V$。如果等待者手里还握着一把锁，沿着对方的执行路径看一遍，确认对方能走到那个 $V$。

| 题目中的限制 | 许可代表什么 | 用什么情形检查 |
| --- | --- | --- |
| [队列](chapters/02-bounded-buffer.md)有容量，[搭售](chapters/05-paired-sales-and-one-way-traffic.md)还限制库存差 | 一个空位、一件现货或某一方的一次进货机会 | 只剩一个空位时，缺货的一方还能补货吗？ |
| [读写者](chapters/03-readers-and-writers.md)和单向通行允许同组并行 | 整组共用一次独占权，组内另行保护计数 | 首位登记后被切走，第二位能否误入？末位退出能否放行对方？ |
| [前趋关系](chapters/04-precedence-and-fairness.md)与[消息广播](chapters/06-barber-and-message-delivery.md)都要求通知送达 | 每个后继或接收者各有一份通知 | 最快的进程能否用掉别人的通知？旧槽被覆盖前，谁还没读完？ |
| [理发店叫号](chapters/06-barber-and-message-delivery.md)与[成批准入](chapters/07-batch-admission-and-matching.md)要确定轮到谁 | 一次叫号、已登记的名额或下一次登记的权利 | 等待者刚被唤醒却未运行时，新人还能否抢走它的位置？ |

### 核心公式

| 场景 | 关系 | 适用条件 |
| --- | --- | --- |
| [阻塞式信号量](chapters/01-semaphore-primitives.md)的内部计数 $c$ | 空闲许可数为 $\max(c,0)$，排队人数为 $\max(-c,0)$ | 原语完成计数和队列更新后，已唤醒者不再排队 |
| 容量为 $N$ 的缓冲区 | $\mathrm{empty}+\mathrm{full}=N$ | 没有等待者，也没有已获许可但尚未完成交接的操作 |
| 货架容量为 $M$，库存分别为 $a,b$ | $a+b\le M$，$-K\le a-b\le K$ | 共用货架，按每次完整的入货或成套出货计，简单方案取 $1\le K<M$ |
| $N$ 个进程的平衡锦标赛树 | 每条路径长 $\log_2 N$，内部结点总数 $N-1$ | $N$ 为 $2$ 的幂，叶子等深，每个内部结点有两个孩子 |

## 不确定事项

- 课堂另发的练习单未附。第 04–07 节依口述还原题意，额外条件和伪码均为补充推演。二叉树提示中的对数级是否另指可复用的信号量总数，无法据现有材料确认。

> [!info]- 来源
> - slides09.pdf：PDF p.29–41
> - L18.docx：DOCX body 1–218
