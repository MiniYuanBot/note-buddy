---
schema_version: 1
type: "course-note"
title: "05 互斥锁与条件等待"
aliases: ["05 互斥锁与条件等待"]
course: "os"
lecture: "L19"
section: "section-5"
excerpt: "用单槽生产消费追踪等待与唤醒时的锁归属"
tags: ["操作系统"]
---

# 05 互斥锁与条件等待

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：04 读写者管程](04-reader-writer-monitor.md)

> [!abstract] 本节要点
> - 互斥锁保护对共享状态的一整次操作，条件变量让暂时不能继续的线程让出锁、等状态改变。
> - 别人持锁时，`pthread_mutex_lock` 阻塞等待，`pthread_mutex_trylock` 立即返回失败，调用者仍无权进入临界区。
> - 单槽中生产者等空位、放入后通知消费者，消费者等数据、取走后通知生产者。
> - 调用 `pthread_cond_wait` 时须持锁，释放锁与进入等待是一个原子动作，成功返回时已重新持锁，仍须用 `while` 复查条件。

## Pthreads 的两组接口

两个线程同时给余额加一，要避免一次更新覆盖另一次。消费者读到空槽时，即使独占缓冲区也取不到数据，还得等生产者先放入一件产品。POSIX 线程库（Pthreads）给这两个问题各提供了一组接口。[^s1p69][^s1p72]

| 共享对象 | 作用 | 初始化与销毁 | 运行时操作 |
| --- | --- | --- | --- |
| **互斥锁**（mutex），`pthread_mutex_t` | 一次只允许一个持锁者访问临界区 | `pthread_mutex_init`、`pthread_mutex_destroy` | `pthread_mutex_lock`、`pthread_mutex_trylock`、`pthread_mutex_unlock` |
| **条件变量**（condition variable），`pthread_cond_t` | 让等待某个条件的线程在状态变化后有机会再检查 | `pthread_cond_init`、`pthread_cond_destroy` | `pthread_cond_wait`、`pthread_cond_signal`、`pthread_cond_broadcast` |

互斥锁常用于用户空间线程库。可以用 $0$ 表示未锁、$1$ 表示已锁来理解它的两种状态，实际代码通过接口操作锁。进入临界区前先获取锁（`lock` 或 `acquire`），退出时释放锁（`unlock` 或 `release`）。[^s1p70]

假设其他线程正持有这把普通锁。调用 `pthread_mutex_lock` 的线程会阻塞，直到成功获得锁才能继续。调用 `pthread_mutex_trylock` 则立即得到 `EBUSY`，可以去做与共享数据无关的工作，稍后重试。两种调用成功时都要负责解锁。[^s3b8]

### 余额更新的临界区

假设余额初值为 $10$。按读、加、写三步推演无锁更新，两个线程若都先读到 $10$，就会各自写回 $11$。要得到 $12$，所有更新者必须用同一把锁保护从读取到写回的全过程。下面用宏静态初始化这把锁。[^s1p74]

```c
#include <pthread.h>

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static int balance = 10;

void deposit_one(void) {
    pthread_mutex_lock(&lock);
    balance = balance + 1;
    pthread_mutex_unlock(&lock);
}
```

OSTEP 示例中首字母大写的 `Pthread_mutex_lock` 是失败时退出的封装。这里和下文直接调用小写的 POSIX 接口，教学代码假设各调用成功，实际程序应检查返回值，尤其要避免加锁失败后继续改写共享数据。

### 原子交换与等待队列

> [!info] 依据讲义整理
> 这段伪代码把 `locked` 初始化为假、等待队列置空。加锁时，`atomic_swap(&locked, true)` 写入真并返回旧值。旧值为假就拿到锁，为真就把自己加入队列、调用 `yield_cpu()`，再次运行时重试。解锁者把标志换回假，若队列非空就移出并唤醒一个线程。[^s1p71]
>
> 这里的原子交换只保护标志。假设乙发现锁忙，尚未入队，甲就解锁，看到空队列直接离开。乙此时才入队，若接着直接睡眠，可能再也没人唤醒它。按伪代码只让出时间片，乙仍可被调度，若锁仍忙还可能重复入队。实现阻塞锁时还要协调队列访问、入睡和唤醒，单靠 `yield_cpu()` 做不到。

## 单槽生产者与消费者

一把锁能让两次写入串行执行，但生产者仍可能连续两次拿到锁，第二次覆盖尚未取走的数据。为此，每个线程拿锁后都要检查槽的状态。[^s1p75]

约定 `buffer == 0` 表示空槽，生产者依次写入 $1$ 到 $\mathrm{MAX}=10^9$，消费者取走同样多件。这里 `MAX` 是产品总数，槽的容量始终为 $1$。两个条件变量的后缀表示**谁在等**。

| 线程 | 可以继续的条件 | 条件不满足时等待 | 修改槽后通知 |
| --- | --- | --- | --- |
| 生产者 | `buffer == 0` | `condp`，等空位 | 写入产品后通知 `condc` |
| 消费者 | `buffer != 0` | `condc`，等数据 | 取走并清零后通知 `condp` |

两个线程都用 `the_mutex` 保护检查和修改。下面把取走产品写成两步，先将产品复制到局部变量 `item`，再把槽清零。解锁后消费者可以处理自己的副本。两个线程函数均以 `return NULL` 结束，对应图中的 `pthread_exit(0)`。[^s1p75]

```c
#include <pthread.h>

#define MAX 1000000000
static pthread_mutex_t the_mutex;
static pthread_cond_t condc, condp;
static int buffer = 0;

static void *producer(void *arg) {
    (void)arg;
    for (int i = 1; i <= MAX; ++i) {
        pthread_mutex_lock(&the_mutex);
        while (buffer != 0)
            pthread_cond_wait(&condp, &the_mutex);
        buffer = i;
        pthread_cond_signal(&condc);
        pthread_mutex_unlock(&the_mutex);
    }
    return NULL;
}

static void *consumer(void *arg) {
    (void)arg;
    for (int i = 1; i <= MAX; ++i) {
        pthread_mutex_lock(&the_mutex);
        while (buffer == 0)
            pthread_cond_wait(&condc, &the_mutex);
        int item = buffer;
        buffer = 0;
        pthread_cond_signal(&condp);
        pthread_mutex_unlock(&the_mutex);
        (void)item;  // 省略对产品副本的处理
    }
    return NULL;
}
```

主线程先用默认属性初始化三个同步对象，再创建消费者和生产者。两次 `pthread_create` 都成功后才调用 `pthread_join`，逐个等待线程结束并回收线程资源。即使先等生产者，已经启动的消费者也可以并发运行。等两次 `pthread_join` 都成功返回，才可以销毁两个条件变量和互斥锁。[^s1p73][^s3b8]

```c
int main(void) {
    pthread_t pro, con;
    pthread_mutex_init(&the_mutex, NULL);
    pthread_cond_init(&condc, NULL);
    pthread_cond_init(&condp, NULL);

    pthread_create(&con, NULL, consumer, NULL);
    pthread_create(&pro, NULL, producer, NULL);
    pthread_join(pro, NULL);
    pthread_join(con, NULL);

    pthread_cond_destroy(&condc);
    pthread_cond_destroy(&condp);
    pthread_mutex_destroy(&the_mutex);
    return 0;
}
```

## 条件等待时的锁归属

消费者拿锁后发现槽空。若它一直占着锁等，生产者就无法写入。若它自行解锁，过一会儿再登记等待，生产者又可能恰在这段间隔里完成写入和通知。为了解决这两个问题，`pthread_cond_wait(&condc, &the_mutex)` 要同时知道等哪个条件、交出哪把锁。[^s1p76][^s3b9]

1. **调用前**，消费者持有 `the_mutex`，检查出 `buffer == 0`。
2. **等待时**，`wait` 原子地释放这把锁并在 `condc` 上等待。生产者这时可以拿锁，写入产品并通知消费者。发出通知后，生产者仍持锁，直到执行 `unlock`。
3. **成功返回时**，消费者已重新拿到同一把锁。它回到 `while` 检查槽里的实际值，非空才取走，无须再调一次 `lock`。

```mermaid
sequenceDiagram
    participant C as 消费者
    participant P as 生产者
    C->>C: lock，检查到空槽
    C->>C: wait，原子地解锁并等待 condc
    P->>P: lock，写入第一件产品
    P-->>C: signal 通知 condc
    Note over P,C: 生产者仍持锁，消费者还不能取
    P->>P: unlock
    C->>C: 重新拿锁，wait 返回
    C->>C: while 复查，取走并清零
    C-->>P: signal 通知 condp
    C->>C: unlock
```

> [!note] 补充解释
> [POSIX 对 pthread_cond_wait 的规定](https://pubs.opengroup.org/onlinepubs/9799919799/functions/pthread_cond_wait.html)限定了这里的“原子性”。若另一线程在等待者释放互斥锁后取得它，再通知该条件变量，效果应当如同等待者已经阻塞后才发出通知。POSIX 还允许**虚假唤醒**（spurious wakeup），即使只有一个消费者，成功返回也不能证明槽中有数据。
>
> 同一条件变量上只要还有线程阻塞，其他线程就必须用同一把互斥锁在它上面等待。反过来，`condp` 和 `condc` 两个条件变量可以共用保护 `buffer` 的 `the_mutex`。

### 唤醒后的条件复查

有线程等待时，`pthread_cond_signal` 至少唤醒一个等待者，`pthread_cond_broadcast` 唤醒该条件变量上的所有等待者。两者都不会给等待者预留产品或空位。和 [Mesa 通知后的竞争](02-mesa-notification.md) 一样，生产者醒来要重新确认有空位，消费者醒来要重新确认有数据。下图以生产者为例。[^s1p72][^s1p77]

![单槽缓冲区的生产者等待循环](../assets/l19-pthread-predicates.png)

图：黄色标出的 `while` 让生产者每次醒来都重新检查槽位，确认槽空后才写入数据并通知消费者。

> [!warning] 易错点
> 把 `while` 换成 `if`，即使每次访问都持锁，也会出错。把例子扩展到两个消费者，设两者都在等 `condc`，生产者放入一件产品后广播。第一个拿回锁的消费者取走产品，将槽清零后解锁。第二个消费者随后也能持锁返回，但 `if` 已经检查过一次，它会直接执行 `int item = buffer`，把空槽标记 $0$ 当成产品。用 `while` 就会再次进入等待。[^s1p78][^s3b9]

> [!info] 可视化资源
> - [OSTEP《Condition Variables》图 30.11–30.12：单槽缓冲区该唤醒谁](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-cv.pdf)。在图 30.11 找到 `Oops! Woke Tc2`，想想取走唯一一件产品后误唤醒另一名消费者会怎样。再对照图 30.12 第 10、23 行，找出谁等在 `empty` 上、谁负责通知它。

### 与 L18 信号量顺序的对照

把 L18 的有界缓冲区容量设为 $1$。消费者先执行 `P(full)` 等产品，再执行 `P(mutex)` 取得互斥权。这里的 `full` 是消费者等产品时使用的计数信号量，和[按阻塞原因命名的条件变量](01-monitor-handoff.md)含义不同。若先拿 `mutex` 再在空槽上执行 `P(full)`，这个操作不会替它释放 `mutex`。生产者进不来，消费者等的 `V(full)` 也就不会发生。Pthreads 可以先加锁检查，关键就在于 `pthread_cond_wait` 会在阻塞时交出这把锁。[^s3b9]

> [!tip] 课堂强调
> 期末可能指定用信号量与 PV 操作、管程、锁加条件变量中的一种来解决经典同步问题。复习时可用三种办法分别重做 L18 的题，逐一核对谁在等、等什么、谁能改变条件。[^s3b9]

## L07 回顾：时间片轮转

比较调度算法时，先分清要算任务多久完成，还是在就绪队列里等了多久。进程 $i$ 的**周转时间**（turnaround time）为 $T_i=C_i-A_i$，其中 $A_i$ 为到达时刻，$C_i$ 为完成时刻。**等待时间**（waiting time）$W_i$ 是各段就绪等待时间之和。若进程只在就绪和运行之间切换，实际运行时间为 $B_i$，则 $W_i=T_i-B_i$。两个进程的平均周转时间和平均等待时间分别是 $\frac{T_A+T_B}{2}$ 和 $\frac{W_A+W_B}{2}$。[^s3b9]

以两个各需 $100\,\mathrm{ms}$ 的任务为例。假设它们同时到达、只使用 CPU，忽略切换开销，依次跑完时分别在 $100\,\mathrm{ms}$ 和 $200\,\mathrm{ms}$ 完成，平均周转时间为 $150\,\mathrm{ms}$。若时间片小于 $100\,\mathrm{ms}$，轮转让第二个任务更早获得 CPU，也让第一个任务晚于 $100\,\mathrm{ms}$ 完成。最后一个仍在 $200\,\mathrm{ms}$ 完成，因此平均周转时间会超过 $150\,\mathrm{ms}$。计入切换开销，频繁轮转的代价还会增加。若短任务排在长任务后面，轮转能让短任务较早得到响应，又无须像短作业优先那样预先判断谁更短。[^s3b10]

> [!question]- 自测：主线程创建消费者后立刻 `join` 它，打算等它返回再创建生产者。初始槽空，程序停在哪里？
> 消费者在 `condc` 上等待产品，主线程在 `pthread_join` 中等待消费者退出。虽然消费者已释放锁，生产者却尚未创建。要把两次创建都放在首次 `join` 前。

> [!question]- 自测：生产者写入第一件产品并通知时还没有消费者在等待，随后它自己又抢到锁。第一件产品会丢失吗？
> 不会。它看到槽非空，便在 `condp` 上等待并释放锁。消费者稍后拿锁会直接看到产品，取走后通知 `condp`。先前的通知没有保留，产品仍保存在槽里。

> [!question]- 自测：若产品编号改为从 $0$ 开始，第一件写入后消费者为什么可能继续睡眠？怎样修改？
> 编号 $0$ 与空槽标记冲突，消费者复查仍判空，生产者还可能覆盖这件产品。可在同一把锁下另设布尔量 `occupied` 判断占用状态，写入后置真，取走后置假，产品编号就可以为 $0$。

> [!info]- 来源
> - slides09.pdf：PDF p.69–79
> - L19.docx：DOCX body 182–239

[^s1p69]: slides09.pdf-PDF p.69
[^s1p72]: slides09.pdf-PDF p.72
[^s1p70]: slides09.pdf-PDF p.70
[^s3b8]: L19.docx-DOCX body 182-201
[^s1p74]: slides09.pdf-PDF p.74
[^s1p71]: slides09.pdf-PDF p.71
[^s1p75]: slides09.pdf-PDF p.75
[^s1p73]: slides09.pdf-PDF p.73
[^s1p76]: slides09.pdf-PDF p.76
[^s3b9]: L19.docx-DOCX body 202-233
[^s1p77]: slides09.pdf-PDF p.77
[^s1p78]: slides09.pdf-PDF p.78
[^s3b10]: L19.docx-DOCX body 234-239

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：04 读写者管程](04-reader-writer-monitor.md)
