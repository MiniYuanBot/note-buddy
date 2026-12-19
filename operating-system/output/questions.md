---
schema_version: 1
type: "question-index"
title: "思考题汇总"
aliases: ["思考题汇总"]
course: "os"
---

# 思考题汇总

[课程目录](index.md)

## L01 操作系统做了什么

- [02 hello world 的加载](L01/chapters/02-hello-world-from-command-to-process.md)：hello world 执行的第一条指令是什么

## L03 中断异常机制与系统调用

- [03 中断处理完整流程](L03/chapters/03-hardware-software-handoff-in-interrupt-handling.md)：为什么引入中断处理的上半部和下半部

## L11 页面置换与内存映射

- [03 LRU及其近似算法](L11/chapters/03-lru-and-its-approximations.md)：为什么 LRU 矩阵硬件实现中行值最小者就是最近最久未用页

## L17 并发执行与互斥

- [04 硬件原子指令](L17/chapters/04-atomic-instructions.md)：TSL 对多处理器系统有效吗？为什么？

## L21 银行家算法与死锁处理

- [06 等待图枚举与超时重试](L21/chapters/06-wait-graphs-and-timeouts.md)：五个进程陷入死锁的非同构模型
- [06 等待图枚举与超时重试](L21/chapters/06-wait-graphs-and-timeouts.md)：超时后重新调度能消除死锁吗
- [07 资源平面与调度选择](L21/chapters/07-resource-plane-and-scheduling.md)：随机调度下如何估计超时重试的开销
- [07 资源平面与调度选择](L21/chapters/07-resource-plane-and-scheduling.md)：按净归还量贪心能找到最优安全序列吗

## L23 进程间通信与 Linux 同步机制

- [01 进程间通信与消息队列](L23/chapters/01-ipc-and-message-queues.md)：如何用 P、V 操作实现 receive 原语
- [07 完成变量、顺序锁与线程屏障](L23/chapters/07-completions-seqlocks-and-barriers.md)：如何用 P、V 操作实现屏障
