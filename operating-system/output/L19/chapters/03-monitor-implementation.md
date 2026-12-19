---
schema_version: 1
type: "course-note"
title: "03 管程的两种构造"
aliases: ["03 管程的两种构造"]
course: "os"
lecture: "L19"
section: "section-3"
excerpt: "从 Java 对象锁和信号量追踪管程执行权"
tags: ["操作系统"]
---

# 03 管程的两种构造

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：02 Mesa 通知与条件复查](02-mesa-notification.md) · [下一节：04 读写者管程](04-reader-writer-monitor.md)

> [!abstract] 本节要点
> - 直接构造把共享数据封装在管程中，外部只能通过互斥执行的过程访问数据。
> - Java 的 `synchronized` 实例方法锁住接收调用的对象，生产者和消费者必须共用同一个缓冲区对象。
> - Java 的 `wait()` 释放对象锁，返回时已重新持锁，仍须用 `while` 复查条件。
> - 信号量构造的 Hoare 管程用 `mutex` 控制入口，用 `urgent` 暂停发信者，每个条件另有信号量和等待计数。
> - 条件上无人等待时 `signal` 直接返回，有人等待时立即交出执行权，等对方退出或再等待时优先恢复紧急队列中的线程。

## 直接构造与数据封装

即使给每次插入都加了锁，只要调用者还能绕过插入过程直接写数组，缓冲区中的产品数就可能与记录不符。**直接构造**利用语言提供的机制，把共享资源组织成**抽象数据类型**（abstract data type，ADT），只允许外部通过一组明确定义的操作访问实例。对于同一管程实例，在任一时刻至多有一个线程在其中执行。条件不满足时，线程还要能用条件等待让出执行权，让其他线程改变状态。[^s1p50][^s1p51]

直接构造的优势在于语言实现可以高效地支持互斥，调用者也少了自行配对 `P`、`V` 的负担。管程和信号量都能实现同步与互斥。要判断某种语言采用哪种交接规则，就看线程发出通知后是否仍持有执行权。[^s1p51][^s3b5]

## Java 的共享缓冲区

要让两个独立运行的线程交换产品，先找它们共享的对象，再看谁持有这个对象的锁。

1. 在外层类 `ProducerConsumer` 中，`producer` 和 `consumer` 都继承 `Thread`。类初始化时创建线程对象 `p`、`c` 和一个容量为 $N=100$ 的共享缓冲区 `mon`。`main` 调用 `p.start()`、`c.start()` 启动两个线程。[^s1p52]
2. 生产者在 `run()` 中循环调用 `produce_item()`，把结果交给 `mon.insert(item)`。消费者循环调用 `item = mon.remove()`，随后执行 `consume_item(item)`。生产与消费本身都在管程外。[^s1p53]
3. `mon` 私有地保存数组 `buffer`、产品数 `count`、下次读位置 `lo` 和下次写位置 `hi`，三个整数初值均为 $0$。两个存取方法都用 `synchronized` 修饰，执行其中任意一个都要先获得同一把对象锁。若两个线程各自新建一个 `mon`，它们会锁住不同对象，也就无法交换产品。[^s3b5]

> [!tip] 课堂强调
> Java 采用 [Mesa 式通知](02-mesa-notification.md)。插入前的 `if (count == N) go_to_sleep()` 只检查一次，应改成 `while (count == N) wait()`，让线程醒来后重新判断缓冲区是否仍满。[^s1p53][^s3b6]

> [!note] 补充解释
> `go_to_sleep()` 是示意性的封装名，Java 对象本身提供 `wait()`。按 [Java 21 的 Object 规范](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Object.html)，线程必须持有该对象的锁才能调用它的 `wait()` 或 `notify()`。调用 `wait()` 的线程进入该对象的**等待集**（wait set），释放在该对象上持有的锁，其他对象的锁仍由它持有。
>
> `notify()` 从等待集中任意选一个线程唤醒，通知者继续持锁。被选中的线程要重新竞争锁，获得锁后才能从 `wait()` 返回。Java 还允许虚假唤醒，因此即使只有一个生产者和一个消费者，也要复查条件。

下面是 `ProducerConsumer` 的缓冲区部分，限一名生产者和一名消费者。两个实例方法里的 `wait()` 与 `notify()` 都作用于当前对象 `this`。这里按插入逻辑补全取出操作，等待被中断时由调用者处理异常。

```java
static final int N = 100;
static final our_monitor mon = new our_monitor();

static class our_monitor {
    private final int[] buffer = new int[N];
    private int count = 0, lo = 0, hi = 0;

    public synchronized void insert(int val) throws InterruptedException {
        while (count == N) wait();
        buffer[hi] = val;
        hi = (hi + 1) % N;
        count++;
        if (count == 1) notify();
    }

    public synchronized int remove() throws InterruptedException {
        while (count == 0) wait();
        int val = buffer[lo];
        lo = (lo + 1) % N;
        count--;
        if (count == N - 1) notify();
        return val;
    }
}
```

等待条件需要循环检查，插入后的 `if (count == 1) notify()` 则只决定要不要通知。这次判断执行一次就够了。如果把它也改成 `while`，通知者一直持锁，消费者无法取走产品，`count` 就会一直等于 $1$。

> [!example] 写到数组末尾
> 设 `lo` 为 $0$、`hi` 为 $99$、`count` 为 $99$。插入时先写 `buffer[99]`，再把 `hi` 改为 $(99+1)\bmod 100=0$，产品数增至 $100$。此时读写下标相等，缓冲区已满。消费者取出 `buffer[0]` 后，`lo` 前进到 $1$，产品数降为 $99$，恰好腾出第一个空位，可以通知等候的生产者。

> [!warning] 易错点
> 满时若只用 `if` 检查一次，生产者虚假唤醒后就会执行 `buffer[hi] = val`。此时 `hi` 恰好指向最早尚未取走的产品，写入会覆盖它，随后 `count` 还会增加到 $101$。增加生产者或消费者时，两个条件共用等待集，单次 `notify()` 还可能选错等待者，不能直接照搬这套边界通知。

## 信号量构造的 Hoare 管程

只有信号量时，入口互斥可以用一个初值为 $1$ 的信号量解决。要实现 [Hoare 的即时交接](01-monitor-handoff.md)，还得让发信者暂停，并保证它恢复之前新来者不能抢先进入。这就是用已有同步机制**间接构造**管程的关键。[^s1p54][^s3b6]

基础模块 `monitor_one` 提供 `enter`、`leave`、`wait`、`signal` 四个操作。每个管程实例用一条 Pascal 记录 `one_instance` 保存表中前三项。每个条件各配一对独立的 `s` 和 `count`。[^s1p55][^s1p56]

| 名称 | 类型与初值 | 用途 |
| --- | --- | --- |
| `mutex` | 信号量，$1$ | 第一个到达的线程可以进入，其余线程在入口等待 |
| `urgent` | 信号量，$0$ | 发信者交出执行权后，在这里等候恢复 |
| `urgent_count` | 整数，$0$ | 已交出执行权、尚未获准恢复的发信者数 |
| `s` | 信号量，$0$ | 让等待这一条件的线程阻塞，首次等待不能自行通过 |
| `count` | 整数，$0$ | 已登记等待这一条件、尚未被选中唤醒的线程数 |

这里的信号量接口只提供 `P` 和 `V`。不能靠直接读信号量来判断队列是否为空。若用 `P(urgent)` 试探，就会消耗许可，甚至使调用者阻塞。因此用独立整数判断有没有等待者。条件计数也要逐个维护，否则有人等“非空”时，向“非满”发信也可能误以为有人接收。[^s3b6]

### 进入与退出

`enter` 只执行 `P(instance.mutex)`。退出时，`leave` 先检查 `urgent_count`。若大于 $0$，先减一，再执行 `V(instance.urgent)`，入口仍关闭。只有紧急队列为空，才执行 `V(instance.mutex)`。这两个分支只能选一个。[^s1p55]

![管程实例与进出过程](../assets/l19-monitor-entry.png)

图：右下角的 `leave` 先查紧急队列，若有人等待就先减计数并唤醒一人，只有紧急队列为空时才释放入口信号量。

### 等待与发信

`wait` 和 `signal` 通过 `VAR` 参数直接修改同一管程实例和同一组条件变量数据。这里的 `count` 统计等待者，和 Java 缓冲区中的产品数含义不同。[^s1p56]

1. **等待**时先执行 `count++`，登记自己。随后照搬 `leave` 的二选一操作，优先恢复一个紧急等待者，否则开放入口。无论走哪条分支，最后都要执行 `P(s)`。
2. **发信**时若 `count == 0`，直接返回，连 `V(s)` 都不做。若有人等待，依次执行 `count--`、`urgent_count++`、`V(s)`、`P(urgent)`。前两步把等待人数记清楚，后两步唤醒一个条件等待者并暂停自己。被唤醒者从 `P(s)` 返回便可继续，无须重做 `enter`。

![条件等待与唤醒的信号量实现](../assets/l19-condition-handoff.png)

图：左侧 `wait` 先登记等待再让出管程，右侧 `signal` 仅在有人等待时唤醒一人，随后自己在紧急队列上等待。

> [!warning] 易错点
> 若把 `wait` 中的 `count++` 移到开放入口以后，另一线程可能先进入、发现计数仍为 $0$ 而跳过发信。原线程随后才登记并阻塞在 `P(s)`，就错过了这次唤醒。按原顺序先登记，即使对方的 `V(s)` 赶在 `P(s)` 前面，底层信号量也会保留这次许可。这里已有等待者登记，和空条件队列上的 `signal` 不同。

### 一次完整的交接

取条件“缓冲区非空”，用 $(c,u)$ 表示它的 `count` 和管程的 `urgent_count`。初值为 $(0,0)$。如果生产者此时发信，两个计数不变，生产者也不会阻塞。若消费者先在空缓冲区等待，交接过程如下图所示。[^s1p56]

```mermaid
sequenceDiagram
    participant C as 消费者
    participant P as 生产者
    participant T as 入口新线程
    C->>C: 登记等待，开放入口，执行 P(s)
    P->>P: 进入，放入产品，登记紧急等待
    T->>T: 在 P(mutex) 处等待
    P->>C: V(s) 唤醒消费者
    P->>P: 在 P(urgent) 处等待
    C->>C: 取出产品，退出时扣减紧急计数
    C->>P: V(urgent) 恢复生产者
    P->>T: 退出时 V(mutex) 开放入口
```

1. 消费者执行 `wait`，计数从 $(0,0)$ 变成 $(1,0)$。紧急队列为空，它释放入口并在 `s` 上等待。
2. 生产者进入、放入产品并执行 `signal`。计数先变成 $(0,0)$，再变成 $(0,1)$。生产者唤醒消费者后等在 `urgent` 上，新线程仍进不来。
3. 消费者取走产品后执行 `leave`，先把计数改回 $(0,0)$，再唤醒生产者。生产者从 `P(urgent)` 返回，继续执行 `signal` 后面的语句，退出时才开放入口。两个计数都已由唤醒一方扣减，恢复的一方无需再减。

> [!question]- 自测：Java 缓冲区初始为空，两个下标都为 $99$。依次插入两件产品再取一件，最后三个整数各是多少，哪次操作会调用通知？
> `hi` 为 $1$，`lo` 为 $0$，`count` 为 $1$。两次写入依次使用下标 $99$ 和 $0$，取出使用下标 $99$。只有第一次插入使缓冲区从空变成非空，因此只有这次调用 `notify()`。

> [!question]- 自测：若把 Hoare 管程中无人等待时的发信改成无条件执行一次 `V(s)`，下一次条件仍不满足时会发生什么？
> 第一个等待者会错误通过 `P(s)`。先前多出的许可使它在让出执行权后仍能继续运行，既可能违反条件，也可能和刚从入口进入的线程同时访问共享数据。

> [!question]- 自测：消费者被唤醒时紧急队列中只有原发信者。若消费者转而等待另一条件，入口线程会先进入吗？
> 不会。消费者先增加新条件的等待计数，再把 `urgent_count` 从 $1$ 减到 $0$，执行 `V(urgent)` 恢复原发信者，最后在新条件上等待。整个过程没有执行 `V(mutex)`。

> [!info]- 来源
> - slides09.pdf：PDF p.50–56
> - L19.docx：DOCX body 109–159

[^s1p50]: slides09.pdf-PDF p.50
[^s1p51]: slides09.pdf-PDF p.51
[^s3b5]: L19.docx-DOCX body 109-134
[^s1p52]: slides09.pdf-PDF p.52
[^s1p53]: slides09.pdf-PDF p.53
[^s3b6]: L19.docx-DOCX body 135-159
[^s1p54]: slides09.pdf-PDF p.54
[^s1p55]: slides09.pdf-PDF p.55
[^s1p56]: slides09.pdf-PDF p.56

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：02 Mesa 通知与条件复查](02-mesa-notification.md) · [下一节：04 读写者管程](04-reader-writer-monitor.md)
