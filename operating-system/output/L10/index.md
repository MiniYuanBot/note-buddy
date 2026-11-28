---
schema_version: 1
type: "lecture-index"
title: "L10 虚拟页式存储管理"
aliases: ["L10 虚拟页式存储管理"]
course: "os"
lecture: "L10"
excerpt: "操作系统 L10 虚拟页式存储管理"
tags: ["操作系统"]
---

# L10 虚拟页式存储管理

[课程目录](../index.md)

L09 把进程所需的内存抽象成地址空间；本讲让地址空间彻底摆脱物理内存大小的限制，回答三个问题：虚存为什么存在、硬件如何借助页表和 TLB 把虚拟地址变成物理地址、页面不在内存时操作系统怎样处理。路线是：虚存的目标与术语（01–02）→ 虚拟页式与调页策略（03）→ 页表项与页表结构（04–05）→ 硬件地址转换、Page Fault 与 TLB（06–07）→ 缺页处理与驻留集（08）。需要先掌握 L09 的页式管理与地址重定位、L03 中 fault 与 trap 的区别，以及 ICS 中 cache 与地址转换的基础。

## 章节导航

- [01 从地址空间到虚存](chapters/01-from-address-space-to-virtual-memory.md)：由地址空间抽象走向虚存，算出 $2^{48}$ 并明确三大目标
- [02 存储体系与虚存术语](chapters/02-memory-hierarchy-and-virtual-memory-terms.md)：虚存建在存储体系上；四术语辨析与零页面装入
- [03 虚拟页式与调页机制](chapters/03-virtual-paging-and-fetch-mechanism.md)：请求调页为主、预先调页为辅；三策略与 8196→24580
- [04 页表项设计](chapters/04-page-table-entry-design.md)：PTE 大小与 P、A、D、R/W、U/S、XD 等控制位
- [05 多级页表与反转页表](chapters/05-multilevel-and-inverted-page-tables.md)：单级页表需 512 个连续页，多级页表与反转页表破局
- [06 地址转换与页错误](chapters/06-address-translation-and-page-faults.md)：三种情况触发 Page Fault，处理后重新执行原指令
- [07 快表 TLB](chapters/07-translation-lookaside-buffer.md)：TLB 并行查找加速转换，PCID/ASID 免去切换刷新
- [08 缺页处理与驻留集](chapters/08-page-fault-handling-and-resident-set.md)：缺页处理流程、空闲页框库存与驻留集分配

## 本讲小结

全讲围绕一次访存展开：虚拟地址空间决定“能有多大”，页表项和页表结构决定“怎么查、占多少空间”，TLB 决定“查得多快”，Page Fault 与缺页处理决定“查不到时怎么办”，驻留集和空闲页框库存则把问题交给下一讲的页面置换。

```mermaid
flowchart TD
  A["虚拟地址空间（vm_area 描述，零页面装入）"] --> B["CPU 发出虚拟地址"]
  B --> C{"MMU 查 TLB（PCID/ASID 匹配）"}
  C -->|"hit"| P["物理地址 → cache → 内存"]
  C -->|"miss"| D{"从 CR3 起查多级页表"}
  D -->|"PTE 有效且权限符合"| P
  D -->|"P=0、非法或被保护"| F["硬件产生 Page Fault"]
  F --> G["OS 页面错误服务程序"]
  G -->|"缺页"| H["取磁盘地址、找页框、DMA 调入、改 PTE"]
  H -->|"重新执行原指令"| B
  H -.->|"页框紧张"| R["驻留集与空闲页框库存（L11 置换）"]
```

### 核心公式

| 公式 | 含义与典型值 |
|---|---|
| $n = L\log_2\frac{P}{E} + \log_2 P$ | 虚拟地址位数（$L$ 级数、$P$ 页大小、$E$ 页表项大小）；x86-64：$4\times9+12=48$ |
| $\text{物理地址} = \text{页框号}\times P + \text{页内偏移}$ | 二进制上就是拼接；例：$6\times4096+4=24580$ |
| $\text{页表页数} = \dfrac{S/P}{P/E}$ | $S$ 为要映射的空间大小；32 位用户空间：$2^{31}/2^{12}/2^{10}=512$ |
| $\text{无 TLB 时每次访存的内存访问次数} = L + 1$ | 单级页表 2 次，四级页表 5 次 |

## 不确定事项

- Linux mm_struct/vm_area_struct/PGD 图、hello world 装入文字、ICS 的 Core i7 第 4 级 PTE 与 TLB 规格图、fault/trap 返回表均未包含在讲稿中，相关内容只能依据口述转写整理，无对应原图
- Core i7 TLB 规格（L1 d-TLB 64、i-TLB 128、L2 统一 512 项）依据 ASR 口述，“一块加一起 512 个”理解为 L2 统一 TLB
- ASID 所属体系结构口述 ASR 不清（“with five AMD”），笔记按通行说法写为 ARM、RISC-V、MIPS 等并标为补充解释
- “每进程页表至少一二十页”的估计来自含糊的口述（“十页…二三十页”），仅作量级参考

> [!info]- 来源
> - slides06.pdf：PDF p.1–30, 85
> - L10.docx：DOCX body 1–247
