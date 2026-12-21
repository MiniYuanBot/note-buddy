---
schema_version: 1
type: "course-note"
title: "01 并行计算与 Flynn 分类"
aliases: ["01 并行计算与 Flynn 分类"]
course: "coa"
lecture: "L09"
section: "section-1"
excerpt: "串行到并行、Flynn 四类与 SISD 判定"
tags: ["计算机组织与体系结构"]
---

# 01 并行计算与 Flynn 分类

[本讲目录](../index.md) · [课程目录](../../index.md) · [下一节：02 GPU 的 SIMT 执行模型](02-gpu-simt-execution-model.md)

> [!abstract] 本节要点
> - 流水线、超标量、VLIW 挖掘的是单处理器内部的**指令级并行**（ILP）；本讲转向更高层次的**数据级并行**（DLP）和多处理器。
> - 串行计算：单个 CPU 顺序执行一条指令流，从外部看任一时刻只有一条指令在执行。并行计算：程序拆成可并发求解的若干部分，各部分的指令流同时在不同计算资源上执行。
> - Flynn 分类（1966）按“指令流单/多”和“数据流单/多”两个独立维度，把计算机分为 SISD、SIMD、MISD、MIMD 四类。
> - 判断类别要看系统层面的指令流条数：超标量、乱序（Scoreboard、Tomasulo）机器虽然内部并行，但只执行一条串行指令流，属于 SISD。
> - SIMD 用一条指令处理多个数据，适合矩阵运算这类高度规则的问题（如 AVX-512 一次处理 $512/64=8$ 个 64 位数据）；MIMD 中每个处理器独立执行自己的指令流，是当今超算最常见的形态，也是本讲后续内存问题的背景。

## 串行计算与并行计算（Serial vs. Parallel Computation）

前几讲的流水线（pipeline）、超标量（superscalar）、VLIW 和动态调度（L03–L05）都在一个处理器内部，让同一条指令流里的多条指令重叠执行，属于**指令级并行**（Instruction-Level Parallelism, ILP）。单个处理器能挖掘的 ILP 有限，于是本讲从更高的层次考虑并行：让多份数据、多个处理器同时工作，即**数据级并行**（Data-Level Parallelism, DLP）。[^s2p2] 要理解“并行”指什么，先明确它的对立面：传统的串行计算。

人写程序的思路基本是线性的：按逻辑一步一步写，很少能同时写出许多并发执行而又保证正确的片段。传统软件因此都按串行计算来编写，前几讲设计的单核 CPU 本质上也是串行的。

**串行计算**（serial computation）由四个特征刻画：[^s2p3]

1. **单个处理器**：只有一个中央处理器（CPU）。
2. **程序拆成指令序列**：一个程序被分解为一串离散的指令。
3. **逐条执行**：指令一条接一条地执行。
4. **任一时刻只有一条指令**：从程序（外部）的视角看，任何时刻只有一条指令在执行。[^s2p6]

第 4 条是“从外部看”的结论。CPU 内部可以用流水线让多条指令重叠，但程序看到的仍是一条按顺序推进的指令流。

**并行计算**（parallel computing）最简单的定义是：同时使用多个计算资源来求解一个计算问题。[^s2p7] 它同样可以分四步理解：[^s2p8]

1. **多个计算资源**：使用多个计算资源，例如两个或更多 CPU，每个处理器有自己独占的资源，能独立执行任务。
2. **程序拆成可并发的部分**：程序被分解为若干个可以并发求解的离散部分（子程序）。理想情况下各部分之间没有依赖（dependency），可以各自独立完成。
3. **各部分再拆成指令序列**：每个部分再分解为一串指令。
4. **同时执行**：来自不同部分的指令在不同的计算资源上同时执行。[^s2p10]

```mermaid
flowchart LR
  P[程序 Program] --> S1[子程序 1]
  P --> S2[子程序 2]
  S1 --> I1[指令序列 1]
  S2 --> I2[指令序列 2]
  I1 --> C1[CPU 1]
  I2 --> C2[CPU 2]
```

这里的并行和超标量不在一个层次。超标量在某种意义上也算并行，但它发生在单个处理器内部；本讲的并行指两个或更多处理器各自执行一条指令流。

> [!warning] 易错点
> “串行”说的是程序可见的执行模型，与内部有没有流水线无关。流水线 CPU 在同一周期内有多条指令处于不同阶段，但它执行的仍是一条串行指令流，所以属于串行计算。

## Flynn 分类（Flynn's Taxonomy）

并行计算机的种类很多，需要一个统一的框架来归类。最广泛使用的是 1966 年 Flynn 提出的分类法。

**Flynn 分类**（Flynn's Taxonomy）沿两个相互独立的维度对计算机分类：[^s2p11]

- **指令流**（Instruction）：系统同时执行单条（Single Instruction, SI）还是多条（Multiple Instruction, MI）指令流；
- **数据流**（Data）：每条指令一次处理单个（Single Data, SD）还是多个（Multiple Data, MD）数据。

两个维度两两组合，得到四类：[^s2p12]

| | 单数据流（SD） | 多数据流（MD） |
| --- | --- | --- |
| **单指令流（SI）** | SISD | SIMD |
| **多指令流（MI）** | MISD | MIMD |

![Flynn 分类四象限](../assets/l09-flynn-taxonomy.png)

图：按指令流和数据流各为单或多划分出 SISD、SIMD、MISD、MIMD 四类，注意横轴是指令、纵轴是数据。四个象限依次是 SISD（左下）、MISD（右下）、SIMD（左上）、MIMD（右上）。

![指令流与数据流示意](../assets/l09-flynn.svg)

图：指令流与数据流示意

> [!info] 可视化资源
> [Wikipedia：Flynn 分类（Flynn's taxonomy）](https://en.wikipedia.org/wiki/Flynn%27s_taxonomy)：对照四张示意图，看指令池与数据池分别连到几个处理单元，体会“指令流 × 数据流”两个独立维度如何划出 SISD/SIMD/MISD/MIMD。

## SISD 与 MISD

### SISD：传统串行计算机

**单指令流单数据流**（Single Instruction stream, Single Data stream, SISD）每次执行一条指令，这条指令只处理一个数据。它就是传统的非并行（串行）计算机，也最符合人对计算的直觉。[^s2p13]

典型实例：

- **UNIVAC1**：最早期的计算机之一；
- **IBM 360**（采用 Tomasulo 算法）；
- **CDC 7600**（采用 Scoreboard）。

Tomasulo 和 Scoreboard 见 L05 动态调度。

一个自然的疑问是：Tomasulo、Scoreboard 机器允许多条指令同时执行，再加上多发射，甚至可以同时处理几十条指令，为什么不算 MIMD？关键在于观察的层次：

- **微架构视角**：内部允许多条指令同时发射、执行，看起来像 MIMD；
- **系统视角**：机器执行的始终是一条串行指令流，所以属于 SISD。

> [!tip] 课堂强调
> 超标量、乱序这类机器在两种视角下归类不同，容易混淆。考试不会逼大家在这一点上做选择；如果被问到它是 SISD 还是 MIMD，最好回答 **SISD**，因为 Flynn 分类是从系统角度看的。[^s3b1]

### MISD：多指令流处理同一数据

**多指令流单数据流**（Multiple Instruction stream, Single Data stream, MISD）指多条指令同时处理同一个数据。这类并行计算机极少有实际实例，典型的例子是卡内基梅隆大学（Carnegie-Mellon）1971 年的实验性计算机 **C.mmp**。[^s2p14]

MISD 少见，但并非没有用处。典型场景是航空航天中的**冗余计算**：

1. 宇宙射线等因素可能让不可靠的硬件算出错误结果，单次计算不一定可信；
2. 于是让多组硬件同时对同一个数据进行计算。它们运行的可以是同一种算法，也可以是不同算法，但完成的功能相同；
3. 最后通过**投票**决定最终结果。

这正是“多条指令流、单个数据”的结构。

## SIMD 与指令集扩展

### 定义与适用问题

**单指令流多数据流**（Single Instruction stream, Multiple Data stream, SIMD）用一条指令同时处理多个数据。它最适合用于以**高度规则性**为特征的专门问题。[^s2p15]

最常见的例子是矩阵运算。两个矩阵相乘时，一行乘一列的过程中，这一行所有元素做的都是同一种运算（都是乘法，再都是加法），而且元素之间没有依赖关系。因此可以把这些元素打包进一条“长”指令，这条指令只做乘法（或只做加法），一次完成所有元素的计算。

### 典型实例

SIMD 的典型实例有三类：[^s2p15]

- **Cray X-MP**：早期的向量超级计算机；
- **现代 CPU**：服务器端和移动端处理器都带 SIMD 单元；
- **GPU**：其设计初衷就是加速这类规则运算。GPU 只能近似看成 SIMD，严格说它是 SIMT（Single Instruction, Multiple Threads）。

现代 CPU 的 SIMD 能力以**指令集扩展**的形式提供：

- **AVX-512**（Intel 服务器 CPU）：把 512 位数据打包在一起同时计算。常见数据宽度是 64 位，所以一条指令可同时处理
  $$
  \frac{512\ \text{bit}}{64\ \text{bit}} = 8
  $$
  个 64 位数据，理论上比普通的逐个运算快 8 倍。[^s3b2]
- **NEON**（ARM 移动端 CPU）：ARM 的 SIMD 指令扩展，以协处理单元的形式提供，作用相同，用同一个操作并行计算多组不同的数据。

> [!example] 例：AVX-512 的理论加速比
> 对两个长度为 $N$ 的 64 位数组逐元素相加，比较标量代码和 AVX-512 代码各需要多少条加法指令。
>
> 1. 标量代码：每条加法指令处理 1 个元素，共需 $N$ 条。
> 2. AVX-512：一个 512 位寄存器装 $512/64=8$ 个元素，一条向量加法指令处理 8 个元素，共需 $N/8$ 条（设 $N$ 为 8 的倍数）。
> 3. 指令数之比为 $8:1$，即“理论上快 8 倍”。理论值的前提是运算规则、元素之间无依赖，并且数据供给跟得上。

### SIMD 与 SIMT 的区别

传统 CPU 里叫 SIMD，GPU 里叫 SIMT，T 表示线程（thread）：

- **SIMD**：把多个数据打包进**一条指令**的宽寄存器里；
- **SIMT**：每组数据各自对应一个线程，有独立的寄存器和缓存来存放相关数据，可以近似看成独立性更强的执行单元。

SIMT 的执行模型、warp 和 GPU 的存储层次见[GPU 的 SIMT 执行模型](02-gpu-simt-execution-model.md)。

## MIMD

**多指令流多数据流**（Multiple Instruction stream, Multiple Data stream, MIMD）中，每个处理器独立执行自己的指令流、处理自己的数据。MIMD 是当前最常见的并行计算机类型，大多数现代超级计算机都属于这一类。[^s2p16]

典型实例都是著名的超级计算机或服务器处理器：

- **IBM Power**；
- **LBNL Cori**（美国劳伦斯伯克利国家实验室）；
- **Nurion**（韩国）。

超算是最典型的 MIMD：它集成大量 CPU 和节点，每个 CPU 各自执行自己的指令流，由此获得很高的并行度。

本讲聚焦 MIMD，但不讨论 MIMD 处理器本身怎么设计，而是研究：多个处理器共享内存、各自持有缓存时，内存和缓存会出什么问题。为什么需要 MIMD（单核频率与功耗遇到瓶颈）以及多处理器的内存组织方式，见[多处理器与共享内存挑战](03-multiprocessor-shared-memory-challenges.md)。[^s3b5]

四类的对比如下：

| 类别 | 指令流 | 数据流 | 一句话特征 | 典型实例 |
| --- | --- | --- | --- | --- |
| SISD | 单 | 单 | 传统串行机 | UNIVAC1、IBM 360（Tomasulo）、CDC 7600（Scoreboard） |
| MISD | 多 | 单 | 多条指令处理同一数据，极少见 | CMU C.mmp（1971）；冗余计算后投票 |
| SIMD | 单 | 多 | 一条指令处理多个数据，适合规则问题 | Cray X-MP、AVX-512 / NEON、GPU（严格说是 SIMT） |
| MIMD | 多 | 多 | 每个处理器独立执行自己的指令流 | IBM Power、LBNL Cori、Nurion |

> [!warning] 易错点
> 分类依据是**系统同时执行几条指令流**和**每条指令处理几个数据**，不是“内部能同时执行几条指令”。多发射乱序核内部有很多条指令在执行，但系统只有一条指令流，所以是 SISD；而一颗多核 CPU 的每个核都在跑自己的程序，整体就是 MIMD。

> [!question]- 自测：一台 4 发射乱序执行的单核处理器，运行一个单线程程序（不使用向量指令）。按 Flynn 分类它属于哪一类？
> **SISD**。它内部虽然每周期可以发射多条指令，从微架构看像 MIMD，但从系统角度看只执行一条串行指令流，每条标量指令处理一个数据。

> [!question]- 自测：一颗 AVX-512 处理器对 32 位整数数组做逐元素加法，一条向量指令最多能同时处理几个元素？这时它体现的是 Flynn 分类中的哪一类？
> 一个 512 位寄存器可装 $512/32 = 16$ 个 32 位整数，所以一条指令处理 16 个元素。一条指令处理多个数据，体现的是 **SIMD**。

> [!question]- 自测：某航天器用三套硬件对同一组传感器数据运行功能相同的计算，再多数表决输出结果；某超算由上千个节点组成，每个节点运行各自的程序处理各自的数据。二者分别属于哪一类？
> 前者是 **MISD**：多条指令流作用于同一份数据，靠投票提高可靠性。后者是 **MIMD**：多个处理器各自独立执行自己的指令流、处理自己的数据。

> [!info]- 来源
> - L09-multiprocessor.pdf：PDF p.2–16
> - L09.docx：DOCX body 1–72, 140–171

[^s2p2]: L09-multiprocessor.pdf-PDF p.2
[^s2p3]: L09-multiprocessor.pdf-PDF p.3
[^s2p6]: L09-multiprocessor.pdf-PDF p.6
[^s2p7]: L09-multiprocessor.pdf-PDF p.7
[^s2p8]: L09-multiprocessor.pdf-PDF p.8
[^s2p10]: L09-multiprocessor.pdf-PDF p.10
[^s2p11]: L09-multiprocessor.pdf-PDF p.11
[^s2p12]: L09-multiprocessor.pdf-PDF p.12
[^s2p13]: L09-multiprocessor.pdf-PDF p.13
[^s3b1]: L09.docx-DOCX body 1-41
[^s2p14]: L09-multiprocessor.pdf-PDF p.14
[^s2p15]: L09-multiprocessor.pdf-PDF p.15
[^s3b2]: L09.docx-DOCX body 42-72
[^s2p16]: L09-multiprocessor.pdf-PDF p.16
[^s3b5]: L09.docx-DOCX body 140-171

[本讲目录](../index.md) · [课程目录](../../index.md) · [下一节：02 GPU 的 SIMT 执行模型](02-gpu-simt-execution-model.md)
