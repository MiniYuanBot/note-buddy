---
schema_version: 1
type: "course-note"
title: "07 完成变量、顺序锁与线程屏障"
aliases: ["07 完成变量、顺序锁与线程屏障"]
course: "os"
lecture: "L23"
section: "section-7"
excerpt: "追踪完成通知、快照校验与多轮屏障的放行条件"
tags: ["操作系统"]
---

# 07 完成变量、顺序锁与线程屏障

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：06 自旋锁、信号量、读写锁与 RCU](06-spinlocks-semaphores-and-rcu.md) · [下一节：08 机器人协作与 futex](08-robot-coordination-and-futex.md)

> [!abstract] 本节要点
> - 完成变量记录已发生的事件，先调用 `complete()`，后来的等待者也能收到通知。
> - 顺序锁让写者互斥，普通读者只在复制前后读到同一个偶数序号时接受快照。
> - 线程屏障要求本轮全员到齐才能放行，多轮复用时还要防止快线程取走上一轮的通行许可。

## 完成变量

内核任务把工作交出去后，可能还没来得及等待，对方就已完成。此时只唤醒正在睡眠的任务，通知就会落空。

**完成变量**（completion variable）用一个共享的 `struct completion` 记录特定事件的完成次数，并维护等待队列。下面两个任务使用同一个对象 `c`。[^s3p53]

1. 启动工作前调用 `init_completion(&c)`，初始化等待队列，把 `done` 置零。
2. 等待方调用 `wait_for_completion(&c)`。若没有可用通知，它就睡眠。按 [Linux 完成变量接口](https://docs.kernel.org/scheduler/completion.html)的要求，等待方应在允许睡眠且中断开启的进程上下文调用它。
3. 工作方写好结果后调用 `complete(&c)`，增加一次完成记录，有等待者时唤醒其中一个。等待方消耗一次记录后返回，才使用结果。

若第 3 步先于第 2 步，`done` 先从 $0$ 变成 $1$，随后等待方把它减回 $0$，无须睡眠。和初值为零的[信号量](06-spinlocks-semaphores-and-rcu.md)一样，通知可以积累。完成变量专门表达某件事已经做完，等待方用完结果无需归还许可。这里的通知也不会触发[用户态信号处理函数](04-signals-and-delivery.md)。[^s4b7]

### 父进程何时从 vfork 返回

> [!info] 依据讲义整理
> Linux 3.0 的 `vfork()` 让子进程暂时共享父进程的用户地址空间。父进程中调用 `vfork()` 的线程要等到子进程脱离这份地址空间，才能继续运行。[^s3p54]

1. [Linux 3.0 的 `do_fork()`](https://github.com/torvalds/linux/blob/v3.0/kernel/fork.c) 用 `copy_process()` 创建子任务 `p`。`CLONE_VM` 让父子共享地址空间描述符 `mm`，`CLONE_VFORK` 启用等待逻辑。父线程在自己的内核栈上分配完成变量 `vfork`。源码先让 `p->vfork_done` 指向它，再调用 `init_completion(&vfork)`，下图把这两步的次序对调了。
2. 父线程执行 `wake_up_new_task(p)` 让子任务可运行，再调用 `wait_for_completion(&vfork)`。两种写法都在唤醒子任务前完成了指针设置和对象初始化。即使子任务抢先发出通知，父线程也能读到完成记录。
3. 子进程成功执行 `exec` 换用新地址空间，或退出时，`mm_release()` 取出 `vfork_done`，清空子任务中的指针，再调用 `complete(vfork_done)`。此后父线程可以返回，子进程新装入的程序仍可继续执行。

![父子进程通过完成变量同步](../assets/l23-vfork-completion.png)

图：对照两段代码中标红的调用，父进程在 `wait_for_completion` 等待，子进程在 `mm_release` 中调用 `complete`，两者操作同一个完成变量。

## 顺序锁

读一个不断递增的 $64$ 位计数器时，$32$ 位机器可能要分两次取数。若两次读取之间低半部溢出并向高半部进位，拼出的数可能从未出现过。要让写者及时更新，可以让读者自行检查这次复制是否可靠。

**顺序锁**（seqlock）把写者互斥锁和序列计数器结合起来。写者之间串行，写者无须等普通读者退出。普通读者不加锁，发现冲突就丢弃副本重读。它适合读多写少、数据简单且复制开销小的场合。写入过于频繁时，读者可能反复重试。[^s3p55]

1. 写者取得锁，把偶数序号加一变为奇数，表示正在写。改完数据后再加一恢复偶数，然后释放锁。
2. 读者取得起始偶数序号 $s_0$，把数据复制到局部变量，再取序号 $s_1$。假设一次读取期间序号不会绕回原值，只有 $s_0=s_1$ 且两者均为偶数，副本才来自同一次稳定状态。

```mermaid
flowchart TD
  A["读取起始序号"] --> B{"是偶数吗？"}
  B -->|否，写入中| A
  B -->|是| C["复制共享数据到局部变量"]
  C --> D{"再次读取的序号与起始值相同吗？"}
  D -->|否，丢弃副本| A
  D -->|是| E["使用这份快照"]
```

### 节拍计数与序号

`jiffies_64` 是内核维护的 $64$ 位节拍计数。两次采样相差 $\Delta J$ 个节拍，若每秒有 $\mathrm{HZ}$ 个节拍，对应的时间间隔约为 $\Delta J/\mathrm{HZ}$ 秒。把它直接解释成从 1970 年 1 月 1 日起的秒数会混淆节拍与日历时间。另一个量 `seq` 才是检查本次读取的序号。[^s3p56][^s4b7]

下面沿用讲义中的 `xtime_lock`，分别写出更新一个节拍和读取计数的 C 语言示意代码。

```c
/* 写者 */
write_seqlock(&xtime_lock);
++jiffies_64;
write_sequnlock(&xtime_lock);

/* 读者，位于 get_jiffies_64() 中 */
unsigned seq;
unsigned long long ret;
do {
    seq = read_seqbegin(&xtime_lock);
    ret = jiffies_64;
} while (read_seqretry(&xtime_lock, seq));
return ret;
```

> [!example] 例：一次进位怎样拼出错误的值
> 假设起始序号为 $8$，用十六进制的 `高位:低位` 表示两个 $32$ 位半部。
>
> 1. 读者记下 $8$，从 `00000000:FFFFFFFF` 取走高半部 `00000000`。
> 2. 写者把序号改为 $9$，将计数加一得到 `00000001:00000000`。这时新来的读者会在 `read_seqbegin()` 内等到序号变偶。原读者若此时复查，$8\ne9$，必须重读。
> 3. 假设原读者直到写者把序号改为 $10$ 才取低半部，就会拼出全零。复查时 $8\ne10$，即使两个序号都是偶数，仍要丢弃副本。
> 4. 重读时两次序号都为 $10$，才接受 `00000001:00000000`。此后写者仍可立即更新。

> [!note] 补充解释
> [Linux 6.12 的 `get_jiffies_64()`](https://github.com/torvalds/linux/blob/v6.12/kernel/time/jiffies.c) 在 `BITS_PER_LONG < 64` 时使用与 `jiffies_lock` 关联的序列计数器 `jiffies_seq`。读者调用 `read_seqcount_begin()` 和 `read_seqcount_retry()` 校验快照，无须获取写者锁。手写两次普通整数比较无法保证所需的访存顺序。

> [!warning] 易错点
> 若读者沿指针访问对象，写者可能已将对象释放。即便随后发现序号改变，非法访问也已经发生。对象的生命周期需要另行保护，例如采用 [RCU 的延迟回收](06-spinlocks-semaphores-and-rcu.md)。

## 线程屏障

把矩阵分成四块，四个线程各算一块。若下一轮需要读取相邻块的本轮结果，先算完的线程立即进入下一轮，就可能读到邻块的旧值。

**线程屏障**（barrier，又称栅栏、关卡）规定一组线程必须全部到达同一汇合点，才允许任何一个越过它。图中假设 $A,B,D$ 先后到达，它们都得等 $C$。等 $C$ 到达，四个线程都可以继续，实际运行次序仍由调度决定。[^s3p57][^s4b7]

![四个进程在屏障处汇合](../assets/l23-thread-barrier.png)

图：中图里 A、B、D 已到达屏障，仍要等 C 到达后，四者才能像右图那样越过屏障。

[内存屏障](05-atomics-and-memory-order.md)约束访存顺序，无法判断还有几个线程没算完。这里需要记录本轮到达人数。

> [!question] 思考题：如何用 P、V 操作实现屏障
> 如何用 P、V 操作实现一组线程的汇合屏障？[^s3p57]
>
> **提示**：谁能确定大家已经到齐？若下一轮仍用同一个屏障，最快的线程会不会拿走留给慢线程的许可？
>
> > [!success]- 解答（据课程内容整理）
> > 设固定的 $N\ge1$ 个线程每轮各调用一次屏障，均会到达。以下为伪码，共享变量只初始化一次。`P` 取一个许可，无许可时等待，`V` 发一个许可。闸门使用计数信号量，能累积 $N$ 个许可。
> >
> > **一次性屏障**。用 `m` 保护人数。最后到达者发出 $N$ 个许可，包括自己的一份。每个线程恰好取一个。
> >
> > ```text
> > shared count = 0
> > semaphore m = 1, gate = 0
> >
> > barrier_once():
> >     P(m)
> >     count += 1
> >     if count == N:
> >         repeat N times: V(gate)
> >     V(m)
> >     P(gate)
> > ```
> >
> > 当 $N>1$ 时，若把 `P(gate)` 移到 `V(m)` 前，第一个线程就会拿着 `m` 睡眠，其他线程无法登记，没人能开门。若只在发放许可后把人数清零就直接复用，也可能串轮。取 $N=2$，甲登记后在 `P(gate)` 前暂停，乙到达并发出两份许可。乙取一份通过，下一轮又取走剩下的一份，甲还没过第一轮，乙却已越过第二轮。
> >
> > **可复用屏障**。增加第二道闸门。第一道等全员到达，第二道等全员都已通过第一道。两道闸门各发 $N$ 份许可，用完自动关闭。
> >
> > ```text
> > shared count = 0
> > semaphore m = 1, first = 0, second = 0
> >
> > barrier():
> >     P(m)
> >     count += 1
> >     if count == N:
> >         repeat N times: V(first)
> >     V(m)
> >     P(first)
> >
> >     P(m)
> >     count -= 1
> >     if count == 0:
> >         repeat N times: V(second)
> >     V(m)
> >     P(second)
> > ```
> >
> > 1. $A,B,D$ 到达，人数从 $0$ 增至 $3$，无人能通过第一道门。$C$ 到达使人数变成 $4$，发出四份第一道门的许可。
> > 2. 假设 $A$ 最快，取一份后把人数减到 $3$，就得等第二道门。其余三人也各取一份并登记后，人数才降至 $0$。此时第一道门的四份许可已用尽，最后登记者发出四份第二道门的许可。
> > 3. 即使 $A$ 率先通过第二道门并算完下一轮，也只能把新一轮人数增至 $1$，随后停在第一道门。必须等其余三人各取完第二道门的旧许可、完成下一轮计算并重新登记，第一道门才会再次放行。这样两道门的许可都不会跨轮误用。

> [!info] 可视化资源
> - [《The Little Book of Semaphores》第 3.7.6 节的双闸门屏障](https://greenteapress.com/semaphores/LittleBookOfSemaphores.pdf#page=55)。对照 PDF 第 55 页的两处 `signal(n)`，追踪最后到达和最后离开第一道闸门的线程各发出了哪些许可。

> [!question]- 自测：子进程已成功执行新程序，父线程才调用等待函数。新程序还要运行一小时，父线程要等多久？
> 无须等这一小时。子进程脱离旧地址空间时已经发出通知，父线程可直接消耗这次完成记录。

> [!question]- 自测：读者前后看到的原始序号都是 $13$，数据两次也一样，能接受吗？
> 不能。奇数表明写者尚未完成，读者可能两次都读到同一个中间状态。标准的 `read_seqbegin()` 会先等到偶数。

> [!question]- 自测：四线程屏障的最后到达者只发三份许可，自己也执行一次取许可操作，会怎样？
> 四次申请只有三份许可，必有一个线程无法通过。若使用两道闸门，人数最多从 $4$ 减到 $1$，第二道门也无法打开。

> [!info]- 来源
> - slides12.pdf：PDF p.53–57
> - L23.docx：DOCX body 141–162

[^s3p53]: slides12.pdf-PDF p.53
[^s4b7]: L23.docx-DOCX body 141-162
[^s3p54]: slides12.pdf-PDF p.54
[^s3p55]: slides12.pdf-PDF p.55
[^s3p56]: slides12.pdf-PDF p.56
[^s3p57]: slides12.pdf-PDF p.57

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：06 自旋锁、信号量、读写锁与 RCU](06-spinlocks-semaphores-and-rcu.md) · [下一节：08 机器人协作与 futex](08-robot-coordination-and-futex.md)
