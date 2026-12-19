---
schema_version: 1
type: "course-note"
title: "04 读写者管程"
aliases: ["04 读写者管程"]
course: "os"
lecture: "L19"
section: "section-4"
excerpt: "用四个计数器推演读写准入和接续唤醒"
tags: ["操作系统"]
---

# 04 读写者管程

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：03 管程的两种构造](03-monitor-implementation.md) · [下一节：05 互斥锁与条件等待](05-pthread-condition-wait.md)

> [!abstract] 本节要点
> - 管程互斥执行准入和退出手续，实际读写在管程外进行，多个读者可以同时读，写者必须独占。
> - `reading_count` 只数已获准且尚未结束的读者，`write_count` 连排队的写者也算在内，`r_count` 和 `w_count` 分别数两个条件队列中的等待者。
> - 新读者遇到已登记的写者就等，最后一个读者结束时才通知写者。
> - 写者结束时先看有没有等待读者，有就唤醒一个，再由获准的读者逐个唤醒同伴。

## 准入与实际读写

如果把整个读操作放在互斥的管程过程中，第二个读者就得等第一个读完。**读者与写者问题**（readers–writers problem）允许读与读重叠，只要求写与读、写与写互斥。为此，`r_and_w` 把一次访问拆成三步。[^s1p57][^s3b6]

| 调用者 | 进入管程申请 | 申请返回后，在管程外执行 | 完成后再进管程 |
| --- | --- | --- | --- |
| 读者 | `start_r` | 读共享数据 | `finish_r` |
| 写者 | `start_w` | 写共享数据 | `finish_w` |

四个过程共用一个 [基础管程 `monitor_one`](03-monitor-implementation.md) 的实例 `instance`，都以 `enter(instance)` 开始，以 `leave(instance)` 结束。申请未获准时，调用者停在 `wait` 处并让出管程，其他线程才能进入并报告完成。申请返回后，计数器仍记录着在管程外读写的线程。[^s3b7]

## 四个计数器与两条等待队列

判断能不能读，需要知道有没有写者申请过且尚未完成。判断写完后该叫谁，又需要知道哪些人还在排队。四个计数器初值都为 $0$，但登记时机不同。[^s1p57]

| 计数器 | 统计对象 | 何时加一 | 何时减一 |
| --- | --- | --- | --- |
| `reading_count` | 已获准、未结束的读者 | `start_r` 通过检查或被唤醒后 | `finish_r` 中 |
| `write_count` | 已登记、未结束的写者，含等待者 | `start_w` 检查条件**之前** | `finish_w` 中 |
| `r_count` | 在读队列 `rq` 等待的读者 | `wait` 登记读者 | `signal` 选出一个读者 |
| `w_count` | 在写队列 `wq` 等待的写者 | `wait` 登记写者 | `signal` 选出一个写者 |

`rq`、`wq` 分别用初值为 $0$ 的信号量实现，只提供 `P`、`V` 操作。管程用配套的整数判断队列里有没有人，调用 `wait` 或 `signal` 时把队列和计数器一起传入。刚到管程入口、尚未执行申请过程的线程不计入这两条队列。[^s3b7]

> [!example] 例：一个读者在读，一个写者到达
> 写者先把 `write_count` 从 $0$ 加到 $1$，再发现 `reading_count = 1`，于是在 `wq` 上等待，`w_count` 也变成 $1$。此刻无人写，但新读者会看到 `write_count > 0` 而排队。若把它理解成“正在写的人数”，就会错误地放行这个读者。[^s1p59]

## 申请与退出规则

读者与写者都可能在申请时阻塞。下面的教学伪代码采用 [Hoare 管程的即时移交](01-monitor-handoff.md)，被选中的线程从 `wait` 的下一句继续。读者能否直接进入和等待者能否被选中，要分别看 `start` 和 `finish` 的判断。

### 读者的申请与退出

1. **`start_r`** 先检查 `write_count > 0`。若成立，就调用 `wait(instance, rq, r_count)`。直接通过检查或被唤醒的读者都执行 `reading_count++`，再调用 `signal(instance, rq, r_count)`，让下一个等待读者也有机会读。
2. **`finish_r`** 先执行 `reading_count--`。只有结果为 $0$ 才调用 `signal(instance, wq, w_count)`，因为只要还有一人没读完，放行写者就会造成读写重叠。[^s1p58]

![读者开始与结束时的两次通知](../assets/l19-monitor-reader.png)

图：左栏中获准读的进程接着通知下一名等待读者，右栏中只有最后离开的读者才通知写者。

### 写者的申请与退出

1. **`start_w`** 先执行 `write_count++`。若 `write_count > 1` 或 `reading_count > 0`，就调用 `wait(instance, wq, w_count)`。这里比较的是 $1$，因为当前申请者已把自己算进去。只有自己是唯一登记的写者且无人读时，才能直接开始写。
2. **`finish_w`** 先执行 `write_count--`。若 `r_count = 0`，就调用 `signal(instance, wq, w_count)`。否则调用 `signal(instance, rq, r_count)`。对空队列发信号没有效果。[^s1p59]

![写者登记与结束时的队列选择](../assets/l19-monitor-writer.png)

图：左栏中写者在判断能否写入前就把自己计入写者总数，右栏中写者结束时先看有无读者等待，再决定通知哪一队。

> [!warning] 易错点
> `finish_w` 查的是 `r_count`。写者独占期间，`reading_count` 本来就为 $0$，用它判断会漏掉所有等待读者。这套规则会让已登记的写者挡住新读者，又会在写完时优先放行已排队的读者，不能概括成“写者总是优先”。[^s3b7]

## 读者之间的接续唤醒

一次 `signal` 最多唤醒一个线程。若写者结束时已有三个读者排队，谁负责唤醒其余两个？关键就在 `start_r` 登记读者后的那次 `signal`。[^s3b8]

假设写者 $W_1$ 正在写，读者 $R_1,R_2,R_3$ 先后进入 `rq`，随后 $W_2$ 也来申请写。按读者到达顺序唤醒，假定三人都获准后才有人读完。图中的箭头只表示信号引起的执行权移交。

```mermaid
sequenceDiagram
    participant A as 写者 W1
    participant B as 读者 R1
    participant C as 读者 R2
    participant D as 读者 R3
    participant E as 写者 W2
    A->>B: 写完，signal 读队列
    B->>C: 登记获准读，signal 读队列
    C->>D: 登记获准读，signal 读队列
    Note over D: 登记后再发信号，读队列已空
    Note over B,D: 三人可在管程外并发读
    D->>E: 假设 R3 最后读完，signal 写队列
```

| 动作完成后的状态 | `reading_count` | `write_count` | `r_count` | `w_count` |
| --- | --- | --- | --- | --- |
| $W_1$ 在写，三个读者和 $W_2$ 已排队 | $0$ | $2$ | $3$ | $1$ |
| $W_1$ 注销，选中 $R_1$，后者还未登记获准读 | $0$ | $1$ | $2$ | $1$ |
| $R_1$ 登记并选中 $R_2$ | $1$ | $1$ | $1$ | $1$ |
| $R_2$ 登记并选中 $R_3$ | $2$ | $1$ | $0$ | $1$ |
| $R_3$ 登记，再通知空的 `rq` | $3$ | $1$ | $0$ | $1$ |
| $R_1$、$R_2$ 先后读完 | $1$ | $1$ | $0$ | $1$ |
| $R_3$ 读完，选中 $W_2$ | $0$ | $1$ | $0$ | $0$ |
| $W_2$ 写完 | $0$ | $0$ | $0$ | $0$ |

表中 $W_1$ 注销后，`write_count` 仍为 $1$，因为 $W_2$ 还在 `wq`。此时没有人在写。$R_1$ 已获准读，它从 `wait` 后继续，直接执行 `reading_count++`。若这时另有新读者申请，它要等管程开放入口，再按 `write_count > 0` 的规则排队。

三个读者何时真正开始读？$R_3$ 登记完成时，紧急队列按先后顺序是 $[W_1,R_1,R_2]$。$R_3$ 向空的 `rq` 发信后退出 `start_r`，可以先去读。随后 $W_1$、$R_1$、$R_2$ 依次恢复并退出各自的管程过程。读者获准的次序和实际开始读的次序可以不同。

> [!warning] 易错点
> 把这段代码移到 [Mesa 管程](02-mesa-notification.md) 时，必须重新设计允许哪批读者通过的条件。若只把 `if` 改成 `while`，$R_1$ 会因为 $W_2$ 仍在登记中而再次睡眠。此时没有活跃读者能执行 `finish_r`，也没有活跃写者能执行 `finish_w`，两个队列都可能一直等下去。

> [!example] 例：删掉 `start_r` 里的 `signal` 会怎样？
> 设只有 $W_1$ 和这三个读者。$W_1$ 写完只叫醒 $R_1$。若 $R_1$ 省去接续通知，等它读完时，`finish_r` 只会通知空的写队列。此时共享数据已经空闲，$R_2$ 和 $R_3$ 却仍在等。若没有新请求，两人将一直睡下去。[^s3b8]

> [!info] 可视化资源
> - [OSTEP《Semaphores》图 31.13：用信号量实现读写锁](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-sema.pdf)。假设一个读者正在读、一个写者已在等待，分别沿图 31.13 第 14 至 18 行和这里的 `start_r` 走一遍，判断新来的读者能否进入。

## 同步机制的层次

> [!info] 依据讲义整理
> 从底向上看，硬件层提供原子操作及底层控制手段，如满足原子性要求的 `load/store`、开关中断、测试并设置（test-and-set）。系统层据此实现信号量、管程、锁和条件变量。应用层的并发进程或线程借助这些机制安排访问次序。读写者就是应用层的例子，它们调用 `start_r` 等接口，无须自行操作底层信号量。[^s1p60]

不同语言对管程的支持程度不同。Java 有内置的 `synchronized`，C++11 提供标准库的锁和条件变量，C 程序可以借助 [Pthreads 的锁与条件等待](05-pthread-condition-wait.md)。把互斥和同步逻辑集中到几个过程，能减少漏加锁、漏解锁的机会，也使检查读写互斥更容易。前提是所有线程都遵守这套访问协议，能绕过接口直接访问共享数据的代码仍可能破坏互斥。[^s3b8]

> [!question]- 自测：两个读者正在读，首个写者已排队，又来一个读者。四个计数器会是多少？第一个读者离开时会唤醒谁？
> 按 `reading_count`、`write_count`、`r_count`、`w_count` 的顺序是 $(2,1,1,1)$。新读者被已登记的写者挡住。第一个读者离开后还有一人读，谁也不会被唤醒。

> [!question]- 自测：把 `start_w` 里的 `write_count > 1` 改成 `write_count > 0`，系统空闲时第一个写者能否开始写？
> 不能。它先把自己计入，检查时已经有 `write_count = 1`，于是自己入队。若没有别的线程在读写，就没有人能执行结束过程来唤醒它。

> [!question]- 自测：一名写者正在写，另有一名写者和两名读者等待。若 `finish_w` 错把 `r_count = 0` 写成 `reading_count = 0`，下一位获准的是谁？
> 等待的写者会先获准。写者独占时 `reading_count = 0` 必然成立，错误分支会直接通知写队列。正确判断应看到 `r_count = 2`，先叫醒一名读者，再由它叫醒同伴。

> [!info]- 来源
> - slides09.pdf：PDF p.57–60
> - L19.docx：DOCX body 135–201

[^s1p57]: slides09.pdf-PDF p.57
[^s3b6]: L19.docx-DOCX body 135-159
[^s3b7]: L19.docx-DOCX body 160-181
[^s1p59]: slides09.pdf-PDF p.59
[^s1p58]: slides09.pdf-PDF p.58
[^s3b8]: L19.docx-DOCX body 182-201
[^s1p60]: slides09.pdf-PDF p.60

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：03 管程的两种构造](03-monitor-implementation.md) · [下一节：05 互斥锁与条件等待](05-pthread-condition-wait.md)
