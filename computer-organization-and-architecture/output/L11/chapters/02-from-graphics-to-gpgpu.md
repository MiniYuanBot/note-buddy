---
schema_version: 1
type: "course-note"
title: "02 从图形到通用计算"
aliases: ["02 从图形到通用计算"]
course: "coa"
lecture: "L11"
section: "section-2"
excerpt: "GPGPU 由来、host/device 分工与 Fermi SM"
tags: ["计算机组织与体系结构"]
---

# 02 从图形到通用计算

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：01 GPU 与图形流水线](01-gpu-and-graphics-pipeline.md) · [下一节：03 Warp 与零开销调度](03-warps-and-zero-overhead-scheduling.md)

> [!abstract] 本节要点
> - 图形流水线留下三条经验：吞吐至上；快速创建、运行、退出大量线程；用多线程隐藏延迟。晶体管数从 RIVA 128 的 3M 增长到 Fermi 的 3B。
> - 摩尔定律之后计算机“不再变快，只是变宽”：算法必须重新设计为并行，数据并行是最可扩展的方案。
> - GPGPU 去掉图形专用部件、只保留通用计算，把省下的面积放更多（低精度）计算单元；Tensor Core 为大矩阵运算和 AI 而设，FP64 的地位在 AI 时代下降。
> - GPU 是 device 而不是 host：CUDA 程序的 `main` 在 CPU 上运行，`__global__` kernel 由 CPU 发起、在 GPU 上运行，任何程序都离不开 CPU 的控制。
> - Fermi 有 16 个 SM，共享 L2；每个 SM 有 32 个 Core（各含 1 个 FPU 和 1 个 ALU）、16 组 LD/ST、4 个 SFU、Warp Scheduler、Dispatch Unit、$32768 \times 32$ bit 的寄存器文件，以及 64 KB 可配置的 L1/共享存储。GPU 把面积主要给计算和存储，按序执行，控制逻辑很少。

## 从图形流水线到 GPGPU

GPU 最初为图形渲染而生，图形流水线（几何处理、光栅化、像素处理、合并输出，见[GPU 与图形流水线](01-gpu-and-graphics-pipeline.md)）的工作量巨大且高度并行。正是这种负载塑造了 GPU 的设计哲学，后来又被原样搬到通用计算上。

### 图形流水线的三条经验

从图形处理中总结出的设计原则是：[^s1p21]

1. **吞吐至上**（Throughput is paramount）：关心的是单位时间处理多少像素、顶点，而不是单个任务多快完成。
2. **快速创建、运行、退出大量线程**（Create, run, & retire lots of threads very rapidly）：每个顶点、每个像素都可以是一个线程，线程数量远多于硬件计算单元。
3. **用多线程隐藏延迟**（Use multithreading to hide latency）：某个线程在等数据时，立刻切换到别的线程去计算，让计算单元始终忙碌。这一机制在 Fermi 上的具体实现见[Warp 与零开销调度](03-warps-and-zero-overhead-scheduling.md)。

渲染质量的提升依赖算力和显存带宽的同步增长：既要算得动抗锯齿这类加权平均，又要读得进大量纹理数据。NVIDIA 历代芯片的晶体管数（xtors）体现了这一增长：[^s1p21]

| 芯片（按时间先后） | 晶体管数 | 示例渲染画面 |
| --- | --- | --- |
| RIVA 128 | 3M | 粗糙的猩猩角色，锯齿明显 |
| GeForce 256 | 23M | 消防车 |
| GeForce 3 | 60M | 变色龙 |
| GeForce FX | 125M | 精灵少女 |
| GeForce 8800 | 681M | 逼真的光头人像 |
| Fermi（2010） | 3B | 跑车与大理石地面 |

讲义的时间轴从 1995 年延伸到 2010 年，在约 15 年里晶体管数从 3M 增长到 3B，约为 $3\times10^9 / (3\times10^6) = 1000$ 倍。

表中 GeForce 8800 的光头人像也反映了当时算力的限制：头发会使抗锯齿计算量暴增，具体分析见[GPU 与图形流水线](01-gpu-and-graphics-pipeline.md)。

### 摩尔定律与数据并行

单核频率提升已遇到瓶颈，晶体管的增长转而体现为“更多的核、更宽的硬件”。可以概括为三句话：[^s1p22]

- 计算机不再变快，只是变宽（Computers no longer get faster, just wider）；
- 必须把算法重新设计为并行；
- **数据并行**（data-parallel computing）是最可扩展的方案：同一操作作用于大量独立数据，硬件越宽，能同时处理的数据越多。

### GPGPU 与 Tensor Core

GPU 的全称 Graphics Processing Unit 说明它为图形而生，但今天的 NVIDIA GPU 主要精力已放在计算部分，名字只是沿用下来。

**通用图形处理器**（General-Purpose GPU，GPGPU）指去掉图形专用功能、只保留通用计算能力的 GPU。图形处理需要纹理缓存（texture cache）以及图形流水线中的专用部件；把这些拿掉后，在同样有限的芯片面积里可以放置更多（低精度）计算单元，从而让 AI 推理更快。[^s2b4]

**张量核心**（Tensor Core）是这一转向的代表：它的设计目标不再是图像渲染，而是大型矩阵运算，服务的负载就是人工智能，尤其是大模型。所以今天 NVIDIA GPU 的重要性主要来自它是为 AI 应用定制的硬件。Tensor Core 的结构与混合精度计算见[Tensor Core 与 SynGPU](07-tensor-core-and-syngpu.md)。[^s2b4]

数值精度的配比也随应用而变化：[^s2b5]

- 过去 GPU 很看重单精度（FP32）与双精度（FP64）浮点的算力配比，因为科学计算是 GPU 的重要应用，FP64 是科学计算必备的精度；
- AI 时代双精度基本用不上，即使是大模型训练，也已有团队研究用 FP8 计算并保证收敛；
- 因此后续架构中 FP64 算力会越来越少，低精度峰值算力则越来越高。

GPU 板卡上通常自带风扇，原因同样来自“堆计算单元”：芯片里放了海量计算单元，频率提高后散热成为突出问题，在服务器和云端也是需要重点优化的方面。[^s2b5]

> [!warning] 易错点
> GPGPU 不是一种新芯片品类，而是“把 GPU 当通用并行处理器用”的设计取向；它省掉的是图形专用硬件，而不是存储或控制。省下的面积换成的是**更多、更低精度**的计算单元，而不是更高的单线程性能。

## GPU 是 device：CUDA 程序的 host 与 device

理解 GPU 的第一步是明确它在系统中的角色：GPU 不能独立运行程序，必须由 CPU 控制。

在 CUDA 编程模型中，**主机**（host）指 CPU 及其内存，负责运行串行的主程序；**设备**（device）指 GPU，执行由 host 发起的并行函数。由 host 发起、在 device 上执行的函数称为 **kernel**（核函数），在 CUDA C/C++ 中用 `__global__` 修饰。[^s2b5]

最简单的 CUDA 程序如下（讲义标注：声明 1 个线程，打印 hello gpu）：[^s1p23]

```cuda
#include <stdio.h>

void cpu()
{
    printf("hello cpu!\n");
}

__global__ void gpu()
{
    printf("hello gpu!\n");
}

int main()
{
    cpu();
    gpu<<<1,1>>>();
    cudaDeviceSynchronize();
}
```

逐段分析它在哪里运行：

1. **`int main()`**：在 CPU 上运行，是整个程序的入口。
2. **`cpu()`**：普通 C 函数，由 `main` 调用，在 CPU 上打印 `hello cpu!`。
3. **`gpu()`**：带 `__global__` 修饰，是在 GPU 上运行的 kernel。`gpu<<<1,1>>>()` 由 CPU 发起这次 kernel 启动，这里只声明了 1 个线程，于是 GPU 上打印一次 `hello gpu!`。也可以声明多个线程同时运行同一个 kernel。
4. **`cudaDeviceSynchronize()`**：CPU 调用它等待 GPU 上的工作完成。

所以一个 CUDA 程序的执行，是 CPU 串行程序与 GPU 并行程序的交织，而 GPU 的运行始终由 CPU 触发。即使 GPU 承担了绝大部分计算，所有程序的运行过程也都离不开 CPU 的控制。[^s2b5]

```mermaid
sequenceDiagram
  participant H as CPU（host）
  participant D as GPU（device）
  H->>H: main() 调用 cpu()，打印 hello cpu!
  H->>D: gpu<<<1,1>>>() 启动 kernel（1 个线程）
  D->>D: 执行 __global__ gpu()，打印 hello gpu!
  H->>D: cudaDeviceSynchronize() 等待
  D-->>H: kernel 完成，CPU 继续
```

> [!note] 补充解释
> `<<<A,B>>>` 是 CUDA 的执行配置语法：$A$ 是线程块（thread block）的个数，$B$ 是每个线程块的线程数，所以 `<<<1,1>>>` 正好是 1 个线程。kernel 启动对 CPU 是异步的，若不调用 `cudaDeviceSynchronize()`，`main` 可能在 GPU 打印之前就结束。线程、线程块与 Warp 的关系见[Warp 与零开销调度](03-warps-and-zero-overhead-scheduling.md)；完整语义可查 [CUDA C++ Programming Guide](https://docs.nvidia.com/cuda/cuda-c-programming-guide/)。

> [!warning] 易错点
> “GPU 算力远超 CPU”不等于“GPU 可以取代 CPU”。GPU 是 device：它没有程序入口，kernel 必须由 host 发起，host 还负责同步等控制工作。

## Fermi 架构与 SM 的组成

NVIDIA GPU 架构从 Tesla 起步，之后依次出现 Fermi、Kepler、Maxwell，直到今天的 Ampere、Hopper、Blackwell，算力吞吐越来越高。其中有两个关键节点：**Fermi**（2010 年）是经典的 GPU 计算架构，后来的架构都由它演进而来；另一个是 **Volta**。Kepler、Maxwell 等后续架构与 Fermi 非常接近，区别主要在硬件参数：计算单元、加载存储单元、特殊函数单元等的数量。所以以 Fermi 为例理解 GPU 微架构最合适。[^s2b5]

### 芯片层：16 个 SM 共享 L2

**流式多处理器**（Streaming Multiprocessor，SM）是 GPU 的基本组织单元，一块 GPU 由许多 SM 组成。Fermi 共有 16 个 SM。[^s1p24]

SM 之间共享芯片级资源：

- **L2 cache**：由所有 SM 共享；
- **片外显存**（DRAM）：所有 SM 排队等待它的数据供给。讲解中以今天常见的 HBM 或 DDR 类显存为例；Fermi 本身配的是 GDDR5 显存。

因此 SM 数量是一个权衡：SM 越多，并行度越高，但对 L2 cache 和显存带宽的竞争也越激烈。[^s2b5]

### SM 层：32 个 Core 与共享部件

每个 Fermi SM 包含：[^s1p24]

- 32 个 **Core**（CUDA Core）；
- 16 组 **加载存储单元**（Load/Store Unit，LD/ST），负责访存指令；
- 4 个 **特殊函数单元**（Special Function Unit，SFU）；
- **线程束调度器**（Warp Scheduler）和 **分发单元**（Dispatch Unit）；
- 寄存器文件（Register File），规模为 $32768 \times 32$ bit；
- 64 KB 的 Shared Memory / L1 Cache。

每个 Core 内含 1 个 **FPU**（浮点数单元，FP Unit）和 1 个 **ALU**（整数/逻辑运算单元，INT Unit），两条数据通路完全流水化。一条指令可以在同一时钟周期内并行触发一次浮点计算和一次整数计算；再乘以 SM 内大量的 Core，计算并行度非常高。[^s2b6]

![Fermi 架构图：左侧整颗芯片含 L2 Cache 和 DRAM 接口，右侧放大一个 SM，内含 32 个 Core、LD/ST、SFU、Warp Scheduler 和寄存器文件，并放大一个 CUDA Core](../assets/l11-fermi-architecture.png)

图：Fermi 芯片由多个 SM 组成，放大的 SM 内有两个 Warp Scheduler、32 个 Core、16 个 LD/ST 和 4 个 SFU，每个 CUDA Core 含 FP Unit 与 INT Unit。

图中左侧是整颗 Fermi 芯片：中央是共享的 L2 Cache，四周是 DRAM 接口，黑框圈出的竖条就是一个 SM。右侧是 SM 内部：上方是指令缓存、Warp Scheduler 和 Dispatch Unit，然后是 $32768 \times 32$ bit 的寄存器文件，中间是 32 个 Core、16 组 LD/ST 和 4 个 SFU，下方经互连网络连到 64 KB Shared Memory / L1 Cache。放大的 CUDA Core 内含 FP Unit 和 INT Unit。

为什么要有 SM 这一层？因为 SM 内的大量 Core **共享**一组资源：寄存器文件、L1 cache/共享存储、Warp Scheduler、Dispatch Unit、LD/ST 和 SFU。把一组 Core 和它们共享的部件打包成 SM，再复制 SM 来扩展规模，就是 GPU 的基本组织方式。[^s2b6] Warp Scheduler（线程束调度器）为什么存在、如何调度，见[Warp 与零开销调度](03-warps-and-zero-overhead-scheduling.md)。

> [!note] 补充解释
> Fermi 的 SM 结构图中画有两个 Warp Scheduler 和两个 Dispatch Unit。按 NVIDIA Fermi 白皮书，这两个调度器每周期各选一个 Warp，各发射一条指令到一组 16 个 Core（或 16 个 LD/ST、4 个 SFU）上执行。本讲讲解调度时采用“每个 SM 每时刻只有一个 Warp 占用 32 个 Core”的简化模型（见[Warp 与零开销调度](03-warps-and-zero-overhead-scheduling.md)），计数和推理都以这个模型为准。

> [!info] 可视化资源
> [Wikipedia：Fermi 微架构](https://en.wikipedia.org/wiki/Fermi_(microarchitecture))：对照 Fig. 1 架构示意图核对讲义中 Fermi SM 的组成（32 Core、16 LD/ST、4 SFU、双 Warp Scheduler、L1/共享存储 16/48 KB 可配）。

## SM 内的存储：寄存器文件、L1 与共享存储

海量计算单元需要海量数据供给，所以 SM 内的存储设计和 CPU 很不相同。CPU 的存储层次（寄存器、L1、L2）见 L06。

### 寄存器文件（Register File）

CPU 里访问最快的存储是寄存器，数量很少（例如 16 个）。GPU 的设计目标是堆放海量计算单元，而每个计算单元在计算时都需要存放自己的操作数，16 个寄存器显然远远不够。

因此 GPU 把寄存器组织成大容量的**寄存器文件**（register file）：它用另外的存储介质（SRAM，结构见[存储层次与寄存器文件](06-memory-hierarchy-and-register-file.md)）来实现寄存器的功能，容量远大于 CPU 的寄存器，整颗芯片可达兆字节（MB）级。寄存器文件由 SM 内所有计算单元共用，主要作用是供给每个计算单元所需的操作数。[^s2b6]

> [!example] 例：Fermi 寄存器文件有多大
> 已知每个 SM 的寄存器文件为 $32768 \times 32$ bit，Fermi 有 16 个 SM，求每个 SM 和整颗芯片的寄存器文件容量。
>
> 1. 每个 SM：$32768 \times 32\ \text{bit} = 32768 \times 4\ \text{B} = 131072\ \text{B} = 128\ \text{KB}$，与 CPU/GPU 对比图中的 “Register file (128KB)” 一致；[^s1p42]
> 2. 整颗芯片：$16 \times 128\ \text{KB} = 2048\ \text{KB} = 2\ \text{MB}$，这就是“寄存器文件是兆级别”的含义；
> 3. 若每个寄存器 32 bit，每个 SM 有 32768 个寄存器，而 CPU 体系结构寄存器只有十几到几十个。

### L1 cache 与共享存储（Shared Memory）

在 Fermi 中，L1 cache 与**共享存储**（shared memory）共用 SM 内同一块存储区域，两者访问速度相近，都由 SM 内所有计算单元共用。共享存储是 NVIDIA GPU 特有定义的存储单元，它与 L1 的根本区别在于由谁管理：[^s2b6]

| 维度 | L1 cache | 共享存储（shared memory） |
| --- | --- | --- |
| 管理者 | 硬件 | 程序员显式管理 |
| 放什么数据 | 由硬件按访问自动缓存 | 程序员指定放入 |
| 替换 | 替换策略由硬件决定，不可控 | 一直保留，直到程序员自己覆写 |
| 程序员能否知道数据是否在内 | 不能，只能通过 hit/miss 间接得知 | 能，位置由程序决定 |
| 能否固定数据 | 不能 | 能 |
| 访问速度 | 很快 | 与 L1 相近 |

共享存储的价值在于主动提高局部性：如果程序员知道某些数据未来会被频繁使用，就提前把它放进共享存储反复使用；用完后再读入下一块数据放进去。这种控制是 L1 cache 做不到的。[^s2b6]

两者的容量配比可由程序员调整：Fermi 每个 SM 的 L1 与共享存储共享 64 KB，可以把其中一部分（例如 16 KB）配给共享存储，其余给 L1。配置时有一些限制，使用前需要查阅架构白皮书。[^s2b6]

> [!note] 补充解释
> 根据 NVIDIA Fermi 白皮书，这 64 KB 只支持两种划分：48 KB 共享存储 + 16 KB L1，或 16 KB 共享存储 + 48 KB L1。讲解中提到的“32 KB”“全部给共享存储”等配比在 Fermi 上并不可用（32 KB/32 KB 的划分从 Kepler 开始才有），这也是使用前要查白皮书的原因。共享存储同样是多 bank 结构，其 bank 冲突见[存储层次与寄存器文件](06-memory-hierarchy-and-register-file.md)。

> [!warning] 易错点
> 共享存储的“共享”指被**同一个 SM 内**的线程共享，不是被所有 SM 共享；所有 SM 共享的是 L2。也不要因为二者物理上同一块区域就认为它们等价：L1 是硬件透明的缓存，共享存储是程序可寻址、可驻留的暂存器（scratchpad）。

### 特殊函数单元（SFU）

**特殊函数单元**（Special Function Unit，SFU）是专门定制的硬件，用来快速计算 $\sin$、$\cos$ 等特殊函数，而不是用普通 CUDA Core 一步步算。CPU 中没有这样的单元，它把这类函数拆成一系列乘加运算逐周期计算。GPU 配置 SFU 是因为科学计算中经常出现这类特殊函数。Fermi 每个 SM 有 4 个 SFU。[^s2b6]

## GPU 与 CPU 的设计取向

CPU 追求单线程尽快完成，GPU 追求整体吞吐最高，二者的芯片面积因此分配方式完全不同。

GPU 的芯片面积大部分给了计算单元，其次给存储，只有少量给控制。之所以能这样做，是因为 GPU 采用**按序执行**（in-order）：CPU 为了提高执行效率，会把没有依赖的指令提前执行来规避冒险（乱序执行，见 L04–L05 的记分牌与 Tomasulo）；GPU 没有乱序执行，数据冒险与控制都比 CPU 简单得多，控制单元随之减少，省下的面积用来放置计算和存储单元。[^s2b7]

| 维度 | CPU | GPU |
| --- | --- | --- |
| 控制逻辑 | 乱序执行逻辑（OOO exec logic）、分支预测器（branch predictor） | Warp scheduler，按序执行 |
| 取指/译码 | Fetch / Decode | Fetch / Decode |
| 计算单元 | 少量 ALU | 大量 ALU + SFU |
| 寄存器 | 小寄存器文件 | 大寄存器文件（128 KB） |
| 片上缓存 | L1（如 32 KB）、L2（如 256 KB） | L1D + scratchpad（64 KB） |
| 吞吐来源 | 单线程的指令级并行 | 大量线程、大量计算单元、大寄存器文件 |

![CPU 与 GPU 核心结构对比图，右侧分别画正金字塔和倒金字塔表示存储容量分布](../assets/l11-cpu-gpu-outline.png)

图：CPU 把面积花在乱序执行、分支预测和大缓存上，GPU 则堆叠大量 ALU 和 128KB 寄存器文件，右侧正、倒金字塔显示两者寄存器与缓存的容量比例相反。

对比图中 GPU 方框画成多层叠放，表示一块 GPU 有许多这样的 SM。右侧的金字塔表示存储容量分布：CPU 是正金字塔（寄存器最小、L2 最大），GPU 是倒金字塔（寄存器文件最大），其成因与影响见[存储层次与寄存器文件](06-memory-hierarchy-and-register-file.md)。[^s1p42]

总结起来，GPU 是与 CPU 截然不同的技术路线：它通过更多的线程、更多的计算单元和更大的寄存器文件提供更高的吞吐，执行流程按序，控制单元非常精简。[^s2b11]

> [!warning] 易错点
> 不要把“GPU 控制简单”理解成“GPU 没有调度”。GPU 省掉的是乱序执行和分支预测这类为单线程提速的逻辑，但仍需要 Warp scheduler 在大量 warp 之间切换来隐藏延迟。

> [!question]- 自测：Fermi 每个 SM 的寄存器文件为 $32768 \times 32$ bit。若某 GPU 沿用该 SM 设计但有 80 个 SM，整芯片寄存器文件多大？
> 每个 SM 为 $32768 \times 4\ \text{B} = 128\ \text{KB}$，80 个 SM 共 $80 \times 128\ \text{KB} = 10240\ \text{KB} = 10\ \text{MB}$。寄存器文件按 SM 复制，所以总容量与 SM 数成正比。

> [!question]- 自测：一个 kernel 在循环中反复查询一张 8 KB 的查找表，希望它在整个计算期间始终留在片上。应依赖 L1 cache 还是共享存储？为什么？
> 应放入共享存储。L1 由硬件管理，替换策略不可控，查找表可能被其他数据挤出，程序员也只能通过 hit/miss 间接得知；共享存储由程序员显式放入，除非自己覆写会一直保留，且访问速度与 L1 相近。

> [!question]- 自测：某芯片设计者想在 GPU 中加入 CPU 式的乱序执行和更强的分支预测，以提升每个线程的速度。按 GPU 的设计取向，这样做的主要代价是什么？
> 这些控制逻辑会占用芯片面积，挤占本可放置计算单元和寄存器文件/存储的空间。GPU 的吞吐来自海量线程和计算单元，并用 warp 切换隐藏延迟；它按序执行，正是为了把控制面积降到最低。

> [!info]- 来源
> - L11-Guest-Lecture.pdf：PDF p.21–24, 42
> - L11.docx：DOCX body 79–199, 268–296

[^s1p21]: L11-Guest-Lecture.pdf-PDF p.21
[^s1p22]: L11-Guest-Lecture.pdf-PDF p.22
[^s2b4]: L11.docx-DOCX body 79-99
[^s2b5]: L11.docx-DOCX body 100-138
[^s1p23]: L11-Guest-Lecture.pdf-PDF p.23
[^s1p24]: L11-Guest-Lecture.pdf-PDF p.24
[^s2b6]: L11.docx-DOCX body 139-174
[^s1p42]: L11-Guest-Lecture.pdf-PDF p.42
[^s2b7]: L11.docx-DOCX body 175-199
[^s2b11]: L11.docx-DOCX body 268-296

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：01 GPU 与图形流水线](01-gpu-and-graphics-pipeline.md) · [下一节：03 Warp 与零开销调度](03-warps-and-zero-overhead-scheduling.md)
