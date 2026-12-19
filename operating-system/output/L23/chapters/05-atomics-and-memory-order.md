---
schema_version: 1
type: "course-note"
title: "05 多核上的原子操作与访存顺序"
aliases: ["05 多核上的原子操作与访存顺序"]
course: "os"
lecture: "L23"
section: "section-5"
excerpt: "从丢失更新推导原子读改写，跟踪 CAS 重试与访存排序"
tags: ["操作系统"]
---

# 05 多核上的原子操作与访存顺序

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：04 信号的产生与递达](04-signals-and-delivery.md) · [下一节：06 自旋锁、信号量、读写锁与 RCU](06-spinlocks-semaphores-and-rcu.md)

> [!abstract] 本节要点
> - **原子性**保证一次更新对外不可分割，**有序性**约束其他核能按什么顺序观察不同位置的访问。
> - 两次自增若都从同一旧值开始计算，就会丢掉一次更新。要把读、加、写合成一次原子操作。
> - 用 RISC-V 的 LR/SC 实现 CAS 时，旧值不符就退出，条件存储失败则重新读取并比较。
> - Linux 的 `atomic_cmpxchg` 返回读到的旧值，只有它等于期望值时才写入新值。

## 访存顺序与数据发布

内核里两个 CPU 可以同时更新计数器，也可以一个填好数据、另一个收到通知后取走。前者要防止更新被覆盖，后者要保证看到通知时数据已经可用。保护一段代码可用[自旋锁、互斥体、信号量以及读写自旋锁和读写信号量](06-spinlocks-semaphores-and-rcu.md)，等待事件、读取一致快照或分阶段汇合则分别有[完成变量、顺序锁和线程屏障](07-completions-seqlocks-and-barriers.md)。[^s3p32]

**指令重排（instruction reordering）**允许在保持单线程可观察语义、遵守内存模型的前提下调整执行次序。编译器可以调换独立指令，支持多发射、乱序执行的 CPU 也可以在等待一次访存时先做别的工作，减少流水线停顿。[^s3p33][^s4b5]

- 若 $A=1$ 与 $B=2$ 互不依赖，中间也没有约束顺序的操作，先算哪一个都不影响本线程的最终结果。
- 若第二句改为 $B=A+1$，它就依赖第一句。编译器可以直接算出 $B=2$，却不能让这次计算用到 $A$ 的旧值。这样的依赖也不能替另一个核建立同步关系。

> [!example] 看到标志时能否取走数据？
> 假设 $A$ 和 $B$ 都是原子变量，初值均为 $0$，只有一个写者，且只发布一次。写者先写数据 $A=1$，再写就绪标志 $B=2$。读者先读 $B$，见到 $2$ 才读 $A$。
>
> 1. 若所有访问都只要求原子性（relaxed），在 ARM、RISC-V 等弱内存模型上，读者可能读到 $B=2$、$A=0$。两次写都完整，缺少的是跨地址的顺序保证。
> 2. 写者用**释放（release）**操作写 $B$，读者用**获取（acquire）**操作读 $B$。当读者读到这次发布的 $2$ 时，写者此前对 $A$ 的写入就排在读者随后对 $A$ 的读取之前，结果为 $1$。

**内存屏障（memory barrier）**按类型限制屏障两侧的访存重排。正确实现的锁也要在加锁和解锁处提供相应的顺序保证。只把锁字的修改做成原子操作，可能导致另一个核已经抢到锁，却还读到上次更新前的数据。**硬件事务内存（hardware transactional memory）**则允许硬件尝试把一组访存作为整体提交，遇到冲突可中止，冲突少时有机会提高并发度。[^s1p86]

## 自增与丢失更新

即使所有指令都按程序顺序执行，两个线程各做一次 `i++` 也可能只增加 $1$。把普通自增拆成读、局部加一、写回，令共享计数器 $i$ 初值为 $0$，沿时间向下读图。[^s4b5]

```mermaid
sequenceDiagram
    participant T1 as 线程甲
    participant M as 共享计数器
    participant T2 as 线程乙
    M-->>T1: 读到 0
    M-->>T2: 读到 0
    Note over T1: 局部加一得 1
    T1->>M: 写回 1
    Note over T2: 局部加一仍得 1
    T2->>M: 写回 1，覆盖甲的结果
```

乙最后写回的值由过期的 $0$ 算出，这就是**丢失更新（lost update）**。即使读和写各自原子，中间仍有空隙。把整个过程做成**原子读改写（atomic read-modify-write，RMW）**，两次更新对其他核就像依次瞬间发生，结果只能是 $0\to1\to2$。不可分割指对外效果，实现可以包含多条指令和失败重试。[^s3p34]

> [!warning] 易错点
> 图中是机器级交错示意。标准 C 中两个线程无同步地修改同一普通 `int` 会造成数据竞争，行为未定义，不能把图中结果当成语言的保证。C11 起可用 `_Atomic int` 和 `atomic_fetch_add`。Linux 内核另有自己的 `atomic_t` 接口。

争用锁字时，还要知道自己是否取得了锁。两种原子读改写对旧值的处理不同。[^s4b5]

| 操作 | 什么时候写 | 怎样判断抢到初值为 $0$ 的锁 |
| --- | --- | --- |
| **测试并置位（Test-and-Set）** | 取出旧值，无条件置 $1$ | 返回的旧值为 $0$ |
| **比较并交换（Compare-and-Swap，CAS）** | 仅当旧值等于期望值才写入指定新值 | 以 $0$ 为期望值、$1$ 为新值，比较成功即取得锁 |

x86 的 `lock xadd` 可做原子加并取回旧值，`lock cmpxchg` 可做 CAS。对常见的可缓存、位于单条缓存行内的操作数，处理器通常通过缓存一致性协议独占该行来保证原子性，特殊情形才可能锁总线。[^s1p87]

单个整数计数常可直接用原子操作，调用本身不需要睡眠。但竞争会造成缓存行在核间转移或反复重试，不能保证比互斥锁快 $10$ 到 $100$ 倍。若要同时改数组元素和长度，使读者总看到匹配的一对值，分别原子更新两个位置仍会留下中间状态。[^s3p35]

## RISC-V 的条件更新

怎样用一对访存指令实现“值仍符合预期才写入”？RISC-V **A 扩展（Atomic Instructions）**提供两类原语，可用于实现无锁算法、互斥锁和信号量。[^s3p36]

- **原子内存操作（Atomic Memory Operation，AMO）**用一条指令读出旧值并写回结果。例如 `amoadd.w` 写回和，`amoswap.w` 写回给定的新值，两者都把原值交给目的寄存器。
- **保留加载与条件存储（Load-Reserved / Store-Conditional，LR/SC）**把计算留给软件。LR 读一个值并对覆盖该值的地址范围建立保留，其他核仍能写入。若两步之间观察到别的核写了保留范围，SC 就必须失败。每次 SC 无论成败都清除本核的保留。

### 同一段 CAS 的三条路径

设 `a0` 起初指向按 $4$ 字节对齐的字，`a1` 是期望旧值 $5$，`a2` 是新值 $8$。图中的 `t0` 先装 `lr.w` 读出的值，执行 `sc.w` 后改装存储状态。看红色回边时先辨明是哪条分支。[^s3p37]

![用 RISC-V 保留加载和条件存储实现 CAS](../assets/l23-riscv-cas.png)

图：比较发现旧值与期望值不符时，代码跳到 `fail` 返回失败，只有 `sc.w` 存储失败时才沿红箭头回到 `cas` 重新加载。

1. **比较失败**。若内存为 $6$，`lr.w` 得到 $6$，`bne` 发现 $6\ne5$，跳到 `fail`。执行 `li a0, 1`、`ret`，返回 $1$，没有执行存储。
2. **存储失败**。若 `lr.w` 读到 $5$，`bne` 不跳。此时另一核写入 $6$，使保留失效。`sc.w` 不写入 $8$，只把非零状态放进 `t0`。`bnez` 跳回 `cas`，重新执行 `lr.w`。若这次读到 $6$，才由比较失败路径返回 $1$。SC 也可能偶发失败，重读仍为 $5$ 就可再次尝试。
3. **存储成功**。若 `lr.w` 读到 $5$，`bne` 不跳，`sc.w` 成功写入 $8$ 并将 `t0` 置 $0$，`bnez` 不跳。执行 `li a0, 0`、`ret`，返回 $0$。

> [!note] 补充解释
> 按 [RISC-V A 扩展规范](https://docs.riscv.org/reference/isa/v20260120/unpriv/a-st-ext.html)，图中 `lr.w` 和 `sc.w` 均未设置额外的访存排序位。RV64 上 `lr.w` 会把 $32$ 位旧值符号扩展到 $64$ 位，`bne` 比较前应让 `a1` 的期望值也采用相同表示。同一地址域内，`aq` 防止后续访问被观察为提前，`rl` 防止此前访问被观察为推迟。AMO 同时置两位可提供顺序一致语义。LR/SC 通常在 LR 上加 `.aq`、在 SC 上加 `.rl` 来取得相应的获取、释放语义。跨普通内存与 I/O 域排序还需合适的 `FENCE`。
>
> 另有 [Zacas 扩展](https://docs.riscv.org/reference/isa/v20260120/unpriv/zacas.html)提供直接执行 CAS 的 `amocas.w` 等指令，返回内存旧值。不能仅凭处理器支持 A 扩展就假定它支持 Zacas。

## Linux 原子计数器

内核把不同体系结构的指令封装为统一接口。例如 `atomic_t num;` 定义计数器，使用前用 `atomic_set(&num, 0)` 赋初值。对于上例，`atomic_cmpxchg(&num, 5, 8)` 若返回 $5$，就已写入 $8$。若返回 $6$，比较失败，本次没有写入。图中的函数则分别返回 $0$ 和 $1$。[^s1p88]

### 引用计数与返回值

> [!info] 依据讲义整理
> 每多一个使用者，资源引用计数加一。释放引用时需要知道**本次减法是否使计数归零**。若先减再读，两个释放者可能先后把 $2$ 减到 $1$ 和 $0$，随后都读到 $0$。把减法和判零合在一次操作里，只有第二个释放者会得到真。[^s3p38][^s3p39]

下表用 `v` 表示指向 `atomic_t` 的指针，`i` 为整数参数。

| 接口 | 对计数器的操作 | 返回结果 |
| --- | --- | --- |
| `atomic_read(v)`、`atomic_set(v, i)` | 读取、赋值 | 前者返回读数，后者无返回值 |
| `atomic_add(i, v)`、`atomic_sub(i, v)` | 加、减指定整数 | 无 |
| `atomic_inc(v)`、`atomic_dec(v)` | 加一、减一 | 无 |
| `atomic_add_return(i, v)` | 加指定整数 | 加完后的新值 |
| `atomic_sub_and_test(i, v)`、`atomic_dec_and_test(v)` | 减指定整数、减一 | 减完恰为零时为真 |

```c
atomic_t v = ATOMIC_INIT(0);
atomic_set(&v, 4);
atomic_add(2, &v);
atomic_inc(&v);
printk("%d\n", atomic_read(&v));
```

没有其他写者时，初值 $0$ 被覆盖为 $4$，再加 $2$ 得 $6$，自增后打印 $7$。声明初始化用大写宏 `ATOMIC_INIT(0)`，并保留等号。[^s3p39]

> [!note] 补充解释
> [Linux 原子类型文档](https://docs.kernel.org/core-api/wrappers/atomic_t.html)建议管理对象生存期时考虑专用的 `refcount_t`。普通 `atomic_read`、`atomic_set` 和无返回值的 `atomic_inc` 等默认不承诺对其他地址排序。无后缀的 `atomic_add_return` 提供完整排序，`atomic_cmpxchg` 成功时提供完整排序，失败时没有这一保证。

### x86 内联汇编的约束

要读懂计数器为什么能在多核上安全相加，可以从一次调用追到架构实现。以下四次调用在没有并发写者时使计数依次变为 $0\to1\to2\to1\to0$。[^s3p40]

```c
atomic_t my_counter = ATOMIC_INIT(0);
atomic_add(1, &my_counter);
atomic_inc(&my_counter);
atomic_sub(1, &my_counter);
atomic_dec(&my_counter);
```

下面是旧版 x86 实现的教学片段。类型定义见 `include/linux/types.h`，架构相关实现见 `arch/x86/include/asm/atomic.h`，具体名称和约束随版本而变。[^s3p40][^s4b6]

```c
typedef struct { int counter; } atomic_t;

static inline void atomic_add(int i, atomic_t *v)
{
    asm volatile(LOCK_PREFIX "addl %1,%0"
                 : "+m" (v->counter)
                 : "ir" (i));
}
```

- `%0` 对应 `"+m"`，表示读写同一个内存操作数 `v->counter`。`%1` 对应 `"ir"`，允许把加数放在立即数或寄存器中。`addl` 把源操作数加到 $32$ 位目的操作数上，多核场景由 `LOCK_PREFIX` 加上 `lock` 前缀保证原子性。
- 有的类型示例把字段写成 `volatile int counter`。字段上的 `volatile` 不能把普通自增变成原子操作。`asm volatile` 则告诉编译器这段汇编有副作用，不能仅因结果看似无用就删掉它。
- 有的版本在输入约束后另列 `: "memory"`，声明汇编还可能访问未列出的内存，限制编译器跨过它重排访存。这个声明本身不会发出 CPU 屏障指令，也不要求把缓存写回主存。[^s4b6]

> [!question]- 自测：两线程各执行一次 `atomic_read`，再用 `atomic_set` 写回读数加一。初值为 $9$，最终能否为 $10$？
> 能。两线程可先后读到 $9$，再各写一次 $10$。改成各执行一次 `atomic_inc`，无其他写者时才保证得到 $11$。

> [!question]- 自测：写者用 release 发布标志，读者用 relaxed 读到该标志。能否仅凭这一点断言数据已可见？
> 不能。读者没有执行获取操作。即使看见了新标志，随后读取数据时仍可能得到旧值。

> [!question]- 自测：期望值为 $0$，新值为 $1$。另一核在 LR 和 SC 之间向目标字又写了一次 $0$，这次 SC 能成功吗？函数一定返回失败吗？
> 若该写入落在 LR 和 SC 之间并被当前核观察到，保留失效，SC 必须失败，即使数值没变。函数会重新加载，若仍读到 $0$ 且下一次 SC 成功，就返回成功。

> [!info]- 来源
> - slides12.pdf：PDF p.32–40
> - slides09.pdf：PDF p.86–90
> - L23.docx：DOCX body 97–140

[^s3p32]: slides12.pdf-PDF p.32
[^s3p33]: slides12.pdf-PDF p.33
[^s4b5]: L23.docx-DOCX body 97-118
[^s1p86]: slides09.pdf-PDF p.86
[^s3p34]: slides12.pdf-PDF p.34
[^s1p87]: slides09.pdf-PDF p.87
[^s3p35]: slides12.pdf-PDF p.35
[^s3p36]: slides12.pdf-PDF p.36
[^s3p37]: slides12.pdf-PDF p.37
[^s1p88]: slides09.pdf-PDF p.88
[^s3p38]: slides12.pdf-PDF p.38
[^s3p39]: slides12.pdf-PDF p.39
[^s3p40]: slides12.pdf-PDF p.40
[^s4b6]: L23.docx-DOCX body 119-140

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：04 信号的产生与递达](04-signals-and-delivery.md) · [下一节：06 自旋锁、信号量、读写锁与 RCU](06-spinlocks-semaphores-and-rcu.md)
