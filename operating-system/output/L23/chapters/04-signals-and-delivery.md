---
schema_version: 1
type: "course-note"
title: "04 信号的产生与递达"
aliases: ["04 信号的产生与递达"]
course: "os"
lecture: "L23"
section: "section-4"
excerpt: "区分未决与递达，跟踪五次闹钟通知"
tags: ["操作系统"]
---

# 04 信号的产生与递达

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：03 管道与 Shell 流水线](03-pipes-and-shell-pipelines.md) · [下一节：05 多核上的原子操作与访存顺序](05-atomics-and-memory-order.md)

> [!abstract] 本节要点
> - 信号用编号通知事件，发送进程通过内核通知目标，内核也能自行产生信号。
> - 等待递达的信号处于未决状态，屏蔽会推迟递达，同一未决集里的同号标准信号会合并。
> - 进程可选择默认动作、忽略或捕获。SIGKILL 和 SIGSTOP 无法捕获、忽略或屏蔽。
> - 内核在返回用户态前检查信号，自定义处理函数在用户态执行。
> - `alarm(1)` 只设一次闹钟。要连续响五次，前四次响后都要重新设置。

## 事件通知与信号处置

进程 $A$ 想让进程 $B$ 重新加载配置。配置已经在文件里，$A$ 只需告诉 $B$ “有变化”。**信号**（signal）用一个编号表示这类事件。$A$ 不能直接跳进 $B$ 的地址空间执行代码，可以按双方的约定调用 `kill(pid_B, SIGUSR1)`。内核检查权限，向 $B$ 发送通知，$B$ 可以在原来的执行流中途转去处理它。这就是在软件层面模拟中断。[^s3p21][^s4b4]

信号既能来自进程，也能来自内核。[^s3p22]

- **进程请求**。有权限的进程可用 `kill` 向另一进程或进程组发信号，也能给自己发信号。某些 UNIX 系统还提供 `sigsend`。
- **指令异常**。执行非法指令可触发 `SIGILL`，整数除零或启用了相应陷阱的浮点溢出可触发 `SIGFPE`。这类事件与当前指令同步。
- **终端作业控制**。通常按 Ctrl+C 会向前台进程组发 `SIGINT`。后台进程组读控制终端可能收到 `SIGTTIN`。
- **异步通知**。进程可以请求在设备就绪时收到 `SIGIO`，也可以设置闹钟，到期收到 `SIGALRM`。

每种信号有一项**处置方式**（disposition）。保留 `SIG_DFL` 就执行该信号的默认动作，设为 `SIG_IGN` 就忽略它，指定**信号处理函数**（signal handler）就能捕获它。上例中，$B$ 得事先安排好如何响应 `SIGUSR1`，否则默认动作会终止 $B$。只有 `SIGKILL` 和 `SIGSTOP` 既不能捕获或忽略，也不能屏蔽。[^s3p23]

## 从未决到递达

`kill` 成功返回，$B$ 可能还没获得 CPU。要判断它何时响应，先分清内核记录了什么，再看哪些信号现在可以处理。

> [!info] 拓展内容
> 用进程控制块、异常返回和闹钟程序追踪一次信号通知。[^s4b4]

进程控制块（PCB）关联两类信息。每次登记未决信号都涉及图中的 `SIG` 记录，安装处理函数则修改 `action0` 至 `action29` 所示的处置表。图中槽位只作示意。[^s3p24]

![进程的挂起信号与处理动作](../assets/l23-pending-signals.png)

图：从 PCB 出发，向右看有哪些信号等待递达，向下看每种信号对应的处理动作。

1. **产生**（generation）。事件触发信号。以要捕获的信号为例，内核将它记入未决集。
2. **未决**（pending）。信号已经产生，尚未递达。线程的信号掩码列出正在**屏蔽**（block）的信号，它们暂时不能递达给该线程。
3. **递达**（delivery）。系统调用、中断或异常进入内核后，在即将返回用户态时，内核检查有没有未决且未被屏蔽的信号。线程被重新调度、即将恢复用户态执行时也会检查。选中后，内核移除这一次未决记录，按处置方式安排响应。[^s3p23][^s3p26]
4. **处理**。若选择捕获，内核保存被打断的执行现场，安排线程回到用户态先执行处理函数。函数正常返回后，恢复原现场。按默认的 `sigaction` 设置，处理期间会临时屏蔽同号信号，处理完仍保留已安装的函数。

> [!note] 补充解释
> Linux 中处置方式由整个进程共享，掩码则是每个线程各有一份。发给进程的信号可以交给任一未屏蔽它的线程，指令异常引起的信号指向触发异常的线程。参见 [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html)。

> [!example] 屏蔽期间连发三次
> 单线程进程 $B$ 已安装处理函数并屏蔽 `SIGUSR1`。$A$ 连发三次，第一次把该信号标为未决，后两次到来时该标记仍在。标准信号在同一未决集中不重复排队，解除屏蔽后只调用一次处理函数。若改在未屏蔽时将处置方式设为 `SIG_IGN`，这三次通知就被丢弃，事后安装处理函数也不会补发。要逐条保留事件，可用[消息队列](01-ipc-and-message-queues.md)。

### 一条除法指令的去向

以 x86 整数除法指令的除数为零、线程未屏蔽 `SIGFPE` 为例。硬件异常使 CPU 陷入内核，异常处理程序识别原因并产生信号，接下来走信号递达路径。[^s3p25]

```mermaid
flowchart TD
  A["用户态执行整数除法，除数为零"] --> B["陷入内核，识别除法异常"]
  B --> C["为当前线程登记 SIGFPE"]
  C --> D["返回用户态前检查未决信号和处置方式"]
  D -->|默认| E["终止进程并尝试转储"]
  D -->|捕获| F["内核保存现场并设置信号栈帧"]
  F --> G["用户态运行处理函数"]
  G -->|正常返回| H["经 rt_sigreturn 恢复现场"]
```

> [!warning] 易错点
> 处理函数返回时，保存的指令地址可能仍指向那条除法指令。若除数也没变，再执行就可能再次陷入内核。忽略这种硬件异常引起的 `SIGFPE` 会导致未定义行为。也不能从 C 表达式中的整数除零推断程序一定会收到信号。见 [sigaction(2)](https://man7.org/linux/man-pages/man2/sigaction.2.html)。

### 五声 BEEP 和一声 BOOM

教学程序用 `signal(SIGALRM, handler)` 安装处理函数，调用 `alarm(1)` 后进入 `while (1)` 空循环。假定处理函数持续有效，`SIGALRM` 未被屏蔽、没有遗留通知且只来自这只闹钟。[^s3p27]

1. 计数器 `beeps` 初值为 $0$。约一秒后，第一次处理先输出 `BEEP`，再判断 `++beeps < 5`。此时 $1<5$，重新设一秒闹钟，返回空循环。
2. 第二至第四次分别把计数增加到 $2,3,4$，每次都输出 `BEEP` 并重设闹钟。
3. 第五次仍先输出 `BEEP`，然后 $5<5$ 为假，立即输出 `BOOM!` 并退出。两行发生在同一次处理里。

[alarm(2)](https://man7.org/linux/man-pages/man2/alarm.2.html) 设置的是一次性闹钟，新设置会覆盖旧设置，`alarm(0)` 取消尚未到期的闹钟。重设计时从调用时算起，加上调度和递达延迟，五次响完可能超过五秒。

> [!warning] 易错点
> 空循环会占用 CPU。直接改成“检查标志，再调用 `pause()`”又可能丢掉唤醒。若唯一一次闹钟在检查后、入睡前响了，处理函数返回后主程序仍会睡下去。
>
> `safe_printf` 是示例里的辅助函数，安全性取决于实现。若主程序刚更新了一半输出缓冲区，处理函数又调用 `printf`，就可能读到不一致的状态。`exit` 也可能刷新缓冲区，二者都没有[异步信号安全保证](https://man7.org/linux/man-pages/man7/signal-safety.7.html)。

下面的单线程 POSIX C 程序保留相同的输出顺序。用 `sigaction` 明确安装处理函数，函数只给 `volatile sig_atomic_t` 标志赋值。主程序在屏蔽期间清标志、设闹钟和检查标志，`sigsuspend` 把临时解除屏蔽和等待合为一个原子操作。即使闹钟先响，信号也会留在未决集中。处理函数返回后原掩码自动恢复，主程序再做输出和计数。

```c
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <unistd.h>

static volatile sig_atomic_t rang;
static void handler(int sig) {
    (void)sig;
    rang = 1;
}

int main(void) {
    sigset_t block, waitmask;
    struct sigaction sa = { .sa_handler = handler };
    sigemptyset(&sa.sa_mask);
    sigemptyset(&block);
    sigaddset(&block, SIGALRM);
    if (sigprocmask(SIG_BLOCK, &block, &waitmask) == -1)
        return 1;
    sigdelset(&waitmask, SIGALRM);
    if (sigaction(SIGALRM, &sa, NULL) == -1)
        return 1;

    for (int i = 0; i < 5; ++i) {
        rang = 0;
        alarm(1);
        while (!rang) {
            if (sigsuspend(&waitmask) == -1 && errno != EINTR)
                return 1;
        }
        puts("BEEP");
        fflush(stdout);
    }
    puts("BOOM!");
    return 0;
}
```

## Linux x86 信号速查

排查“进程为什么停了”时，先用编号找事件，再看程序是否更改过默认动作。下表按现代 Linux x86 的 [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html) 整理。表中的“转储”指终止并尝试生成核心转储（core dump），能否留下文件还取决于系统配置。[^s3p28][^s4b5]

| 编号 | 名称 | 默认动作 | 典型事件 |
|---:|---|---|---|
| 1 | SIGHUP | 终止 | 控制终端挂断 |
| 2 | SIGINT | 终止 | 终端中断，通常为 Ctrl+C |
| 3 | SIGQUIT | 转储 | 终端退出请求 |
| 4 | SIGILL | 转储 | 非法指令 |
| 5 | SIGTRAP | 转储 | 跟踪或断点陷阱 |
| 6 | SIGABRT | 转储 | 调用 `abort()` |
| 7 | SIGBUS | 转储 | 总线错误，如某些非法内存访问 |
| 8 | SIGFPE | 转储 | 算术异常，包括整数除零 |
| 9 | SIGKILL | 终止 | 强制终止 |
| 10 | SIGUSR1 | 终止 | 应用自定义事件 1 |
| 11 | SIGSEGV | 转储 | 无效内存引用 |
| 12 | SIGUSR2 | 终止 | 应用自定义事件 2 |
| 13 | SIGPIPE | 终止 | [向无读端的管道写入](03-pipes-and-shell-pipelines.md) |
| 14 | SIGALRM | 终止 | `alarm()` 设置的闹钟到期 |
| 15 | SIGTERM | 终止 | 请求程序终止 |
| 16 | SIGSTKFLT | 终止 | 协处理器栈故障，已不用 |
| 17 | SIGCHLD | 忽略 | 子进程停止、继续或终止 |
| 18 | SIGCONT | 继续 | 让停止的进程继续执行 |
| 19 | SIGSTOP | 停止 | 强制停止 |
| 20 | SIGTSTP | 停止 | 终端挂起请求，通常为 Ctrl+Z |
| 21 | SIGTTIN | 停止 | 后台进程组读控制终端 |
| 22 | SIGTTOU | 停止 | 后台进程组写控制终端且启用 `TOSTOP` |
| 23 | SIGURG | 忽略 | 套接字有紧急情况 |
| 24 | SIGXCPU | 转储 | 超出 CPU 时间软限制 |
| 25 | SIGXFSZ | 转储 | 超出文件大小限制 |
| 26 | SIGVTALRM | 终止 | 虚拟计时器到期，计用户态 CPU 时间 |
| 27 | SIGPROF | 终止 | 性能分析计时器到期，计用户态和内核态 CPU 时间 |
| 28 | SIGWINCH | 忽略 | 终端窗口尺寸改变 |
| 29 | SIGIO | 终止 | 已启用通知的文件描述符可以进行 I/O |
| 30 | SIGPWR | 终止 | 电源故障 |

**停止**的进程仍存在，可用 `SIGCONT` 让它继续执行。**终止**的进程不能这样恢复。第 $8$ 号拼作 `SIGFPE`，其范围也包括整数运算。表仅列前 $30$ 个编号，x86 还有第 $31$ 号 `SIGSYS` 和实时信号。不同体系结构的编号可能不同，代码中用符号名。

## 从 glibc 到内核

> [!info] 依据讲义整理
> 回到使用 `signal()` 的教学程序，按安装、计时和递达三个阶段追踪。上面的可运行版本直接调用 `sigaction()` 安装处理函数。以下函数名与源码路径对应讲义采用的 glibc 和 Linux 示例，版本、体系结构和兼容模式都会影响具体路径。

1. **安装处理函数**。用户态的 `signal` 是 `__bsd_signal` 的别名（`glibc/sysdeps/posix/signal.c`）。它调用 `__sigaction`（`glibc/nptl/sigaction.c`），后者再调用 `__libc_sigaction`（`glibc/sysdeps/unix/sysv/linux/sigaction.c`），通过 `rt_sigaction` 系统调用进入内核，由 `do_sigaction` 修改处置表（`linux/kernel/signal.c`）。此时还没启动计时。[^s3p29]
2. **设置闹钟并产生信号**。示例中的 `alarm`（`glibc/sysdeps/posix/alarm.c`）走 `setitimer` 系统调用的兼容路径（`linux/kernel/compat.c`），进入 `do_setitimer`。设置完即可返回。到期后，内核回调 `it_real_fn`（与 `do_setitimer` 同在 `linux/kernel/time/itimer.c`），再经 `kill_pid_info` 等函数到 `__send_signal`（`linux/kernel/signal.c`），产生 `SIGALRM`。[^s3p30]
3. **返回用户态并执行处理函数**。在 x86 系统调用返回路径上，`prepare_exit_to_usermode`、`exit_to_usermode_loop` 检查待办工作（`linux/arch/x86/entry/common.c`），`do_signal`、`handle_signal` 安排递达和栈帧（`linux/arch/x86/kernel/signal.c`）。内核按返回路径选用 `iret`、`sysexit` 或 `sysret` 回到用户态。处理函数正常返回后，用户态的信号跳板代码发起 `rt_sigreturn` 系统调用。内核依据栈帧恢复寄存器、程序计数器和信号掩码，再回到原执行流。[^s3p31]

> [!question]- 自测：两个线程中只有甲屏蔽了 SIGUSR1。向进程发送一次，甲解除屏蔽后还会再处理一次吗？
> 若乙已处理这次通知，甲就不会再处理。进程定向信号可交给未屏蔽它的乙，递达时对应记录已被移除。

> [!question]- 自测：保留教学程序第一次 alarm(1)，删去处理函数里的 alarm(1)，循环还在运行，能看到几行 BEEP？
> 只有一行 `BEEP`。第一次处理后计数为 $1$，闹钟已到期，空循环不会启动下一次计时，也就不会输出 `BOOM!`。

> [!question]- 自测：终端按 Ctrl+Z 后，作业停止。另一个作业收到 SIGKILL 后终止。分别发 SIGCONT 能恢复哪个？
> 只能恢复因 `SIGTSTP` 停止的第一个作业。第二个作业已经终止，无法继续原来的执行。

> [!info]- 来源
> - slides12.pdf：PDF p.21–31
> - L23.docx：DOCX body 78–118

[^s3p21]: slides12.pdf-PDF p.21
[^s4b4]: L23.docx-DOCX body 78-96
[^s3p22]: slides12.pdf-PDF p.22
[^s3p23]: slides12.pdf-PDF p.23
[^s3p24]: slides12.pdf-PDF p.24
[^s3p26]: slides12.pdf-PDF p.26
[^s3p25]: slides12.pdf-PDF p.25
[^s3p27]: slides12.pdf-PDF p.27
[^s3p28]: slides12.pdf-PDF p.28
[^s4b5]: L23.docx-DOCX body 97-118
[^s3p29]: slides12.pdf-PDF p.29
[^s3p30]: slides12.pdf-PDF p.30
[^s3p31]: slides12.pdf-PDF p.31

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：03 管道与 Shell 流水线](03-pipes-and-shell-pipelines.md) · [下一节：05 多核上的原子操作与访存顺序](05-atomics-and-memory-order.md)
