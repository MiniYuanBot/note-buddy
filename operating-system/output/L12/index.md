---
schema_version: 1
type: "lecture-index"
title: "L12 Windows 虚存管理实例"
aliases: ["L12 Windows 虚存管理实例"]
course: "os"
lecture: "L12"
excerpt: "操作系统 L12 Windows 虚存管理实例"
tags: ["操作系统"]
---

# L12 Windows 虚存管理实例

[课程目录](../index.md)

前两讲建立了虚存的原理：页表与 TLB、缺页处理、置换算法与页缓冲。本讲以 32 位 x86 上的 Windows 为实例，先看硬件提供的段页式机制，再看内存管理器与地址空间布局、缺页异常处理和页目录自映射，然后是工作集修整、用户空间的三种分配方式和页框号数据库，最后以写时复制和虚存总结收尾。阅读前应熟悉 L10「04 页表项设计」「05 多级页表与反转页表」中的两级页表与 PTE 字段、L11「07 清除策略与页缓冲」，以及 L03「04 x86 中断支持」中的中断描述符表。

## 章节导航

- [01 x86虚存硬件机制](chapters/01-x86-virtual-memory-hardware.md)：段页式寻址、单段平坦模型与 CR0/CR2/CR3
- [02 内存管理器与地址空间](chapters/02-windows-memory-manager-and-address-space.md)：内存管理器组成、系统线程与 2G/2G 布局
- [03 缺页异常处理](chapters/03-windows-page-fault-handling.md)：六类无效 PTE 与缺页处理的软硬件分工
- [04 页目录自映射机制](chapters/04-page-directory-self-mapping.md)：PD[0x300] 自映射与 PTE 地址计算宏
- [05 Windows工作集](chapters/05-windows-working-set.md)：工作集即驻留集，阈值触发工作集修整
- [06 用户空间内存分配](chapters/06-user-space-memory-allocation.md)：保留/提交与 VAD、区域对象、内存堆
- [07 页框号数据库](chapters/07-physical-memory-and-pfn-database.md)：PFN 数据库、七种页框状态及其转换
- [08 写时复制与虚存回顾](chapters/08-copy-on-write-and-vm-review.md)：写时复制收尾，回看虚存的融合与目标

## 本讲小结

本讲各章都可以挂在“一次缺页”这条主线上：硬件负责发现并报告，软件靠自映射找到 PTE，再按无效 PTE 的类型查 VAD、PFN 数据库或做写时复制；后台线程则提前准备好空闲页框，让大多数缺页不必等待置换。

```mermaid
flowchart LR
  HW["x86 硬件：单段平坦模型、两级页表、CR2/CR3"] --> PF["缺页异常：0xE、CR2、KiTrap0E（硬件）"]
  PF --> MAF["MmAccessFault（软件）"]
  MAF --> SM["自映射：由 CR2 算出 PDE/PTE 虚地址"]
  MAF --> INV["判定六类无效 PTE"]
  INV --> VAD["VAD：区域是否保留/提交"]
  INV --> PFN["PFN 数据库：后备/修改页可软缺页"]
  INV --> COW["写时复制：复制一页并改映射"]
  BSM["平衡集管理器（每秒）"] --> WSM["工作集管理器：修整工作集"]
  WSM --> PFN
  PFN --> ZP["零页线程：空闲页框清零"]
```

### 核心公式

| 公式 | 含义 |
| --- | --- |
| $\mathrm{PTE}(va) = \big((va \gg 12) \ll 2\big) + \mathrm{0xC0000000}$ | 任意虚拟地址 $va$ 的 PTE 所在虚地址（PTE_BASE） |
| $\mathrm{PDE}(va) = \big((va \gg 22) \ll 2\big) + \mathrm{0xC0300000}$ | $va$ 的 PDE 所在虚地址（PDE_BASE） |
| $\mathrm{0xC0000000} \gg 22 = \mathrm{0x300}$ | 自映射项下标：PD[0x300] 指向页目录自身 |
| $2\,\mathrm{GB} / 4\,\mathrm{MB} = 512$ | 默认布局下用户空间占用的 PDE 个数（PDE 0–511） |
| $24\,\mathrm{B} / 4096\,\mathrm{B} \approx 0.59\%$ | 按 MMPFN 为 24 字节估算的 PFN 数据库开销 |

## 不确定事项

- ICS 虚存总结页（第 8 章“整体图景”“关键词串联”“虚存管理目标”）不在所给 slides06.pdf 中，只能依据转录（s3b8/s3b9）。
- p124 课堂派练习答案未公布，1–9 号箭头的编号无法从转录还原；参考答案按图中每条箭头整理，其中“后备→空闲”“工作集→空闲”的理由是推断。
- 课程对“保留/提交”和第 1 类无效 PTE 的讲法与 Windows 实现的术语不完全一致；正文保留课程讲法，并用补充解释说明二者差异。
- p93 的系统空间布局由 PDF 抽取的文字配对还原（与 Inside Windows 2000 的布局一致），原图的逐行对应关系无法从文本层完全确认。

> [!info]- 来源
> - slides06.pdf：PDF p.79–84, 86–126
> - L12.docx：DOCX body 1–237
