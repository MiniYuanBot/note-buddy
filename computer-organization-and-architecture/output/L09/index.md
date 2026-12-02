---
schema_version: 1
type: "lecture-index"
title: "L09 多处理器与一致性"
aliases: ["L09 多处理器与一致性"]
course: "coa"
lecture: "L09"
excerpt: "计算机组织与体系结构 L09 多处理器与一致性"
tags: ["计算机组织与体系结构"]
---

# L09 多处理器与一致性

[课程目录](../index.md)

单核主频与功耗见顶后，性能提升转向数据级并行与多处理器；而多个处理器共享内存、各自持有缓存，又带来“访存顺序”和“副本一致”两类正确性问题。本讲先用 Flynn 分类和 GPU 的 SIMT 模型建立并行计算的框架，再从 UMA/NUMA 与两个代码例子引出内存一致性与缓存一致性的区别；随后沿“软硬件契约”一线讲 SC、TSO 与 PSO/RMO/WC，沿“硬件协议”一线讲总线监听、MESI 及其变体、多级缓存与目录式协议，最后以 Intel 的 CBox/CHA 和设计考量收尾。阅读前需要掌握 L03–L05 的流水线、多发射与乱序执行，L06 的缓存组织与写直达/写回策略，以及 L08 中集成在 CPU 内的内存控制器。

## 章节导航

- [01 并行计算与 Flynn 分类](chapters/01-parallel-computing-flynn-taxonomy.md)：串行到并行、Flynn 四类与 SISD 判定
- [02 GPU 的 SIMT 执行模型](chapters/02-gpu-simt-execution-model.md)：在途字节、并发与并行及 A100 warp
- [03 多处理器与共享内存挑战](chapters/03-multiprocessor-shared-memory-challenges.md)：多核动机、UMA/NUMA 与两类一致性问题
- [04 内存一致性模型与 SC](chapters/04-memory-consistency-model-sc.md)：扩散问题、一致性模型契约与 SC 判定
- [05 TSO 与松弛一致性模型](chapters/05-tso-relaxed-consistency-models.md)：TSO 写缓冲与 bypass，PSO/RMO/WC 重排
- [06 总线监听与 MESI 协议](chapters/06-bus-snooping-mesi-protocol.md)：总线监听、VI 协议与 MESI 全部转换
- [07 协议变体与多级缓存](chapters/07-coherence-protocol-variants-multilevel.md)：四种协议变体的取舍与 snoop filter
- [08 目录式一致性与工业实例](chapters/08-directory-coherence-case-studies.md)：目录与分布式目录流程，CBox 到 CHA

## 本讲小结

### 概念地图

```mermaid
flowchart TD
  A["单核瓶颈：主频与功耗停滞"] --> B["并行计算与 Flynn 分类"]
  B --> C["SIMD / GPU SIMT：海量线程掩盖延迟"]
  B --> D["MIMD 多处理器：共享内存 + 私有缓存"]
  D --> E["内存一致性：所有地址的全局顺序"]
  D --> F["缓存一致性：同一缓存块的局部顺序"]
  E --> G["一致性模型契约：SC、TSO、PSO、RMO、WC"]
  F --> H["总线监听：VI 与 MESI"]
  H --> I["变体 MEI/MSI/MOESI/MESIF 与 snoop filter"]
  H --> J["监听不可扩展：目录与分布式目录"]
  J --> K["Intel：CBox（环形）到 CHA（mesh）"]
```

两条主线在 MIMD 处分叉：内存一致性有“模型”，是硬件对软件的承诺，模型越严格硬件越慢、越松散程序员越易出错；缓存一致性没有“模型”，由硬件协议保证每个块的副本最终一致，状态越多通信越省但协议越复杂。

### 问题归类速查

| 观察到的现象 | 属于哪类问题 | 判断或解决手段 | 详见 |
| --- | --- | --- | --- |
| 另一核看到两次写（不同地址）的先后与程序序相反 | 内存一致性 | 查模型允许哪些重排（SC/TSO/PSO/RMO 表），必要时加 fence | [TSO 与松弛一致性模型](chapters/05-tso-relaxed-consistency-models.md) |
| 两个核写后读对方变量，结果 $r1=r2=0$ | 内存一致性 | SC 下不可能；TSO 因 store→load 重排而允许 | [内存一致性模型与 SC](chapters/04-memory-consistency-model-sc.md) |
| 同一地址在不同缓存中读到不同值 | 缓存一致性 | 块状态 + 总线监听，按 MESI 转换推演 | [总线监听与 MESI 协议](chapters/06-bus-snooping-mesi-protocol.md) |
| 多个共享者重复回送同一数据，或 M 块被读时频繁写回内存 | 协议效率 | MESIF 的 F 态；MOESI 的 O 态 | [协议变体与多级缓存](chapters/07-coherence-protocol-variants-multilevel.md) |
| 总线上接入超过约 8 个核，争用与信号衰减 | 可扩展性 | 目录式 / 分布式目录（home 节点） | [目录式一致性与工业实例](chapters/08-directory-coherence-case-studies.md) |

### 核心公式

| 公式 | 含义 | 典型数值 |
| --- | --- | --- |
| $D = B \times L$ | 占满内存总线所需的在途字节数（$B$ 带宽，$L$ 延迟） | $131\,\text{GB/s} \times 89\,\text{ns} \approx 11659\,\text{B}$ |
| $U = 16 / D$ | 串行 AXPY 每次只有 16 字节在途时的内存利用率 | $16/11659 \approx 0.14\%$ |
| $D / 16$ | 占满总线需要同时在途的请求数（或线程数） | $\approx 729$ |
| $64 \times 32 = 2048$ | A100 每个 SM 可驻留的线程数（64 个 warp，每 warp 32 线程） | 全卡 $108 \times 2048 \approx 22$ 万 |
| $\frac{512}{64} = 8$ | AVX-512 一条指令可同时处理的 64 位数据个数 | 理论加速 8 倍 |
| $1 + N$ 位/块 | 目录项：1 个 modified 位 + $N$ 个处理器各 1 个 presence 位 | $N=64$、64 B 块时开销 $\frac{65}{512} \approx 12.7\%$ |

## 不确定事项

- A100 每个 SM 同时执行的 warp 数：课堂口径为 1 个 warp（全卡 $108\times32$ 线程），课上播放的讲解视频说 64 个 warp 中每 4 个可并发（$108\times4\times32$）；笔记并列两种说法，未判定。
- SC 开关模型图（s2p27）中各处理器两次访存的先后：讲解称 P0 先 Write0 后 Read1，但图中堆叠方向无法确认，笔记只写“按程序序依次发出”。
- MESI 写缺失与捕获 BusRdX(S) 的数据来源、以及 S --BusRdX/Flush*--> I 均按讲义版本书写；其他教材的 MESI 变体（如 S 态写不再供数）与此不同。
- Haswell 页（s2p78）结构图渲染为空白，核、L3 slice、CBox 与环形总线的具体连接仅依据页面文字层与转写整理。

> [!info]- 来源
> - L09-multiprocessor.pdf：PDF p.2–81, 83
> - L09.docx：DOCX body 1–391
