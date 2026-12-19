---
schema_version: 1
type: "lecture-index"
title: "L19 管程与条件变量"
aliases: ["L19 管程与条件变量"]
course: "os"
lecture: "L19"
excerpt: "操作系统 L19 管程与条件变量"
tags: ["操作系统"]
---

# L19 管程与条件变量

[课程目录](../index.md)

生产者刚放入一件产品并唤醒消费者，消费者一定能取到它吗？有了 L17 的临界区与互斥概念、L18 的信号量和 PV 操作基础，就可以沿着同一次唤醒，比较 Hoare 的即时移交与 Mesa 的延迟执行。再看 Java 对象锁和信号量怎样实现管程，最后用读写者的准入规则与 Pthreads 单槽缓冲区判断谁能继续执行、谁还得等。

## 章节导航

- [01 管程与执行权交接](chapters/01-monitor-handoff.md)：沿三类队列追踪唤醒后的执行权与缓冲区变化
- [02 Mesa 通知与条件复查](chapters/02-mesa-notification.md)：追踪通知后的执行顺序，判断何时需要广播
- [03 管程的两种构造](chapters/03-monitor-implementation.md)：从 Java 对象锁和信号量追踪管程执行权
- [04 读写者管程](chapters/04-reader-writer-monitor.md)：用四个计数器推演读写准入和接续唤醒
- [05 互斥锁与条件等待](chapters/05-pthread-condition-wait.md)：用单槽生产消费追踪等待与唤醒时的锁归属

## 本讲小结

生产者只放入一件产品时，先判断**通知有没有移交执行权**，再判断**谁有资格取走产品**。两件事取决于不同的规则。

| 机制 | 生产者唤醒等待者后 | 消费者怎样确认可以取 |
| --- | --- | --- |
| [Hoare 管程](chapters/01-monitor-handoff.md) | 立即交给被唤醒的消费者，自己进紧急队列 | 若信号只在有产品时发出，且等待只因该信号返回，一次 `if` 足够 |
| [Mesa 管程](chapters/02-mesa-notification.md) | 生产者继续，其他消费者可能先进入 | 每次回来都用 `while` 复查 |
| [Java 共享对象](chapters/03-monitor-implementation.md) | `notify()` 选中一个等待者，生产者仍持有对象锁 | `wait()` 重新取得对象锁后返回，再查产品数 |
| [Pthreads 单槽缓冲区](chapters/05-pthread-condition-wait.md) | `pthread_cond_signal` 通知等在 `condc` 上的消费者，生产者仍持锁 | `pthread_cond_wait` 持锁返回，若 `buffer == 0` 就继续等 |

[读写者管程](chapters/04-reader-writer-monitor.md) 把同一个问题换成了“这次可以放行几人”。一个空位只够一名生产者使用，一次写完却可以让一批读者并发读。写者先唤醒一名读者，后者登记后再叫醒下一名。这样既保留了管程内的互斥，又允许管程外的读取重叠。

### 核心公式

设环形缓冲区有 $N>0$ 个槽位，$n$ 为操作前的产品数，$0\le n\le N$。$i$ 是本次访问的下标，$0\le i<N$。

| 操作 | 准入条件 | 操作后的计数和下标 | 本次是否刚使对方可以继续 |
| --- | --- | --- | --- |
| 放一件 | $n<N$ | $n+1$，写下标移至 $(i+1)\bmod N$ | $n=0$ 时从空变为非空 |
| 取一件 | $n>0$ | $n-1$，读下标移至 $(i+1)\bmod N$ | $n=N$ 时从满变为有空位 |

最后一列标出条件刚成立的时机。若有多个等待者，且通知后需要重新竞争，只在这两个时机发通知可能让仍能取到产品或用到空位的人一直等下去。

> [!info]- 来源
> - slides09.pdf：PDF p.42–79
> - L19.docx：DOCX body 1–239
