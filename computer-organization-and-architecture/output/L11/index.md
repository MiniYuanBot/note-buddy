---
schema_version: 1
type: "lecture-index"
title: "L11 GPU 体系架构"
aliases: ["L11 GPU 体系架构"]
course: "coa"
lecture: "L11"
excerpt: "计算机组织与体系结构 L11 GPU 体系架构"
tags: ["计算机组织与体系结构"]
---

# L11 GPU 体系架构

[课程目录](../index.md)

GPU 的算力和访存带宽比同期 CPU 高出两个数量级，本讲回答它靠什么结构做到这一点：先从图形流水线看 GPU 为何天生追求吞吐，再经 CUDA 的 host/device 分工进入 Fermi 的 SM 内部，依次拆解 Warp 与零开销调度、GPGPU 流水线与线程分支、线程块调度、倒金字塔存储层次与寄存器文件 bank 冲突。之后依据讲义整理 Volta/Ampere 的 Tensor Core、2:4 稀疏与 SynGPU，最后一章是课后 Lab 3 讲评中的缓存容量配置与数据预取。阅读前应熟悉流水线与冒险（L02–L03）、记分牌（L05）、缓存（L06）和 DRAM 的 bank 与行缓冲（L08）。

## 章节导航

- [01 GPU 与图形流水线](chapters/01-gpu-and-graphics-pipeline.md)：GPU 算力优势与图形流水线四阶段
- [02 从图形到通用计算](chapters/02-from-graphics-to-gpgpu.md)：GPGPU 由来、host/device 分工与 Fermi SM
- [03 Warp 与零开销调度](chapters/03-warps-and-zero-overhead-scheduling.md)：Warp 计数与零开销切换隐藏访存延迟
- [04 GPGPU 流水线与线程分支](chapters/04-gpgpu-pipeline-and-divergence.md)：GPGPU 流水线、线程分支、RR/GTO 与记分牌
- [05 线程块调度](chapters/05-thread-block-scheduling.md)：线程块调度：负载均衡、bank 并行、预取与抢占
- [06 存储层次与寄存器文件](chapters/06-memory-hierarchy-and-register-file.md)：倒金字塔存储、寄存器与共享存储 bank 冲突
- [07 Tensor Core 与 SynGPU](chapters/07-tensor-core-and-syngpu.md)：Tensor Core、2:4 稀疏与 SynGPU 比特稀疏
- [08 缓存配置与数据预取](chapters/08-cache-configuration-and-prefetching.md)：缓存容量配置、RFO 与 delta 及时预取

## 本讲小结

### 概念地图

整讲围绕一条主线：GPU 用海量线程换吞吐，所有结构设计都在回答“怎样让海量计算单元一直有活干、有数用”。

```mermaid
flowchart TD
  G["图形流水线：吞吐至上、海量线程"] --> P["GPGPU：去掉图形部件，堆计算单元"]
  P --> SM["SM：32 Core + 共享寄存器文件、L1/共享存储"]
  SM --> W["Warp：32 线程为调度单位"]
  W --> Z["零开销 Warp 切换隐藏访存延迟"]
  Z --> SB["轻量记分牌：只查 RAW/WAW"]
  W --> D["线程分支：SIMT 堆栈串行执行各路径"]
  SM --> TB["线程块调度：负载均衡、bank 并行、L1 抖动"]
  Z --> RF["大寄存器文件：倒金字塔存储"]
  RF --> BC["多 bank 单端口：bank 冲突与操作数收集器"]
  RF --> TC["Tensor Core 抢占寄存器带宽：SynGPU 数据重映射"]
  TB --> PF["预取：预取感知调度与 delta 及时预取"]
```

### 性能问题的定位

| 现象 | 根因 | 对策 | 章节 |
| --- | --- | --- | --- |
| 计算单元空等数据 | SM 上可切换的 Warp 太少 | 声明远多于计算单元的线程 | [Warp 与零开销调度](chapters/03-warps-and-zero-overhead-scheduling.md) |
| Warp 内通道空转 | 同一 Warp 内条件不一致，线程分支 | 让条件以 Warp 为单位一致 | [GPGPU 流水线与线程分支](chapters/04-gpgpu-pipeline-and-divergence.md) |
| 部分 SM 空闲 | TB 快慢不一，同步等最慢的 SM | 按执行时间而非 TB 个数均衡 | [线程块调度](chapters/05-thread-block-scheduling.md) |
| DRAM 带宽用不满或行缓冲命中低 | TB 组合使 bank 并行与行局部性此消彼长 | 预取感知调度 | [线程块调度](chapters/05-thread-block-scheduling.md) |
| 读操作数多花周期 | 寄存器或共享存储同一 bank 不同行 | 错开 bank、操作数收集器、padding | [存储层次与寄存器文件](chapters/06-memory-hierarchy-and-register-file.md) |
| 预取数据来得太晚 | 只学相邻 delta，没计入加载延迟 | 用 $t_{\rm req}-L$ 倒推训练 delta | [缓存配置与数据预取](chapters/08-cache-configuration-and-prefetching.md) |

### 核心公式

| 公式 | 含义 | 章节 |
| --- | --- | --- |
| $C_{\rm pixel} = \sum_{i=1}^{n} a_i C_i$ | 抗锯齿：按面积比例 $a_i$ 加权各图元颜色 $C_i$ | [GPU 与图形流水线](chapters/01-gpu-and-graphics-pipeline.md) |
| $N_{\rm warp} = N_{\rm TB} \times \frac{N_{\rm thread}}{32}$ | SM 上的 Warp 数，如 $3 \times \frac{256}{32} = 24$ | [Warp 与零开销调度](chapters/03-warps-and-zero-overhead-scheduling.md) |
| $b = A \bmod 32$，行号 $= \lfloor A/32 \rfloor$ | 共享存储字地址 $A$ 所在 bank 与行；同 bank 不同行才冲突 | [存储层次与寄存器文件](chapters/06-memory-hierarchy-and-register-file.md) |
| $N_{\rm demand\ miss} = N_{\rm load\ miss} + N_{\rm RFO\ miss}$ | 需求缺失包含写回 L1D 写缺失时的 RFO | [缓存配置与数据预取](chapters/08-cache-configuration-and-prefetching.md) |
| $t_{\rm ideal} = t_{\rm req} - L$ | 及时预取：由加载延迟 $L$ 倒推理想预取时刻 | [缓存配置与数据预取](chapters/08-cache-configuration-and-prefetching.md) |

## 不确定事项

- section-1：p5 的加速比由讲义给出的完成时间换算得到，per-core GFLOPS 由 p3 数字相除得到，均非讲义直接给出。
- section-4：活跃掩码的位序（左→右对应线程 0–3）、SIMT 堆栈逐步过程、GTO 中“oldest”的含义和 6 比特依赖掩码的逐位解释都是补充推断，讲义未逐一说明。
- section-5：p34 最后两幅子图都标为 (c)，按两个阶段理解；(a)(b) 行缓存局部性强弱的原因由分块图推断；p35 灰/白方框和区间 T 的含义讲义未说明。
- section-6：p36 柱状图各代片上存储量为目测；“A100 L1 高达 10 MB”照录讲义，与 p44 每 SM 192 KB 只能按整芯片量级理解；RFC 补充解释所引 Gebhart 等 ISCA 2011 论文不属于课堂内容。
- section-6：共享存储图 (a)(d) 中线程到地址的具体连线难以从图上精确辨认，正文只写了冲突与否的结论。
- section-7：p50 位串行点积公式的符号含义、p54 加速比（约 3–4.5 倍）与能效比（约 2.3–3.2 倍）区间均从图中读出或推断。
- section-8：所复现论文的名称转写未给出（未补写）；“按页索引的表”由 ASR“配置表”推断；转写说缓存访问分四种情形，实际只展开三种加 fill 区分。

> [!info]- 来源
> - L11-Guest-Lecture.pdf：PDF p.3–45, 47–54
> - L11.docx：DOCX body 1–350
