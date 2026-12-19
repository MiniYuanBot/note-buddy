---
schema_version: 1
type: "lecture-index"
title: "L23 进程间通信与 Linux 同步机制"
aliases: ["L23 进程间通信与 Linux 同步机制"]
course: "os"
lecture: "L23"
excerpt: "操作系统 L23 进程间通信与 Linux 同步机制"
tags: ["操作系统"]
---

# L23 进程间通信与 Linux 同步机制

[课程目录](../index.md)

两个进程交换数据时，内容存在哪里，接收方凭什么知道已经写完？从消息队列的收发原语出发，比较共享内存、套接字和管道，再看 RPC 怎样传递一次调用、信号怎样通知一次事件。接着用多核上的读写交错解释 Linux 的同步机制，最后在双臂搬运中确定加锁范围，追踪 futex 何时让线程睡眠。阅读前应熟悉虚拟地址空间、系统调用、临界区和信号量的 P、V 操作。

## 章节导航

- [01 进程间通信与消息队列](chapters/01-ipc-and-message-queues.md)：用信号量推导收发原语，再用空消息控制生产速度
- [02 共享内存、套接字与 RPC](chapters/02-shared-memory-sockets-and-rpc.md)：比较五种通信机制，追踪 TCP 连接与 RPC 调用
- [03 管道与 Shell 流水线](chapters/03-pipes-and-shell-pipelines.md)：判断管道阻塞与结束，逐段追踪选词流水线
- [04 信号的产生与递达](chapters/04-signals-and-delivery.md)：区分未决与递达，跟踪五次闹钟通知
- [05 多核上的原子操作与访存顺序](chapters/05-atomics-and-memory-order.md)：从丢失更新推导原子读改写，跟踪 CAS 重试与访存排序
- [06 自旋锁、信号量、读写锁与 RCU](chapters/06-spinlocks-semaphores-and-rcu.md)：按等待代价选择锁，追踪 RCU 的发布与回收
- [07 完成变量、顺序锁与线程屏障](chapters/07-completions-seqlocks-and-barriers.md)：追踪完成通知、快照校验与多轮屏障的放行条件
- [08 机器人协作与 futex](chapters/08-robot-coordination-and-futex.md)：从双臂受力追踪丢失更新与 futex 的等待时机

## 思考题汇总

- [01 进程间通信与消息队列](chapters/01-ipc-and-message-queues.md)：如何用 P、V 操作实现 receive 原语
- [07 完成变量、顺序锁与线程屏障](chapters/07-completions-seqlocks-and-barriers.md)：如何用 P、V 操作实现屏障

## 本讲小结

### 从一帧关节角度到一次控制指令

假设感知进程写入一帧关节角度，碰撞检测和双臂控制都要用它。选择机制时，先写清楚每一步允许继续执行的条件。

| 要做的事 | 允许继续的条件 | 怎样保证 |
| --- | --- | --- |
| 传送一帧 | 接收方知道这一帧在哪里、到哪里结束 | [消息队列](chapters/01-ipc-and-message-queues.md)保留消息边界。[管道](chapters/03-pipes-and-shell-pipelines.md)或 TCP 传字节流，要另约定帧长。跨机器请求计算结果时可用 [RPC](chapters/02-shared-memory-sockets-and-rpc.md) 封装请求和响应 |
| 发布共享帧 | 读者能看到本帧全部写入，写者不会提前覆盖它 | [共享内存](chapters/02-shared-memory-sockets-and-rpc.md)让双方访问同一批物理页。用读写锁保护整帧。仅靠[标准信号](chapters/04-signals-and-delivery.md)逐帧计数会因合并而漏数 |
| 读取一致状态 | 一次检测用到的数据来自同一版本 | 短小且可重读的值可用[顺序锁](chapters/07-completions-seqlocks-and-barriers.md)校验。若要沿指针使用旧版本，可用 [RCU](chapters/06-spinlocks-semaphores-and-rcu.md) 把回收推迟到宽限期之后 |
| 合并双臂的调整 | 两次增量都计入结果，下一位持锁者能看到更新 | 单变量加法可用[原子读改写](chapters/05-atomics-and-memory-order.md)。多个字段一起变化时，锁要覆盖读取、计算和写回。普通 [futex 互斥锁](chapters/08-robot-coordination-and-futex.md)让无竞争路径留在用户态 |
| 推进到下一轮 | 所有分块都已算完 | [完成变量](chapters/07-completions-seqlocks-and-barriers.md)可以通知一项工作完成。固定的一组线程逐轮汇合，用双闸门屏障隔开相邻两轮的许可 |

### 核心公式

| 判断 | 关系 | 应用条件 |
| --- | --- | --- |
| 快照能否接受 | $s_0=s_1$ 且 $s_0\bmod 2=0$ | $s_0,s_1$ 是复制前后的序号，一次读期间序号未绕回 |
| 节拍间隔 | $\Delta t\approx\Delta J/\mathrm{HZ}$ | $\Delta J$ 是两次采样间的节拍数，$\mathrm{HZ}$ 是每秒节拍数，$\Delta t$ 以秒计 |
| 控制周期 | $T=1/f$ | 采样频率 $f=1\,\mathrm{kHz}$ 时，周期 $T=1\,\mathrm{ms}$ |

双臂控制要同时满足数值和时间要求。初值为 $10\,\mathrm N$，两次调整后应得到 $(10+5-2)\,\mathrm N=13\,\mathrm N$。若还要求在下一次采样前交付，传输、排队、等锁和计算的总耗时就必须小于 $1\,\mathrm{ms}$。

> [!info]- 来源
> - slides12.pdf：PDF p.1–65
> - L23.docx：DOCX body 1–193
> - slides09.pdf：PDF p.86–97
