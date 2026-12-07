---
schema_version: 1
type: "course-note"
title: "07 Tensor Core 与 SynGPU"
aliases: ["07 Tensor Core 与 SynGPU"]
course: "coa"
lecture: "L11"
section: "section-7"
excerpt: "Tensor Core、2:4 稀疏与 SynGPU 比特稀疏"
tags: ["计算机组织与体系结构"]
---

# 07 Tensor Core 与 SynGPU

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：06 存储层次与寄存器文件](06-memory-hierarchy-and-register-file.md) · [下一节：08 缓存配置与数据预取](08-cache-configuration-and-prefetching.md)

> [!info] 依据讲义整理
> 本节对应讲义后半部分（Volta、Ampere、2:4 稀疏与讲者团队的 SynGPU 研究），课上没有讲解，下面完全依据讲义的图和文字整理。

> [!abstract] 本节要点
> - Volta SM 分为 4 个分区，每个分区有独立的 L0 指令缓存、Warp Scheduler、Dispatch Unit（均为 32 thread/clk）、$16384\times32$-bit 寄存器文件和 2 个 Tensor Core。整个 SM 共享 128 KB L1 数据缓存/共享存储；Ampere SM 的这一容量增至 192 KB。
> - Tensor Core 做混合精度乘加：FP16 存储和输入，按全精度相乘，在 FP32 累加器中求和，结果为 FP32。
> - 2:4 结构化稀疏要求每 4 个权重中只有 2 个非零。压缩后只存非零值和索引，Sparse Tensor Core 按索引从输入激活中挑出对应元素做点积。
> - SynGPU（DAC'25）把相似 token 相减，得到约 80% 比特稀疏的残差。它用位串行点积跳过 0 比特，用指数对齐把浮点点积转成定点点积，并用数据重映射（$16\times16\times8\to16\times16\times32$）减轻 Tensor Core 对寄存器带宽的占用，让 CUDA Core 能同时工作。
> - 位串行计算一个块所需的时间，取决于块内含 1 比特最多的元素，所以要把比特稀疏程度相近的元素重排到同一批次。

## Volta 与 Ampere 的 SM

Fermi 之后，NVIDIA 的 SM 有两个变化：一是拆成多个相互独立的处理分区，二是加入专做矩阵乘加的 Tensor Core。Fermi 的 SM 组成和 Tensor Core 出现的背景见[从图形到通用计算](02-from-graphics-to-gpgpu.md)。

**Volta SM**：整个 SM 共用一个 L1 指令缓存，内部分为 4 个相同的分区。每个分区包含以下部件：[^s1p43]

- L0 指令缓存（L0 Instruction Cache）；
- Warp Scheduler（32 thread/clk）和 Dispatch Unit（32 thread/clk），即每个时钟周期可调度并发射一个 32 线程的 Warp；
- 寄存器文件（Register File），容量 $16384\times32$ bit，即 64 KB；
- 计算单元：FP64、INT、FP32 单元（三者合称 CUDA Core），以及 2 个 Tensor Core；
- 访存单元 LD/ST 和特殊函数单元 SFU。

4 个分区共享 128 KB L1 数据缓存/共享存储（L1 Data Cache / Shared Memory）和 4 个纹理单元 Tex。[^s1p43]

> [!note] 补充解释
> 4 个分区的寄存器文件合计 $4\times16384=65536$ 个 32 位寄存器，即 256 KB，是 Fermi SM（$32768\times32$ bit，128 KB）的两倍。多 bank 寄存器文件和操作数收集器见[存储层次与寄存器文件](06-memory-hierarchy-and-register-file.md)。

**Tensor Core 混合精度乘加**：讲义中的 Volta 数据通路分四步。[^s1p43]

1. **FP16 存储/输入（FP16 storage/input）**：两个乘数都是 FP16。
2. **全精度乘积（Full precision product）**：乘积不截断，保留全部精度。
3. **与 FP32 累加器求和（Sum with FP32 accumulator）**：乘积和其他乘积（more products）一起加到一个 FP32 的累加值上。
4. **转为 FP32 结果（Convert to FP32 result）**：输出为 FP32。

**混合精度**（mixed precision）的意思是：输入用低精度，以节省存储和带宽；累加用高精度，以免大量乘积相加时误差越积越多。

**Ampere SM** 沿用四分区结构。每个分区仍有 L0 指令缓存、Warp Scheduler 和 Dispatch Unit（32 thread/clk）、$16384\times32$-bit 寄存器文件，以及 INT32、FP32、FP64 单元、LD/ST 和 SFU。与 Volta 相比有两点不同：每个分区只画了 1 个更大的 Tensor Core；SM 共享的 L1 数据缓存/共享存储增至 192 KB。[^s1p44]

讲义用示意图比较了 4 种计算方式的吞吐：[^s1p44]

| 对比 | 基准 | 改进 | 图中标注 |
| --- | --- | --- | --- |
| 半精度矩阵运算 | V100 Tensor Core FP16 | A100 Tensor Core FP16 with Sparsity | 5X throughput |
| 单精度类运算 | V100 FP32（CUDA Core） | A100 Tensor Core TF32 with Sparsity | 20X throughput |

两个 A100 方案都带 "with Sparsity"，即都用到了下面的 2:4 结构化稀疏。

> [!warning] 易错点
> 第 2 行的基准是 V100 上普通 FP32 单元的运算，不是 V100 的 Tensor Core。所以 20X 是"Tensor Core（TF32）加上稀疏"相对普通 FP32 的提升，不能和第 1 行的 5X 直接比较。

## 2:4 结构化稀疏（2:4 Structured Sparsity）

神经网络的权重中有大量接近 0 的值。但如果随意剪掉这些值，非零元素的位置没有规律，硬件就很难利用。**2:4 结构化稀疏**（2:4 structured sparsity）规定，权重中每 4 个连续元素里恰好保留 2 个非零值（2 non-zero out of 4 entries）。稀疏度固定为 50%，而且分布规则，硬件可以按固定格式处理。[^s1p45]

从稠密权重到稀疏计算的流程如下：

1. **稠密训练**：先正常训练，得到稠密权重（Dense trained weights）。
2. **细粒度结构化剪枝**（Fine-grained structured pruning）：在每组 4 个权重中把 2 个置零（zero entry）。
3. **微调权重**（Fine-tune weights）：剪枝后再训练一轮，弥补精度损失。
4. **压缩**（Compress）：只存非零值（Non-zero data values）和它们在组内的位置索引（Indices），得到微调后的稀疏压缩权重。
5. **稀疏点积**：在 Sparse Tensor Core 中，选择器（Select）根据索引，从输入激活（Input activations）的每组 4 个元素中挑出与非零权重对应的 2 个，再与非零权重做点积（Dot-product），得到输出激活（Output activations）的一个元素。

```mermaid
flowchart LR
  D[稠密训练权重] --> P["细粒度结构化剪枝 2:4"]
  P --> F[微调权重]
  F --> C[压缩为非零值 + 索引]
  C --> S[Sparse Tensor Core 按索引选择输入激活]
  S --> O[点积得到输出激活]
```

![Ampere 2:4 结构化稀疏流程：稠密权重剪枝、压缩成非零值和索引，由稀疏 Tensor Core 按索引选择激活做点积](../assets/l11-ampere-2-4-sparsity.png)

图：每 4 个权重只保留 2 个非零值，压缩后存为非零数据和索引，稀疏 Tensor Core 用索引从输入激活中挑出对应元素做点积，计算量减半。

图中左侧两张神经网络示意图分别表示剪枝前后的连接。中间两个矩阵是剪枝前后的权重，白格表示 0。右上方的放大框是 Sparse Tensor Core：一行 8 个输入激活经过多路选择器，只剩 4 个参与乘法。

> [!info] 可视化资源
> [NVIDIA 技术博客：Ampere 架构中的 2:4 结构化稀疏](https://developer.nvidia.com/blog/structured-sparsity-in-the-nvidia-ampere-architecture-and-applications-in-search-engines)：看 Figure 1 中每 4 个元素保留 2 个非零值及压缩存储（值 + 索引），再看 Figure 2 的训练—剪枝—微调流程。

> [!note] 补充解释
> 每组 4 个元素中保留 2 个，所以每个非零值只需 2 bit 索引，就能记录它在组内的位置。参与乘法的元素减半，同样的乘法器每周期可以完成相当于两倍稠密元素的计算。这一结论按 2:4 的定义推出，讲义中没有写。

## 比特稀疏与相似 token 残差

讲者团队从事通用 GPU 架构研究，相关教材为《通用图形处理器设计——GPGPU 编程模型与架构原理》（清华大学出版社，ISBN 9787302604648）。[^s1p47] 下面整理该团队面向视觉大模型的 SynGPU 设计。

**动机**：基于视觉注意力的系统既处理静态图像任务（图像分类、目标检测），也处理视频序列任务（视频分割、动作识别）。注意力的计算复杂度随输入序列长度呈二次方增长，高分辨率和长视频又使序列更长，因此计算开销很高，成为性能瓶颈。[^s1p48]

**挑战 1**：视觉任务有局部相似性，相邻相似的图像块编码出的 token 也很接近。两个相似 token 相减得到的**残差向量**（residual vector）中，元素的数值远小于原向量，因此高位多为 0，表现出明显的**比特稀疏性**（bit sparsity）：一个数的二进制表示中大部分比特为 0。讲义的柱状图比较了 INT8 量化下不做 token 差分（INT8-w/o-token-diff）和做 token 差分（INT8-token-diff）时各模型（DeiT、TimeSformer、Motionformer、XViT 等）的比特稀疏度：差分后接近 80%，明显高于不差分时。现有计算核心按完整位宽做乘法，0 比特也照算，这部分稀疏性就浪费了。[^s1p49]

**思路**：GPU 内部有 CUDA Core 和 Tensor Core 两种计算核心。SynGPU 让二者并行工作，用 **CUDA Core 挖掘**比特稀疏（找相似 token、做减法、生成比特稀疏矩阵），用 **Tensor Core 加速**比特稀疏矩阵的乘法。论文为 Yuanzheng Yao, Zhuoran Song, "SynGPU: Synergizing CUDA and Bit-Serial Tensor Cores for Vision Transformer Acceleration on GPU", DAC'25。[^s1p49]

**算法**分为挖掘和恢复两部分：[^s1p50]

1. **挖掘稀疏性**：在 Token Matrix（$T_1,T_2,T_3,T_4,\dots$）中等间隔选取若干 token 作为关键 token（key token），组成参照列表。其余 token 按最小曼哈顿距离（Min Manhattan Distance）找到最相似的关键 token，自己与自己的距离记为 inf，并记入关键 token 映射（key token map）。再用相似 token 相减（similar token subtraction），例如 $\Delta T_2$、$\Delta T_4$，得到**比特稀疏矩阵**（Bit Sparse Matrix）。
2. **比特稀疏矩阵乘法**：用比特稀疏矩阵与权重相乘。关键 token 行得到输出 $O_1,O_3$，残差行得到 $\Delta O_2,\Delta O_4$，组成 Output $\Delta$Matrix。
3. **线性恢复**：矩阵乘法是线性运算，所以 $T_j = T_k + \Delta T_j$ 时，有 $O_j = O_k + \Delta O_j$。按参照列表依次相加（add），就能恢复完整的输出矩阵 $O_1,\dots,O_4$。

```mermaid
flowchart LR
  T[Token Matrix] --> K[等间隔选关键 token]
  K --> M[最小曼哈顿距离找相似 token]
  M --> S[相似 token 相减得比特稀疏矩阵]
  S --> X[比特稀疏矩阵乘法]
  X --> R[按参照列表相加恢复输出]
```

> [!example] 例：用 token 残差得到输出
> 设关键 token $T_1$，与它最相似的 token 为 $T_2$。
>
> 1. 计算残差 $\Delta T_2 = T_2 - T_1$，其元素都很小，二进制高位几乎全为 0。
> 2. 用权重矩阵 $W$ 计算 $O_1 = T_1 W$ 和 $\Delta O_2 = \Delta T_2\,W$。
> 3. 由线性性，$O_2 = T_2 W = (T_1+\Delta T_2)W = O_1 + \Delta O_2$。乘法的输入从 $T_2$ 换成了比特稀疏的 $\Delta T_2$。

## 位串行点积与浮点指数对齐

**衍生问题**：残差矩阵中，各元素有效的位数各不相同。数值小的元素只有少数几个 1 比特，数值大的元素 1 比特多。位宽不等的元素怎样高效相乘？[^s1p50]

讲义比较了两种点积方式：

- **并行点积**（parallel input）：每个元素的全部比特同时送入乘法器，按最大位宽计算，0 比特也占用硬件。
- **串行点积**（serial input，讲义标星号，为所选方案）：把 $a_i$ 编码成其 1 比特的位置序列，每拍取出每个 $a_i$ 的一个位置 $p$，把对应的 $b_i$ 左移 $p$ 位后送入移位累加器（Shift-and-Accumulate）。只有 1 比特需要计算，0 比特全部跳过。

> [!example] 例：讲义中的串行点积
> 图中 4 个元素的 1 比特位置为：$a_0=\{7,5,1,0\}$，$a_1=\{3,1\}$，$a_2=\{6,3,0\}$，$a_3=\{4,2,0\}$。所以 $a_0 = 2^7+2^5+2^1+2^0=163$。
>
> 1. 第 1 拍：分别取 $a_0,a_1,a_2,a_3$ 的位置 $0,1,0,0$，累加 $(b_0\ll0)+(b_1\ll1)+(b_2\ll0)+(b_3\ll0)$。
> 2. 第 2 拍：取位置 $1,3,3,2$。
> 3. 第 3 拍：$a_1$ 已经用完，只取 $a_0,a_2,a_3$ 的位置 $5,6,4$。
> 4. 第 4 拍：只剩 $a_0$ 的位置 $7$。
>
> 共 4 拍，等于含 1 比特最多的元素 $a_0$ 的 1 比特个数。按 8 位逐位串行计算则需要 8 拍。

**新问题**：上面的移位累加只对定点数成立。浮点向量中各元素的指数不同，同一个移位量对不同元素代表不同的权重，所以传统串行点积不能直接用于浮点计算。[^s1p50]

**浮点指数对齐算法**（exponent alignment）：先找出向量中最大的指数 $E_m$，计算每个元素与它的差 $\Delta E_i = E_m - E_i$。再把每个元素的尾数（含隐藏位 1）右移 $\Delta E_i$ 位，放进扩展的 16 位尾数（Extended 16-bit mantissa）。对齐后所有元素共享指数 $E_m$，浮点点积就变成了定点点积。超出 16 位的低位被丢弃（discard）。[^s1p50]

> [!example] 例：讲义中的 4 个 FP16 数对齐（10 位尾数）
> | 数值 | 规格化形式 | $E_i$ | $\Delta E_i=E_m-E_i$ |
> | --- | --- | --- | --- |
> | 10.625 | $1.010101_2\times2^3$ | 3 | 2 |
> | 1.625 | $1.101_2\times2^0$ | 0 | 5 |
> | 0.65 | $1.0100110011_2\times2^{-1}$ | $-1$ | 6 |
> | 58.125 | $1.11010001_2\times2^5$ | 5（即 $E_m$） | 0 |
>
> 1. 最大指数为 58.125 的 $E_3=5$，所以 $E_m=5$。
> 2. 各尾数（连同隐藏位）分别右移 2、5、6、0 位，放进 16 位扩展尾数。
> 3. 0.65 的有效位共 $1+10=11$ 位，右移 6 位后占 17 位，比 16 位多 1 位，最低位的 1 被丢弃。这是对齐带来的唯一精度损失。

对齐后的点积写成[^s1p50]

$$
dp = \sum_{i=0}^{k}\sum_{j=0}^{l} 2^{E_m^a+E_m^b}\times\left[M_i^b \ll \left(I_j-\Delta E^a-\Delta E^b\right)\right]
$$

下面的符号含义根据讲义的图推断，讲义本身没有逐一定义：

- $dp$ 为点积结果；
- $E_m^a$、$E_m^b$ 是向量 $a$、$b$ 各自的最大指数，提到求和号外作为公共尺度；
- $M_i^b$ 是 $b$ 的第 $i$ 个元素的尾数；
- $I_j$ 是 $a_i$ 尾数中第 $j$ 个 1 比特的位置（位串行编码）；
- $\Delta E^a$、$\Delta E^b$ 是该对元素相对各自最大指数的差，用来修正移位量；
- $k$、$l$ 分别是元素个数和 1 比特个数的上界。

这样，每一项只需要一次移位和一次加法，不再需要浮点乘法器。

> [!warning] 易错点
> 指数对齐要以最大指数为基准，把小数的尾数**右移**。如果以最小指数为基准，大数就得左移，位宽会溢出。右移丢掉的只是小数的最低位，误差最小。

## SynGPU 的 Tensor Core 设计

**挑战 2**：讲义统计了 Tensor Core 运行期间的两项数据。[^s1p51]

- (a) **寄存器带宽占用率**：Tensor Core 占 91.6%，另外两块分别为 1.2% 和 7.2%。
- (b) **计算单元活跃度**：Others 53.3%，Tensor Core 43.8%，CUDA Core 只有 2.9%，几乎没有工作。

原因是 CUDA Core 和 Tensor Core 共用寄存器文件，二者因寄存器文件带宽冲突而不能并行，计算资源被浪费。SynGPU 的分工恰好要求 CUDA Core 挖掘稀疏、Tensor Core 同时做乘法，所以必须先解决这一冲突。寄存器 bank 冲突的一般机制见[存储层次与寄存器文件](06-memory-hierarchy-and-register-file.md)。

**思路：数据重映射**（data remapping）。扩大 Tensor Core 内部的缓存容量，把单次运算的矩阵维度从 $16\times16\times8$ 扩展到 $16\times16\times32$。这样 Tensor Core 内部的数据复用率提高，对寄存器文件的压力减小，空出的带宽留给 CUDA Core 读取。[^s1p51]

讲义的映射图对比了两种方案：

| 方案 | 缓冲中的数据 | 寄存器文件访问 | DP Units |
| --- | --- | --- | --- |
| Ampere Tensor Core Mapping | 每步只存一对块，依次为 $A_0,B_0$ → $A_1,B_0$ → $A_2,B_1$ → …… | 流水线式访问，每一步都要读（repeated read），写回 $A_1\times B_1$ 等结果，寄存器文件被占满 | 第 1 步 idle，之后每步算一个块积，如 $A_0\times B_0$ |
| SynGPU Tensor Core Mapping | 一次装入 $A_0,A_1$ 和 $B_0,B_1$（$B$ 宽 32） | 只在第 1 步读入，之后 Register File: Idle | 第 1 步 idle，之后每步同时算 $A_0\times B_0$ 和 $A_1\times B_1$ 等多个块积 |

![左面板为 Tensor Core 占用寄存器带宽的饼图，右面板为 Ampere 与 SynGPU 的 Tensor Core 数据映射对比](../assets/l11-syngpu-register-bandwidth.png)

图：Tensor Core 运行时占用 $91.6\%$ 的寄存器带宽，CUDA Core 几乎闲置；SynGPU 通过数据重映射把单次运算从 16x16x8 扩到 16x16x32，提高 Tensor Core 内部复用，空出寄存器文件给 CUDA Core 读取。

图左是寄存器占用率和活跃度两张饼图。图右上是 Ampere 的映射，TC 流水线式访问使寄存器文件占满；图右下是 SynGPU 的映射，TC 内部复用数据，寄存器文件空闲。

**位串行 Tensor Core 与数据重排**：讲义给出两项设计，用来提高比特稀疏的利用率。[^s1p52]

1. **浮点预处理模块**（Floating-point Pre-processor）：按前述指数对齐算法预处理浮点元素。unpack 拆出指数和尾数；find $E_{\max}$ 求最大指数，存入 $E_m$ Buffer；Exp-Align 模块用减法器求各元素的 $\Delta E_0,\Delta E_1,\dots,\Delta E_m$，存入 $E_i$ Buffer；尾数存入 $M_A$ Buffer。
2. **串行点积阵列**（Bit-Serial DP，BSDP）：取代浮点乘法器，把乘法转成移位加法，并跳过冗余的 0 比特。每个 BSDP unit 由移位器（Shifter）、加法器（Adder）和重新打包单元（Repackager）组成，从 A Buffer、B Buffer 取数，结果写入 Accumulate Buffer。

**数据重排**（rearrangement）：位串行方式下，一批元素同时计算，这一批要等含 1 比特最多的元素算完才能结束，所以单块矩阵的计算时间由含比特 1 最多的元素决定。如果一批中混有一个比特稠密的元素，其他稀疏元素就要陪着等。重排的做法是按每个元素含 1 的个数排序，把比特稀疏（bit sparse）的元素排在同一批次，比特稠密（bit dense）的元素排在另一批次，同时记录索引列表（Index Lists，图中为 $1,2,4,6,7,0,3,5$），并按相同顺序重排 $b$ 向量（reorder）。稀疏批次能提前结束，从而得到加速（speed up）。[^s1p52]

> [!example] 例：重排为什么能加速
> 设一个块含 8 个元素，其中 4 个各有 1 个 1 比特，另 4 个各有 4 个 1 比特，并且每批只能同时处理 4 个元素。
>
> 1. **不重排**：每批各混入 2 个稀疏元素和 2 个稠密元素，两批都要 4 拍，共 8 拍。
> 2. **重排后**：稀疏批 1 拍，稠密批 4 拍，共 5 拍。
>
> 这个数值例子是为说明原理构造的，讲义只给出了示意图。

**架构总览**：[^s1p53]

- **Tensor Core 模块**有两组串行点积阵列（Group0、Group1）。每组有自己的 B Buffer、BSDP Unit Array 和 Acc Buffer，两组共享一个 A Buffer（A 矩阵缓存）。
- **预处理**：浮点预处理模块、重排模块（Rearrangement Module，含 Idx Buffer）和串行编码器（Bit-Serial Encoder）在数据进入阵列前先做预处理。
- **数据来源与写回**：数据经 Operand Bus 1/2/3 从寄存器文件读入，由分发器（Distributor）按 FP/INT 分别送到 A Matrix 和 B Matrix 通路，结果经 Write Back 写回。

```mermaid
flowchart LR
  RF[Register File] --> OB[Operand Bus]
  OB --> FP[浮点预处理模块]
  FP --> RM[重排模块]
  RM --> BE[串行编码器]
  BE --> A[共享 A Buffer]
  OB --> B[各组 B Buffer]
  A --> G[两组 BSDP Unit Array]
  B --> G
  G --> ACC[Acc Buffer] --> WB[Write Back]
```

## SynGPU 的评估结果

**面积与功耗**：[^s1p54]

| 模块 | 子部件（面积 $\text{mm}^2$ / 功耗 W） | 合计面积 ($\text{mm}^2$) | 面积占比 | 合计功耗 (W) |
| --- | --- | --- | --- | --- |
| BSDP Array | 16×16 Bit-Serial DP Units 0.9306 / 0.3000；1.25 KB A Buffer 0.0516 / 0.0358；1 KB B Buffer 0.0233 / 0.0269；2 KB Acc Buffer 0.0857 / 0.1835 | 1.0913 | 96.45% | 0.5462 |
| Floating-point Pre-processor | FindExpMax 0.0006 / 0.0013；Exp-align 0.0003 / 0.0008；0.3 KB Ma Buffer 0.0138 / 0.1813；0.15 KB Exp Buffer 0.0069 / 0.1813 | 0.0216 | 1.91% | 0.3647 |
| Bit-Serial Encoder | — | 0.0019 | 0.16% | 0.0430 |
| Rearrangement Module | Comparators and selectors 0.0098 / 0.0225；0.15 KB IdxList Buffer 0.0069 / 0.1813 | 0.0167 | 1.48% | 0.2039 |

结论是面积几乎全部用在计算阵列上，为利用比特稀疏而增加的预处理、编码和重排模块合计只占约 3.55% 的面积。

**计算密度**（Compute Performance of A100 and SynGPU）：[^s1p54]

| 设备 | 峰值性能 | 每 SM 面积 | 计算密度 | 能效 |
| --- | --- | --- | --- | --- |
| A100-FP | 312 TFLOPS | 0.98 $\text{mm}^2$ | 2.96 TFLOPS/$\text{mm}^2$ | 2.98 TFLOPS/W |
| A100-INT8 | 624 TOPS | 0.98 $\text{mm}^2$ | 5.93 TOPS/$\text{mm}^2$ | 5.96 TOPS/W |
| SynGPU-FP | 901 TFLOPS | 1.13 $\text{mm}^2$ | 7.37 TFLOPS/$\text{mm}^2$ | 7.69 TFLOPS/W |
| SynGPU-INT8 | 2761 TOPS | 1.13 $\text{mm}^2$ | 22.60 TOPS/$\text{mm}^2$ | 23.57 TOPS/W |

SynGPU 的每 SM 面积从 0.98 $\text{mm}^2$ 增至 1.13 $\text{mm}^2$，增加约 15%，但浮点计算密度约为 A100 的 $7.37/2.96\approx2.5$ 倍，INT8 约为 $22.60/5.93\approx3.8$ 倍。

**加速比与能效比**：柱状图以 A100-INT8 为基准（1.0），在 DeiT（tiny/small/base, ImageNet）、TimeSformer、Motionformer（base/HR/L，k400/ssv2）和 XViT（k400/ssv2）等模型上比较 A100-INT8、SynGPU-INT8-w/o-rearrangement 和 SynGPU-INT8 三种配置。不做重排时，加速比约为 2 倍；加上重排后，多数模型的加速比在 3 到 4.5 倍之间，能效比在 2.3 到 3.2 倍之间。重排在比特稀疏之上又带来了一层收益。[^s1p54]

> [!question]- 自测：某 FP16 向量为 $\{6.0,\ 0.75,\ 24.0\}$，做指数对齐时各尾数右移多少位？
> $6.0=1.1_2\times2^2$，$0.75=1.1_2\times2^{-1}$，$24.0=1.1_2\times2^4$，所以 $E_m=4$，三者分别右移 $\Delta E=2,\ 5,\ 0$ 位。基准取最大指数，所以只会右移，不会溢出高位。

> [!question]- 自测：一批 4 个 8 位整数为 $a=\{0000\,0011_2,\ 1011\,0110_2,\ 0000\,0100_2,\ 0001\,0000_2\}$，用位串行点积需要几拍？如果把第 2 个元素换成 $0000\,0010_2$ 呢？
> 拍数等于这一批中 1 比特个数的最大值。原来各元素分别有 2、5、1、1 个 1，需要 5 拍。替换后最多 2 个 1，只需 2 拍。这正是 SynGPU 要把比特稠密的元素重排到同一批次的原因：一个稠密元素会拖慢整批。

> [!question]- 自测：为什么 SynGPU 不能直接让 CUDA Core 和 Ampere 式的 Tensor Core 并行工作，而要改成 $16\times16\times32$ 的映射？
> 因为 Ampere 式映射每一步都要从寄存器文件重新读块，Tensor Core 占了 91.6% 的寄存器带宽，CUDA Core 读不到操作数，活跃度只有 2.9%。扩大 Tensor Core 内部缓冲、一次装入更多的 $A$、$B$ 块并在内部复用后，寄存器文件在后续步骤中空闲，带宽才能留给 CUDA Core 挖掘比特稀疏。

> [!info]- 来源
> - L11-Guest-Lecture.pdf：PDF p.43–45, 47–54

[^s1p43]: L11-Guest-Lecture.pdf-PDF p.43
[^s1p44]: L11-Guest-Lecture.pdf-PDF p.44
[^s1p45]: L11-Guest-Lecture.pdf-PDF p.45
[^s1p47]: L11-Guest-Lecture.pdf-PDF p.47
[^s1p48]: L11-Guest-Lecture.pdf-PDF p.48
[^s1p49]: L11-Guest-Lecture.pdf-PDF p.49
[^s1p50]: L11-Guest-Lecture.pdf-PDF p.50
[^s1p51]: L11-Guest-Lecture.pdf-PDF p.51
[^s1p52]: L11-Guest-Lecture.pdf-PDF p.52
[^s1p53]: L11-Guest-Lecture.pdf-PDF p.53
[^s1p54]: L11-Guest-Lecture.pdf-PDF p.54

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：06 存储层次与寄存器文件](06-memory-hierarchy-and-register-file.md) · [下一节：08 缓存配置与数据预取](08-cache-configuration-and-prefetching.md)
