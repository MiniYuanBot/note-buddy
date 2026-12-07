---
schema_version: 1
type: "course-note"
title: "06 存储层次与寄存器文件"
aliases: ["06 存储层次与寄存器文件"]
course: "coa"
lecture: "L11"
section: "section-6"
excerpt: "倒金字塔存储、寄存器与共享存储 bank 冲突"
tags: ["计算机组织与体系结构"]
---

# 06 存储层次与寄存器文件

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：05 线程块调度](05-thread-block-scheduling.md) · [下一节：07 Tensor Core 与 SynGPU](07-tensor-core-and-syngpu.md)

> [!abstract] 本节要点
> - CPU 的存储层次是金字塔（寄存器最小、越往下越大）；早期 GPU 是**倒金字塔**：寄存器文件最大，L1/共享存储次之，L2 再次之。寄存器文件和 L1/共享存储在 SM 内部，L2 由所有 SM 共享。
> - 寄存器文件大，是因为每个 SM 上驻留大量 Warp，每个 Warp 的数据都要放在寄存器文件里；服务 AI 之后 L1、L2 也不断变大。GPU 的存储层次首先考虑性能，其次才考虑成本。
> - GPU 寄存器文件用**多 bank 单端口 SRAM**实现以节约面积：每个 bank 每周期只能读或写一行。同一条指令的多个操作数如果落在同一 bank 的不同行，就要分多个周期读取，这就是 **bank 冲突**。
> - **操作数收集器**给每个进入寄存器读取阶段的 Warp 分配一个收集器单元，让多条指令同时向不同 bank 取数；操作数全部就绪后才发射执行。**寄存器文件缓存**（RFC）则把生命期短、复用率低的数据挡在大容量主寄存器文件之外。
> - 共享存储分 32 个 bank，按字交错编址（bank 号 $= A \bmod 32$）。一个 Warp 访问 32 个不同 bank，或者都访问同一 bank 的同一行（广播），都没有冲突；访问同一 bank 的不同行就会发生 bank 冲突，访问被串行化。

## 倒金字塔存储层次

计算单元要及时拿到操作数，存储层次就必须能跟上供数速度。GPU 一个 SM 上同时驻留大量 Warp（见[Warp 与零开销调度](03-warps-and-zero-overhead-scheduling.md)），所以它对各级存储容量的分配和 CPU 很不一样。

**CPU 存储层次**是**金字塔**结构，从上到下依次是：

1. 寄存器文件：容量最小、速度最快；
2. 片上高速缓存 L1/L2/L3：用 SRAM 实现（缓存原理见 L06）；
3. 主存：片外 DRAM；
4. 持久性存储：硬盘或云端存储。

越往下容量越大、速度越慢、单位成本越低。

**GPGPU 存储层次**（GPGPU memory hierarchy）至少在早期是**倒金字塔**：最上层的寄存器文件最大，往下的共享存储器/L1 缓存小一些，再往下的 L2 缓存更小，最底层是全局存储器（GDDR）。其中寄存器文件和 L1 cache/共享存储器位于 **SM 内部**，L2 cache 由各 SM 共享。[^s1p36]

倒金字塔的成因和后来的演变如下：

- **寄存器文件天然很大**：每个 SM 上有很多 Warp，每个 Warp 的数据都要放在寄存器文件里。为了让计算单元及时拿到操作数，早期设计把寄存器文件做得非常大，L1 和 L2 显得没那么重要。[^s2b10]
- **L1、L2 后来也变大**：GPU 开始服务 AI 后，只有大寄存器文件还不够。L1 经常缺失、甚至 L2 也经常缺失时，就要到片外 HBM 取数据，访问效率大打折扣。因此 Ampere 等后续架构的 L1 和 L2 都逐渐做大，整体变成"上面各层都很大"的胖结构。讲义给出的数据是：A100 中 L1 cache 容量高达 10 MB。[^s1p36]
- **以性能而非成本为主要考量**：CPU 的金字塔主要是成本和容量的折中；GPU 为了提高数据供给速度，会放更多、带宽更高的存储。

柱状图给出了 NVIDIA 各代 GPU 片上存储总量（单位 MB），按寄存器文件、L1 缓存+共享内存、L2 缓存三部分堆叠。从 Fermi（2010）、Kepler（2012）、Maxwell（2014）的每代不到 10 MB，增长到 Pascal（2016）、Volta（2017），再到 Ampere（2020）的接近 100 MB。Ampere 的增量主要来自 L1/共享存储和 L2，它的 L2 部分已经超过了寄存器文件。

![CPU 存储结构正金字塔、GPGPU 存储结构倒金字塔，以及各代 GPU 片上存储容量柱状图](../assets/l11-memory-hierarchy-pyramid.png)

图：CPU 存储层次是寄存器最小的正金字塔，GPGPU 则是寄存器文件最大的倒金字塔，柱状图显示从 Fermi 到 Ampere 片上寄存器、L1/共享内存和 L2 的总量增长到约 $96$ MB。

> [!note] 补充解释
> 讲义中 Ampere 的 SM 结构图（见[Tensor Core 与 SynGPU](07-tensor-core-and-syngpu.md)）显示，每个 SM 的 L1/共享存储为 192 KB。所以"10 MB"应理解为整颗芯片所有 SM 的 L1 加起来的量级，而不是单个 SM 的容量。

落到单个 SM 上，倒金字塔就是：寄存器文件 128 KB，L1D + scratchpad（共享存储）64 KB，L2 在 SM 之间共享；而 CPU 核的 L1 约 32 KB、L2 约 256 KB，寄存器反而最小。[^s1p42] CPU 与 GPU 在控制逻辑、计算单元上的完整对比见[GPU 与 CPU 的设计取向](02-from-graphics-to-gpgpu.md)。

## 多 bank 单端口寄存器文件

GPU 寄存器文件既要容量大（存所有驻留 Warp 的寄存器），又要带宽高（一次给 32 个线程供数）。如果像 CPU 那样做成多端口结构，面积会大到无法接受。

**GPU 寄存器文件**（register file，RF）用 **SRAM** 实现，组织成**多 bank 单端口**（multi-bank, single-port）结构。[^s1p37] 能这样做有三个原因：

1. **主频低**：GPU 主频远低于 CPU，讲义给出约 1.2 GHz[^s1p37]，讲解中给出的范围是 1.2～1.4 GHz。较慢的 SRAM 也能跟上流水线节拍。[^s2b10]
2. **节约面积**：容量大、带宽高，如果不压缩每个存储单元的端口数，整块寄存器文件会占用"超级大"的面积。
3. **用线程数弥补访问效率**：单端口 bank 的访问效率不如 CPU 寄存器，但一次可以供给很多线程的数据，再加上有大量 Warp 可以切换，GPU 的整体吞吐依然能维持在较高水平。

这里的 **bank**（板块）是能独立访问的一块 SRAM 阵列。**单端口**的意思是每个 bank 每个周期只能完成一次访问（读一行或写一行）。bank 数通常是 32 的倍数，正好与一个 Warp 的 32 个线程对齐，使一个 Warp 要的数据要么一次全部供上，要么都没有。[^s2b10]

讲义图中，寄存器到 bank 的映射用 4 个 bank 演示，结构如下：

- **交错排布**：线程束 w0 的 r0、r1、r2、r3 分别放在 bank0～bank3 的同一行，r4～r7 放在下一行；线程束 w1 的寄存器同样按行排布在其上方。所以任意 Warp 的寄存器 $r_k$ 都位于 bank $k \bmod 4$。
- **读数据通路**：ID/RR 流水线寄存器（译码与寄存器读取之间）保存待读指令，例如 `w0 add r5, r5, r1`。**仲裁器**（arbiter）把读请求分发到各 bank；各 bank 读出的数据经过**交叉开关**（crossbar）送到 RR/EX 流水线寄存器；再进入执行单元。执行单元的结果写回时，也要经仲裁器占用相应 bank 的端口。

DRAM 也有类似的 bank 冲突概念（见 L08），区别在于这里的 bank 是 SM 内部寄存器文件里的 SRAM 阵列。

## 寄存器 bank 冲突（Bank Conflict）

单端口意味着一个 bank 一个周期只能服务一行。所以一条指令的操作数在 bank 上怎么分布，直接决定它要读几个周期。

**寄存器 bank 冲突**（bank conflict）：在多 bank 单端口 RF 中，如果同一周期有多个访问（同一条指令的多个源操作数，或者另一条指令的写回）落在**同一个 bank 的不同行**，它们只能分多个周期依次完成，后到的访问被阻塞。[^s1p38]

### 例：四个 Warp 的读操作数时序

讲义用下标 `_n` 表示寄存器所在的 bank（4 个 bank，$r_k$ 在 bank $k \bmod 4$）。两条指令是：

```asm
i1: mad r2_2, r5_1, r4_0, r6_2    ; r2 = r5 * r4 + r6
i2: add r5_1, r5_1, r1_1          ; r5 = r5 + r1
```

发射顺序为：周期 0 发射 w0 的 i1，周期 1 发射 w1 的 i2，周期 3 发射 w2 的 i2，周期 6 发射 w3 的 i2。各 bank 每周期的占用情况如下（"写"表示写回占用该 bank 的端口）：[^s1p38]

| 周期 | bank0 | bank1 | bank2 | 流水线操作 |
| --- | --- | --- | --- | --- |
| 1 | w0 i1: r4 | w0 i1: r5 | w0 i1: r6 | w0 读操作数 |
| 2 | | w1 i2: r1 | | w0 执行；w1 读操作数 |
| 3 | | w1 i2: r5 | w0 i1: r2（写） | w0 写回；w1 读操作数 |
| 4 | | w2 i2: r1 | | w1 执行；w2 读操作数 |
| 5 | | w1 i2: r5（写） | | w1 写回 |
| 6 | | w2 i2: r5 | | w2 读操作数 |
| 7 | | w3 i2: r1 | | w2 执行；w3 读操作数 |
| 8 | | w2 i2: r5（写） | | w2 写回 |
| 9 | | w3 i2: r5 | | w3 读操作数 |
| 10 | | | | w3 执行 |
| 11 | | w3 i2: r5（写） | | w3 写回 |

逐步分析：

1. **w0 的 i1 没有冲突**：三个源操作数 r5、r4、r6 分别在 bank1、bank0、bank2，周期 1 一次全部读出；周期 2 执行，周期 3 把 r2 写回 bank2。
2. **w1 的 i2 有冲突**：两个源操作数 r5、r1 都在 bank1，而且位于不同行。周期 2 只能读 r1，周期 3 再读 r5，读操作数用了两个周期。所以 w1 在周期 4 才执行，周期 5 才写回 r5。[^s2b10]
3. **写回也会抢端口**：w2 在周期 4 读出 r1；但周期 5 bank1 的端口被 w1 写回 r5 占用，w2 读 r5 只能推到周期 6。w3 同理：周期 7 读 r1，周期 8 bank1 被 w2 的写回占用，周期 9 才读到 r5。
4. **结果**：所有 bank1 访问被串行化。4 条指令从周期 1 到周期 11 才全部写回，其间 bank0、bank3 几乎一直空闲。

由此得到设计和编程上的原则：在指令和数据排布时，应让同一指令的操作数**错开 bank**，尽量把所有 bank 的带宽用满。[^s2b11]

![两条指令的寄存器所属 bank 及各线程束在每个周期访问寄存器 bank 的时间表](../assets/l11-register-bank-conflict.png)

图：寄存器名后缀 _n 表示所属 bank，w1、w2、w3 的 i2 都要读 bank1 上的 r5_1 和 r1_1；表中灰色格子是写回占用的 bank 端口，它们与读操作数争用 bank1，使后续读取被推迟。

> [!warning] 易错点
> bank 冲突的判断条件是"同一 bank、不同行"，不是"同一个寄存器号"。同一条指令中 `r1` 和 `r5` 号码不同，但都满足 $k \bmod 4 = 1$，所以同在 bank1 发生冲突；`r4` 和 `r6` 分别在 bank0 和 bank2，可以同周期读出。此外，写回同样占用单端口，也可能挡住其他 Warp 的读操作。

## 操作数收集器与寄存器文件缓存

如果寄存器读取阶段一次只处理一条指令，一旦遇到 bank 冲突，后面所有 Warp 都要排队等待。上例中 bank0、bank2、bank3 大部分时间都空着。

**操作数收集器**（operand collector）为每个进入寄存器读取阶段的 Warp 分配一个**收集器单元**（collector unit）。它允许尽可能多的指令同时访问操作数，利用多 bank 的并行性提高访问效率，防止大量 Warp 被 bank 冲突阻塞。[^s1p39]

每个收集器单元记录这些信息：

- 所属 Warp 号和操作码，例如 `w1 add`；
- 每个源操作数一个条目，含有效位、寄存器号、**就绪位**（ready），以及读到的操作数数据（该寄存器在 Warp 各线程中的值）。

工作过程：

1. **分配**：解码后的指令进入寄存器读取阶段时，获得一个空闲收集器单元。
2. **仲裁**：仲裁器从所有收集器单元的未就绪条目中挑选请求，并让每个 bank 每周期只服务一个请求。不同 Warp、不同指令的请求只要落在不同 bank，就能在同一周期并行读出。
3. **回填**：各 bank 读出的数据经交叉开关送回对应的收集器单元，相应条目的就绪位置 1。
4. **发射**：某个收集器单元的所有有效操作数都就绪后，由调度器把它发射到执行单元。执行结果写回时同样经仲裁器写入相应 bank。[^s2b11]

```mermaid
flowchart LR
  D[解码后的指令] --> CU[分配收集器单元 collector unit]
  CU --> ARB[仲裁器 arbiter]
  ARB --> B[各 bank 读取]
  B --> X[交叉开关 crossbar]
  X --> R[回填数据并置 ready 位]
  R -->|仍有未就绪操作数| ARB
  R -->|操作数全部就绪| EX[执行单元]
  EX -->|写回| ARB
```

讲义的示意图中有四个收集器单元：

- 第一个 `w0 mad`：r3、r7、r1 三个操作数都还未就绪；
- `w3 add`：r2 已就绪，r5 还在等待；
- `w1 add`：r2、r5 都已就绪，第三个条目无效；
- 另一个 `w0 mad`：r2、r5 已就绪，第三个条目无效。

可见同一 Warp（w0）可以同时有多条指令在收集操作数。哪条指令先凑齐操作数，哪条先发射。

> [!info] 可视化资源
> [GPGPU-Sim 手册：寄存器文件 bank 与 Operand Collector](https://gpgpu-sim.org/manual/index.php/Main_Page#Register_Access_and_the_Operand_Collector)：对照 Operand collector 结构图，理解多 bank 单端口寄存器文件如何通过收集器单元与仲裁器缓解 bank 冲突。

GPU 的记分牌如何判断指令可发射见[GPGPU 流水线与线程分支](04-gpgpu-pipeline-and-divergence.md)；操作数收集器解决的是在此之后"把操作数读出来"这一步的效率问题。

### 寄存器文件缓存（Register File Cache）

寄存器文件很大，每次访问它的开销也大。而部分数据的生命期很短、复用率很低，例如一个只被下一条指令用一次的中间结果。把这类数据写进大容量 RF 很不划算。[^s1p40]

**寄存器文件缓存**（register file cache，RFC）是在**主寄存器文件**（main register file，MRF）前面增加的一个小容量前置寄存器存储，用来存放这类短生命期数据，减少对大 RF 的读写。讲义对比了两种结构：

| | 原有架构 (a) | 修改后的架构 (b) |
| --- | --- | --- |
| 寄存器存储 | 只有 Main Register File（32 banks） | MRF + RFC，RFC 位于 Warp 调度器与 SIMT Lanes 之间 |
| Warp 调度 | 单一 Warp Scheduler | 两级：Pending Warps 中挑出少量 Active Warps，再由 Select 从 Active Warps 中选择发射 |
| 执行与存储 | SIMT Lanes（ALU、SFU、MEM、TEX），Shared Memory 32 KB | 相同的 SIMT Lanes 与 Shared Memory |

RFC 要和两级 Warp 调度配合：容量很小的 RFC 只需要服务少数 Active Warps 的数据。Warp 调度算法本身（包括两级调度）见[GPGPU 流水线与线程分支](04-gpgpu-pipeline-and-divergence.md)。

> [!note] 补充解释
> 这张对比图对应的设计来自 Gebhart 等人在 ISCA 2011 发表的 *Energy-efficient Mechanisms for Managing Thread Context in Throughput Processors*。其思路是：只有 Active Warps 能使用 RFC；一个 Warp 因长延迟操作（如访存）被移回 Pending 集合时，其 RFC 中仍然有用的值写回 MRF，从而腾出 RFC 给新的 Active Warp。这样大部分短生命期数据只在小 RFC 中读写，降低了访问大 RF 的能耗。

## 共享存储的 bank 冲突

共享存储（shared memory）要同时满足一个 Warp 32 个线程的访问，所以它和寄存器文件一样分 bank，也会出现 bank 冲突。不过它的冲突规则来自程序员写出的地址模式，而不是寄存器编号。

**共享存储**与 L1 cache 同级，位于 SM 内部，分为 32 个 bank。它绕过 tag 检查，地址由编程人员直接指定（与 L1 的区别见[从图形到通用计算](02-from-graphics-to-gpgpu.md)）。[^s1p41] 地址按字交错分布到各 bank：bank0 存放字地址 0、32、64、96……，bank1 存放 1、33、65、97……，bank31 存放 31、63、95、127……。用公式表示，字地址 $A$ 位于

$$
b = A \bmod 32, \qquad \text{行号 } = \left\lfloor \frac{A}{32} \right\rfloor
$$

其中 $b$ 是 bank 号，行号表示它在该 bank 中的位置。

一个 Warp 的 32 个线程同时访问共享存储时，分三种情况：[^s1p41]

1. **访问 32 个不同 bank**：每个 bank 只服务一个线程，一个周期完成，无冲突。图 (a) 中 32 个线程各自对应一个不同的 bank，即使线程号和 bank 号不是一一按序对应也没关系。
2. **访问同一 bank 的同一行**：多个线程读同一个字，这个字只需读出一次再**广播**给这些线程，无冲突。图 (b) 中线程 0、1、31 都访问 bank2 中的地址 2。
3. **访问同一 bank 的不同行**：这些访问只能逐个完成，发生 **bank 冲突**。图 (c) 中线程 0 访问 bank0 的地址 0，线程 31 访问同在 bank0 的地址 32，两格打叉表示冲突（线程 1、2 访问各自不同的 bank，不受影响）；图 (d) 中线程 1、2、31 访问 bank31 中的地址 31、63、95 三个不同行，三格打叉，形成三路冲突。

![共享存储器 32 个 bank 与线程束 32 个线程的四种访问模式](../assets/l11-shared-memory-banks.png)

图：(a) 各线程访问不同 bank 无冲突，(b) 多个线程读同一 bank 的同一地址可广播，(c)(d) 多个线程访问同一 bank 的不同行（打叉格）引发 bank conflict。

> [!warning] 易错点
> "多个线程访问同一个 bank"不一定冲突。判断时要再看行号：同一 bank 同一行是广播，不冲突；同一 bank 不同行才冲突。$n$ 个线程落在同一 bank 的 $n$ 个不同行，就是 $n$ 路冲突，这次访问需要约 $n$ 次串行完成。

> [!info] 可视化资源
> [CUDA Programming Guide：共享存储 bank 冲突](https://docs.nvidia.com/cuda/cuda-programming-guide/02-basics/writing-cuda-kernels.html#shared-memory-bank-conflicts)：看步长 1/2/3 的访问图与 32×32 → 32×33 填充示意，理解 32 个 bank 的映射、广播例外以及用 padding 消除冲突。

> [!note] 补充解释
> 写 CUDA 代码时，一个常见的消冲突方法是**填充**（padding）。例如按列访问 $32 \times 32$ 的 `float` 二维数组时，同一列的 32 个元素地址相差 32 个字，全部落在同一 bank；把数组声明为 $32 \times 33$ 后，相邻行错开一个 bank，按列访问就分散到 32 个不同 bank。

> [!question]- 自测：共享存储中，一个 Warp 的线程 $i$（$i = 0, 1, \dots, 31$）访问字地址 $2i$，会发生 bank 冲突吗？如果改为访问 $i$ 或者所有线程都访问地址 $5$ 呢？
> 访问 $2i$ 有二路冲突。bank 号为 $2i \bmod 32$，线程 $i$ 与线程 $i+16$ 落在同一 bank（例如线程 0 访问地址 0、线程 16 访问地址 32，都在 bank0），行号却不同。32 个线程只用到 16 个偶数号 bank，每个 bank 两个不同行，需串行两次。访问 $i$ 时，32 个线程正好对应 32 个不同 bank，无冲突。所有线程访问地址 5 属于同一 bank 同一行，广播，也无冲突。

> [!question]- 自测：沿用讲义的 4 bank 寄存器文件（$r_k$ 在 bank $k \bmod 4$），在 bank 空闲时，`add r3, r1, r5` 和 `add r3, r1, r6` 读操作数各需几个周期？在讲义的时序例子中，w2 在周期 4 已读出 r1，为什么 r5 要到周期 6 才读出？
> `add r3, r1, r5` 的两个源操作数都在 bank1（$1 \bmod 4 = 5 \bmod 4 = 1$），读操作数需 2 个周期。`add r3, r1, r6` 的源操作数分别在 bank1 和 bank2，1 个周期即可读完。w2 的 r5 推迟到周期 6，是因为周期 5 bank1 的唯一端口被 w1 写回 r5 占用；单端口 bank 一个周期只能做一次读或写，所以写回也会造成冲突。

> [!question]- 自测：讲义操作数收集器示意图中，四个收集器单元分别是 `w0 mad`（r3、r7、r1 均未就绪）、`w3 add`（r2 就绪、r5 未就绪）、`w1 add`（r2、r5 均就绪）和 `w0 mad`（r2、r5 均就绪）。哪些指令可以发射？为什么这种结构能缓解 bank 冲突？
> `w1 add` 和第二个 `w0 mad` 的所有有效操作数都已就绪，可以发射；第一个 `w0 mad` 和 `w3 add` 还要等待。缓解冲突的原因是：多个 Warp 的多条指令同时挂在收集器单元里，仲裁器每周期可以从中挑出落在不同 bank 的请求并行读取。某条指令遇到 bank 冲突时只是自己多等几个周期，其他 Warp 可以继续利用空闲的 bank，不会全部被阻塞。

> [!info]- 来源
> - L11-Guest-Lecture.pdf：PDF p.36–42
> - L11.docx：DOCX body 248–296

[^s1p36]: L11-Guest-Lecture.pdf-PDF p.36
[^s2b10]: L11.docx-DOCX body 248-267
[^s1p42]: L11-Guest-Lecture.pdf-PDF p.42
[^s1p37]: L11-Guest-Lecture.pdf-PDF p.37
[^s1p38]: L11-Guest-Lecture.pdf-PDF p.38
[^s2b11]: L11.docx-DOCX body 268-296
[^s1p39]: L11-Guest-Lecture.pdf-PDF p.39
[^s1p40]: L11-Guest-Lecture.pdf-PDF p.40
[^s1p41]: L11-Guest-Lecture.pdf-PDF p.41

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：05 线程块调度](05-thread-block-scheduling.md) · [下一节：07 Tensor Core 与 SynGPU](07-tensor-core-and-syngpu.md)
