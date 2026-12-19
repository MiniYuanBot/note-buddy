---
schema_version: 1
type: "course-note"
title: "06 低延迟与 xv6 同步"
aliases: ["06 低延迟与 xv6 同步"]
course: "os"
lecture: "L20"
section: "section-6"
excerpt: "跟踪 xv6 睡眠与唤醒，推演管道空满和锁交接"
tags: ["操作系统"]
---

# 06 低延迟与 xv6 同步

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：05 安全状态与死锁避免](05-safe-states.md)

> [!abstract] 本节要点
> - 低延迟要求从输入到输出的时间短且可预测，分段计时时要避免把调度延迟中的切换时间重复计入。
> - xv6 用自旋锁短暂保护睡眠锁的内部状态，进程持有睡眠锁处理数据时已放开这把自旋锁。
> - `sleep(chan, lk)` 先取得进程锁再放开条件锁，恢复后重新取得条件锁，调用者再检查等待条件。
> - `wakeup(chan)` 使该通道上所有睡眠者就绪，既不保存唤醒次数，也不分配资源。
> - 管道用累计读写量之差判断空满，用计数器地址区分等数据的读者与等空间的写者。

> [!info] 依据讲义整理
> 以下内容依据同步与互斥讲义第 98–107 页整理。

## 从输入到输出的延迟

传感器发现障碍物后，机器人必须及时发出制动指令。即使平均响应很快，偶尔一次长时间等待也可能错过制动时机。**低延迟**（low latency）要求系统从接收输入到产生相应输出的时间很短且可预测，关系到具身智能系统的实时决策和物理安全。[^s1p98]

| 时间量 | 从何时到何时 | 典型来源 |
| --- | --- | --- |
| **中断延迟**（interrupt latency） | 硬件中断发生至 CPU 开始执行中断处理程序 | 中断被屏蔽、优先级更高的中断正在处理 |
| **调度延迟**（scheduling latency） | 任务就绪至实际获得 CPU 开始运行 | 调度策略、任务优先级 |
| **上下文切换时间**（context switch time） | 开始保存当前任务状态至恢复好下一任务的状态 | 寄存器保存与恢复、必要时刷新 TLB |
| **通信延迟**（communication latency） | 数据从发送任务传出至接收任务得到数据 | 数据拷贝、协议栈处理、核间通信 |

> [!example] 例：根据时间戳定位等待（自拟）
> 以硬件中断发生为零时刻。中断处理程序在 $3\,\mu\mathrm{s}$ 开始执行，在 $8\,\mu\mathrm{s}$ 使控制任务就绪。CPU 从 $15\,\mu\mathrm{s}$ 开始切换，控制任务在 $17\,\mu\mathrm{s}$ 开始运行。
>
> 中断延迟为 $3\,\mu\mathrm{s}$，中断处理到任务就绪还用了 $8-3=5\,\mu\mathrm{s}$。调度延迟为 $17-8=9\,\mu\mathrm{s}$，其中最后 $17-15=2\,\mu\mathrm{s}$ 用于切换。若把切换再加一次，就把任务开始运行的时刻错算成了 $19\,\mu\mathrm{s}$。

## 自旋锁和睡眠锁

等待链表指针更新通常很短，等待磁盘读入数据却可能很久。[锁的等待与线程切换](01-lock-implementation.md)解释了忙等和让出 CPU 的代价。读 xv6 代码时，还要分清锁保护的是哪一层数据。[^s1p100]

| 锁 | 竞争时的动作 | 结构体中的字段 |
| --- | --- | --- |
| **自旋锁**（spinlock） | `acquire` 反复尝试取得锁，持有者用 `release` 释放 | `locked` 表示是否占用，`name` 和持锁的 `cpu` 用于调试 |
| **睡眠锁**（sleeplock） | `acquiresleep` 发现锁已占用就睡眠，持有者用 `releasesleep` 释放 | `locked` 表示是否占用，`lk` 是内嵌自旋锁，`name` 和持锁进程的 `pid` 用于调试和检查 |

![xv6 自旋锁和睡眠锁结构体](../assets/l20-xv6-lock-types.png)

图：左侧自旋锁用 `cpu` 记录持有者，右侧睡眠锁用 `pid` 记录持有者，并用内嵌的自旋锁 `lk` 保护自身状态。

自旋锁保护内核中需要短时互斥的数据。看一段加锁代码时，先找操作对象，再沿每条返回路径检查谁负责解锁。[^s1p101]

| 模块及操作 | 受保护的数据 | 关键动作 |
| --- | --- | --- |
| 进程管理 `allocproc`、`allocpid` | 进程表项、进程号分配状态 | `allocproc` 逐项取得 `p->lock`，非 `UNUSED` 项立即解锁，找到空闲项后持锁初始化，成功时带锁返回 |
| 内存管理 `kalloc`、`kfree` | `kmem.freelist` | 从空闲页链表取出或归还页框 |
| 日志 `begin_op`、`end_op` | `log.outstanding`、`log.committing` 等 | 检查并更新未结束的操作数和提交状态 |
| 控制台 `consoleread`、`consoleintr` | 输入缓冲区及下标 `r`、`w`、`e` | 协调读取、写入与编辑，防止读到尚未提交的输入 |

文件系统操作索引节点（inode，见 `fs.c`）和缓存块（见 `bio.c`）时会用到睡眠锁。设 `s` 指向一把睡眠锁，`holdingsleep(s)` 在 `s->lk` 保护下检查它是否已锁定且持有者的 `pid` 等于当前进程号。[^s1p102]

> [!note] 补充解释
> 对照 MIT 的 [sleeplock.c](https://github.com/mit-pdos/xv6-riscv/blob/f5dea58cc1057f2b076cdb90b446c2c21d91171e/kernel/sleeplock.c)，`acquiresleep(s)` 先取得 `s->lk`。只要 `s->locked` 非零，就调用 `sleep(s, &s->lk)` 等待并在返回后复查。锁空闲时，进程把 `s->locked` 置为 $1$，记下自己的进程号，随即放开 `s->lk`。
>
> 此时进程仍独占受保护的 inode，其他进程却可以取得 `s->lk` 来检查锁的状态。释放时，`releasesleep(s)` 在 `s->lk` 保护下清零 `locked` 和 `pid`，执行 `wakeup(s)`，再放开 `s->lk`。

## 睡眠与唤醒的锁交接

假设读者持锁发现管道为空。它若带着管道锁一直睡，写者就拿不到锁来填入数据。若它先放锁，等写者写入并发出唤醒后才登记睡眠，唤醒时又找不到它。即使管道里已有数据，读者也可能一直睡下去。这就是**丢失唤醒**（lost wakeup）。[^s1p103]

xv6 把等待的对象标识称为**等待通道**（wait channel）。`chan` 是存入进程控制块 `p->chan` 的指针值。调用者用条件锁 `lk` 保护“是否有数据”等共享条件，内核用进程锁 `p->lock` 保护进程的通道和状态。下面按讲义所用的双参数 `sleep` 跟踪一次等待。[^s1p104]

1. **检查条件**。读者持有 `lk`，发现需要等待，带锁调用 `sleep(chan, lk)`。
2. **交接保护**。`sleep` 先执行 `acquire(&p->lock)`，再执行 `release(lk)`。从这一步起写者可以改变条件，但它要检查读者的状态，仍须取得同一把 `p->lock`。
3. **登记并切出**。读者写入 `p->chan = chan` 和 `p->state = SLEEPING`，仅持进程锁调用 `sched()`。切到调度器后，由调度器释放进程锁。
4. **唤醒**。写者持有条件锁，改变条件后调用 `wakeup(chan)`。调用时不能已持有任何进程锁。它遍历除自己外的进程，逐个取得进程锁，把处于 `SLEEPING` 且通道匹配的进程改为 `RUNNABLE`，随即释放该进程锁。
5. **恢复**。调度器选中读者，持其进程锁把状态改为 `RUNNING` 并切回。读者从 `sched()` 返回，清空 `p->chan`，释放进程锁，重新取得 `lk`，再从 `sleep` 返回。

![xv6 睡眠和唤醒的锁交接](../assets/l20-sleep-and-wakeup.png)

图：左侧 `sleep` 先获取 `p->lock` 再释放 `lk`，右侧 `wakeup` 也须持有对应的进程锁才能检查睡眠状态和通道。

最容易漏掉的情况是读者在第 2 步刚放开条件锁，另一颗 CPU 上的写者就赶来。即使此时读者还没写入 `SLEEPING`，写者也只能等到第 3 步完成后才能检查它。

```mermaid
sequenceDiagram
    participant R as 读者
    participant W as 写者
    participant S as 调度器
    R->>R: 持条件锁检查为空，取得进程锁
    R->>R: 释放条件锁
    W->>W: 取得条件锁，写入数据
    W->>W: wakeup 等待读者的进程锁
    R->>R: 登记通道，置为 SLEEPING
    R->>S: sched 切出
    S->>S: 释放读者的进程锁
    W->>W: 取得进程锁，改为 RUNNABLE
    W->>W: 释放进程锁，再释放条件锁
    S->>R: 选中读者，持进程锁切回
    R->>R: 清通道，释放进程锁，重取条件锁
```

> [!note] 补充解释
> 进程锁跨切换的交接可对照 MIT 的 [proc.c 历史版本](https://github.com/mit-pdos/xv6-riscv/blob/f5dea58cc1057f2b076cdb90b446c2c21d91171e/kernel/proc.c) 中的 `scheduler` 和 `sched`。不同版本的接口可能变化，读代码时要把调用点和函数实现放在同一版本中看。

> [!warning] 易错点
> xv6 的进程管理、缓冲区和管道都借助等待与唤醒实现同步。把 `sleep`、`wakeup` 类比为信号量的 $P$、$V$ 操作，只能帮助记忆谁等、谁唤醒。这个版本没有直接提供计数信号量。若无人等待，`wakeup` 不留下许可。若有多个匹配者，它会全部唤醒。是否能继续执行，取决于进程重获条件锁后在 `while` 中复查的结果。[^s1p103][^s1p104]

## 管道的环形缓冲区

生产者写得比消费者读得快时，写者必须停下来，以免覆盖未读数据。管道（pipe）用 `pi->lock` 保护有限的**环形缓冲区**（ring buffer）`pi->data`、读写计数和两端的打开状态。互斥保证一次只有一个执行者修改这些数据，条件同步决定何时可以读写。[^s1p105]

设容量为 $B$ 字节（`PIPESIZE`），累计读、写字节数分别为 $R$（`nread`）和 $W$（`nwrite`）。每读或写一个字节，相应计数加一。先按计数器尚未溢出来推导。[^s1p105]

- 未读字节数为 $W-R$，满足 $0\le W-R\le B$，可写空间为 $B-(W-R)$。
- 空时 $W=R$，满时 $W=R+B$。这两种情况下 $W\bmod B=R\bmod B$，只比较数组下标无法区分空满。
- 下一个读位置为 $R\bmod B$，下一个写位置为 $W\bmod B$。`pi->data[pi->nwrite++ % PIPESIZE]` 用递增前的计数取下标，写满一圈后下标回到零，计数继续增长。

### 谁睡在哪个通道

通道看的是字段的**地址**。即使两个字段的值都为零，`&pi->nread` 与 `&pi->nwrite` 仍是两个不同的通道。[^s1p105]

| 等待者 | 需要等待的情形 | 睡眠通道 | 谁会唤醒它 |
| --- | --- | --- | --- |
| 读者 | 管道空且写端仍开着 | `&pi->nread` | 写者写完一批、发现管道满或关闭写端 |
| 写者 | 仍有数据要写，管道满且读端仍开着 | `&pi->nwrite` | 读者结束一次读取或关闭读端 |

下面是按 `pipewrite` 和 `piperead` 提炼的 C 风格教学伪码。`n` 是请求的字节数，`i` 是已成功传输的字节数，`pr` 是当前进程。`src` 和 `dst` 分别指向用户的源缓冲区和目标缓冲区。假定用户缓冲区有效，省略页表和逐字节拷贝的错误处理。[^s1p105]

```c
// pipewrite
acquire(&pi->lock);
i = 0;
while (i < n) {
    if (!pi->readopen || killed(pr)) {
        release(&pi->lock);
        return -1;
    }
    if (pi->nwrite == pi->nread + PIPESIZE) {
        wakeup(&pi->nread);             // 已有数据可读
        sleep(&pi->nwrite, &pi->lock);  // 醒来后从循环顶部复查
    } else {
        pi->data[pi->nwrite++ % PIPESIZE] = src[i++];
    }
}
wakeup(&pi->nread);
release(&pi->lock);
return i;
```

写满时要先通知读者。假设读者正在等数据，写者一次想写入超过容量的字节，若它坚持等全部写完才唤醒读者，就会在写满后自己也睡下，双方都等不到对方。

```c
// piperead
acquire(&pi->lock);
while (pi->nread == pi->nwrite && pi->writeopen) {
    if (killed(pr)) {
        release(&pi->lock);
        return -1;
    }
    sleep(&pi->nread, &pi->lock);
}
for (i = 0; i < n; i++) {
    if (pi->nread == pi->nwrite)
        break;
    dst[i] = pi->data[pi->nread++ % PIPESIZE];
}
wakeup(&pi->nwrite);
release(&pi->lock);
return i;
```

读者只在开始取数据前等待。一旦开始读，把现有数据读空就返回，允许少于请求量。原代码用 `copyin` 把用户数据取到内核，写入前若拷贝失败就退出循环。读时先取字节并递增 `nread`，再用 `copyout` 送往用户空间。若这一步失败，读计数已经推进，但该字节不计入返回值 `i`。[^s1p105]

> [!note] 补充解释
> MIT 的 [pipe.c](https://github.com/mit-pdos/xv6-riscv/blob/f5dea58cc1057f2b076cdb90b446c2c21d91171e/kernel/pipe.c) 定义 $B=512$ 字节。`pipeclose` 持管道锁把 `writeopen` 清零并唤醒读者，或把 `readopen` 清零并唤醒写者。每次调用都会执行 `release(&pi->lock)`。只有读写两端都关闭时，才会在解锁后调用 `kfree` 回收管道。
>
> 写端关闭后，读者仍可取完剩余字节，随后对空管道的读返回 $0$，即文件结束（EOF）。读端关闭后，仍想写入的进程复查 `readopen` 时返回 $-1$。关闭不会增加数据或空间，却会改变继续等待的条件。

> [!example] 自拟例题：读下标绕回后，写者能写在哪里
> 设 $B=512$，$R=510$，$W=1021$，两端都打开。写者还要写入两个字节。
>
> 1. 已用 $1021-510=511$ 字节，只剩一个空位。写者把第一个字节放在 $1021\bmod512=509$ 处，$W$ 增至 $1022$。
> 2. 此时 $1022=510+512$，缓冲区满。下一读、写下标都是 $510$。写者唤醒读者，自己睡在 `&pi->nwrite` 上。
> 3. 读者依次从下标 $510,511,0$ 读走三个字节，$R$ 增至 $513$，唤醒写者并释放管道锁。
> 4. 写者重获锁，算出还有 $512-(1022-513)=3$ 个空位，把第二个字节写到刚腾出的下标 $510$。此时 $W=1023$，未读量为 $1023-513=510$ 字节。

> [!info] 可视化资源
> - [OSTEP 图 30.11–30.14｜生产者与消费者该唤醒谁](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-cv.pdf#page=11)。从图 30.11 的 c5 追到最后一行，再对照图 30.14 和 xv6 管道，找出读走数据后应通知哪一类等待者。

> [!question]- 自测：读者已被唤醒，却过了很久才从 `sleep` 返回。只看 `RUNNABLE` 能断定它一直在等管道锁吗？
> 不能。它可能尚未被调度，也可能在恢复执行后才遇到管道锁竞争。要分别记录变为就绪、实际开始执行和重新取得条件锁的时刻。

> [!question]- 自测：两个读者都在等空管道，写者写入一个字节后保持写端打开。为什么第二个读者醒来还可能睡回去？
> 两个读者都会就绪。第一个取得管道锁的读者可以取走唯一的字节，第二个取得锁时发现管道又空了且写端仍开着，必须继续等待。若把等待循环改成单次判断，它就可能错误地返回 $0$。

> [!question]- 自测：管道中剩两个字节，最后一个写端已关闭。唯一的读者连续两次各请求五个字节，返回值是多少？
> 依次为 $2$ 和 $0$。第一次读完剩余数据就退出复制循环，第二次发现管道空且写端已关，跳过等待，直接返回文件结束。

> [!info]- 来源
> - slides09.pdf：PDF p.98–107

[^s1p98]: slides09.pdf-PDF p.98
[^s1p100]: slides09.pdf-PDF p.100
[^s1p101]: slides09.pdf-PDF p.101
[^s1p102]: slides09.pdf-PDF p.102
[^s1p103]: slides09.pdf-PDF p.103
[^s1p104]: slides09.pdf-PDF p.104
[^s1p105]: slides09.pdf-PDF p.105

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：05 安全状态与死锁避免](05-safe-states.md)
