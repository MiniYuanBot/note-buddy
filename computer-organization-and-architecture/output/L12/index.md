---
schema_version: 1
type: "lecture-index"
title: "L12 非易失性存储器"
aliases: ["L12 非易失性存储器"]
course: "coa"
lecture: "L12"
excerpt: "计算机组织与体系结构 L12 非易失性存储器"
tags: ["计算机组织与体系结构"]
---

# L12 非易失性存储器

[课程目录](../index.md)

SRAM 和 DRAM 一断电就丢数据，本讲研究在不供电时也能保存数据、容量又远大于 DRAM 的非易失存储器（NVM）。路线是先定位 NVM 与 SCM，再说明“逻辑 0/1 = 电阻态”，然后分别深入闪存浮栅单元和 PCM 单元，把单元组织成 NOR/NAND 闪存阵列与 PCM 阵列，再用多级单元和 ISPP 扩大容量，讨论大容量内存给操作系统带来的页表/TLB 问题与大页，最后分析保持错误、读/编程干扰和块擦除，为下一讲 SSD 做准备。前置知识：MOS 晶体管的基本工作方式、SRAM/DRAM 单元与刷新（L08），以及多级页表和 TLB 的地址翻译。

## 章节导航

- [01 非易失存储器概览](chapters/01-nvm-overview.md)：易失存储局限、NVM 分类、新兴技术定位与 SCM
- [02 电阻态与数据表示](chapters/02-resistance-states-and-data-representation.md)：用电阻态表示 0/1，读写操作与四类 NVM 机制
- [03 浮栅闪存单元](chapters/03-floating-gate-flash-cell.md)：浮栅结构、FN 隧穿编程擦除、电流读取与 Vpass
- [04 相变存储单元](chapters/04-phase-change-memory-cell.md)：GST 相态存数据，SET/RESET/READ 脉冲差异
- [05 闪存与 PCM 阵列](chapters/05-flash-and-pcm-arrays.md)：NOR/NAND 闪存阵列对比与 PCM 三阶段寻址
- [06 多级单元与 ISPP](chapters/06-multi-level-cell-and-ispp.md)：MLC/TLC、格雷码、ISPP、页延迟与 PCM 漂移
- [07 大内存与大页](chapters/07-large-memory-and-huge-pages.md)：4 KiB 页的页表与 TLB 困境，大页缩小 512 倍
- [08 保持错误与阵列干扰](chapters/08-retention-and-disturbance-errors.md)：保持错误、读/编程干扰、页面置乱与块擦除

## 本讲小结

### 概念地图

```mermaid
flowchart TD
  A["易失存储局限 (SRAM/DRAM)"] --> B["NVM / SCM"]
  B --> C["逻辑 0/1 = 电阻态"]
  C --> D["闪存浮栅单元：FN 隧穿"]
  C --> E["PCM 单元：GST 相变"]
  D --> F["NOR / NAND 闪存阵列"]
  E --> G["PCM 阵列：三阶段寻址"]
  F --> H["多级单元 MLC/TLC + ISPP"]
  G --> H
  B --> I["大容量内存 → 大页"]
  F --> J["保持错误与读/编程干扰"]
  H --> J
  J --> K["页面置乱、块擦除、垃圾回收 → 下一讲 SSD"]
```

### 闪存与 PCM 对照

| 环节 | 闪存（Flash） | PCM |
| --- | --- | --- |
| 电阻态来源 | 浮栅中的电子数量 | GST 的相态（非晶 / 晶态） |
| 逻辑值约定 | 擦除态（无电子、低阻）=“0”，编程态（电子多、高阻）=“1” | 非晶（高阻）=“0”，晶态（低阻）=“1” |
| 写“1” | program：$V_{cg}=20\,\mathrm{V}$，电子 FN 隧穿进入浮栅 | SET：中等电流、长脉冲，慢慢结晶 |
| 写“0” | erase：衬底加 20 V（阵列中 22 V），按块擦除 | RESET：大电流熔化后快速淬火 |
| 读 | 加固定电压测沟道电流；NAND 中其余字线加 $V_{pass}$ | 小偏置测电流，不扰动单元 |
| 多级编程 | ISPP：从小电压起逐级加压 + 验证 | 先一次 RESET，再逐级 SET + 验证 |
| 主要可靠性问题 | 陷阱辅助隧穿（保持错误）、读干扰、编程干扰、P/E 磨损 | 室温电阻漂移（靠刷新）、高温下非晶态晶化 |

### 核心公式

| 公式 | 含义 | 所在章节 |
| --- | --- | --- |
| $N_{\rm err} \approx 32768 \times \frac{3 \sim 6}{1000} \approx 100 \sim 200$ | 4 KiB 页（32768 bit）在 TLC 原始误码率下的每页错误比特数 | [多级单元与 ISPP](chapters/06-multi-level-cell-and-ispp.md) |
| $\text{TLB 覆盖率} = \frac{N_{\rm TLB}}{N_{\rm page}} \times 100\%$ | TLB 项数能覆盖的页所占比例 | [大内存与大页](chapters/07-large-memory-and-huge-pages.md) |
| $\text{页表大小} = N_{\rm page} \times S_{\rm PTE} \times N_{\rm proc}$ | 多进程映射同一块内存时的页表总开销 | [大内存与大页](chapters/07-large-memory-and-huge-pages.md) |
| $S_{\rm page} = 2^{12+9k}\,\mathrm{B}$，$k=0,1,2$ | 少用 $k$ 级页表得到 4 KiB、2 MiB、1 GiB 页 | [大内存与大页](chapters/07-large-memory-and-huge-pages.md) |
| $\Delta V = V_{pgm} - V_{pass} = 10\,\mathrm{V}$ | 编程时选中字线与相邻字线的压差，造成编程干扰 | [保持错误与阵列干扰](chapters/08-retention-and-disturbance-errors.md) |

## 不确定事项

- p67 的“密度高 244%”无法由 256 Mbit 与 128 Mbit（2 倍）推出，讲义未给依据，按原样保留。
- p82/p83 的擦除延迟范围（约 3000–7000 µs）、功耗和 BER 曲线以及 p100 的保持寿命都是读图近似值，只代表一款芯片或材料的实测。
- TLC 页面置乱表中块末尾 MLC-like/SLC-like 页的逻辑页号是从 p116 图中读出的，原图分辨率有限。
- 阵列读操作时 CSL 的电压因讲义标注前后不一致而省略。

> [!info]- 来源
> - L12-NVM.pdf：PDF p.2, 6, 8–22, 24–30, 32–35, 37–40, 42, 44–54, 56–117, 119–120
> - L12.docx：DOCX body 1–407
