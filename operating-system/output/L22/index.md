---
schema_version: 1
type: "lecture-index"
title: "L22 设备管理与 I/O 控制"
aliases: ["L22 设备管理与 I/O 控制"]
course: "os"
lecture: "L22"
excerpt: "操作系统 L22 设备管理与 I/O 控制"
tags: ["操作系统"]
---

# L22 设备管理与 I/O 控制

[课程目录](../index.md)

同一条读请求有时能从内存直接取数，有时却要等磁盘完成传输，差别发生在哪里？从应用使用的统一接口出发，先看驱动如何访问控制器、发现完成并搬运数据，再沿软件分层查找缓存和请求队列，最后比较调用线程在等待期间能做什么。阅读前需要了解系统调用、进程的阻塞与唤醒、页表和文件逻辑块。

## 章节导航

- [01 设备分类与统一接口](chapters/01-devices-and-unified-interfaces.md)：分别选择设备接口和分配方式，理解逻辑名与驱动分派
- [02 控制器与端口编址](chapters/02-controllers-and-io-addressing.md)：从端口编址选择访问指令，追踪轮询读到旧值的原因
- [03 轮询、中断与 DMA](chapters/03-polling-interrupts-and-dma.md)：从发令后的动作和数据路径辨认 I/O 控制方式
- [04 软件分层与缓冲技术](chapters/04-io-layers-and-buffering.md)：从文件偏移定位设备块，估算缓冲容量与响应时限
- [05 UNIX 缓冲池与块查找](chapters/05-unix-buffer-cache.md)：按设备号和盘块号查缓存，推演换链与复用
- [06 设备分配与请求处理](chapters/06-device-allocation-and-requests.md)：从打印队列追到驱动发令与中断唤醒
- [07 同步与异步 I/O](chapters/07-synchronous-and-asynchronous-io.md)：沿时间轴判断调用线程能否继续计算，估算重叠收益

## 本讲小结

以读普通文件中的一块数据为例。沿着下面的路径，先判断请求是否真的到达设备，再分别追踪数据和完成通知。

| 要判断的问题 | 从哪里判断 | 对这次读的影响 |
| --- | --- | --- |
| 读哪个对象？ | [统一接口](chapters/01-devices-and-unified-interfaces.md)按文件描述符找到打开的文件，[文件系统](chapters/04-io-layers-and-buffering.md)把文件偏移换成设备块号 | 同一个读接口可以访问不同的文件，连续的文件块也可能分散存放 |
| 需要启动磁盘吗？ | [块高速缓存](chapters/05-unix-buffer-cache.md)按设备号和盘块号查找 | 有效且可用的副本可直接交付。未命中时要取得缓冲区，把读请求排入队列 |
| 怎样发令和取数？ | [驱动](chapters/06-device-allocation-and-requests.md)按[寄存器编址](chapters/02-controllers-and-io-addressing.md)选指令，按传输方式安排数据搬运 | 驱动可用 MMIO 发令，再由 DMA 传送整块数据，CPU 省去逐项搬运 |
| 何时算完成？ | [轮询或中断](chapters/03-polling-interrupts-and-dma.md)让内核获知设备状态，内核再匹配请求、检查结果 | 在这个缓冲读例子里，DMA 把数据送入内核缓冲区后，系统还得完成向用户区的复制，应用才能使用读到的数据 |
| 等待期间谁能继续计算？ | [同步与异步 I/O](chapters/07-synchronous-and-asynchronous-io.md)规定调用线程何时拿回控制权 | 同步阻塞时可调度别的线程。异步提交后，同一线程就有机会处理上一块 |

### 核心公式

| 情境 | 计算 | 使用条件 |
| --- | --- | --- |
| 查找 UNIX 缓冲区 | $i=(b_{\mathrm{dev}}+b)\bmod 64$ | 示例有 $64$ 条散列链，链号 $i$ 只缩小查找范围，仍须匹配设备号 $b_{\mathrm{dev}}$ 与盘块号 $b$ |
| 估计缓冲区装满时间 | $t=B/(r_{\mathrm{in}}-r_{\mathrm{out}})$ | 空闲容量 $B$ 以字节计，输入和消费速率以字节每秒计，均匀且 $r_{\mathrm{in}}>r_{\mathrm{out}}$ 时，$t$ 以秒计 |
| 估计异步读净收益 | $\Delta T=\min(T_{\mathrm{IO}},T_{\mathrm{C}})-H$ | 读耗时 $T_{\mathrm{IO}}$ 与独立计算耗时 $T_{\mathrm{C}}$ 可充分重叠，$H$ 是异步方案额外且无法重叠的耗时。时间单位一致，$\Delta T>0$ 才能缩短总耗时 |

> [!info]- 来源
> - slides11.pdf：PDF p.1–62
> - L22.docx：DOCX body 1–222
