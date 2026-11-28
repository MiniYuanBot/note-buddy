---
schema_version: 1
type: "lecture-index"
title: "L16 文件系统管理与性能"
aliases: ["L16 文件系统管理与性能"]
course: "os"
lecture: "L16"
excerpt: "操作系统 L16 文件系统管理与性能"
tags: ["操作系统"]
---

# L16 文件系统管理与性能

[课程目录](../index.md)

在 L13–L15 建立了文件系统的基本结构之后，本讲回答文件系统还要追求什么：先讲可靠性、元数据一致性与写入方式，以及文件保护与数据恢复；再以“磁盘是瓶颈、尽量减少访盘次数”为主线，依次讲块高速缓存与预读、块组与寻道调度、旋转调度与信息分布、RAID；最后浏览 Ceph、BtrFS 等新型文件系统，并以日志结构文件系统和日志文件系统收束。阅读前应熟悉 L14「04 UNIX 文件系统实例」中的 i 节点布局，以及 L15「02 磁盘空闲空间管理」中的位图与空闲块表。

## 章节导航

- [01 可靠性与一致性](chapters/01-reliability-and-consistency.md)：坏块与备份；fsck 两表修复元数据；三种写入方式
- [02 文件保护与数据恢复](chapters/02-file-protection-and-data-recovery.md)：身份验证与访问控制；ACL、能力表与 rwx 九位
- [03 块高速缓存与预读](chapters/03-block-cache-and-prefetching.md)：内存块缓存、预读与 Windows 缓存管理
- [04 块组与磁盘调度](chapters/04-block-groups-and-disk-scheduling.md)：块组就近放 i 节点；FCFS、SSTF、SCAN 寻道调度
- [05 旋转调度与信息分布](chapters/05-rotational-scheduling-and-record-layout.md)：旋转调度三情形、两道课堂练习与交错排列
- [06 RAID技术](chapters/06-raid-technology.md)：条带化提速，镜像/校验容错，RAID 0–7 与嵌套
- [07 新型文件系统概览](chapters/07-modern-file-systems-overview.md)：Ceph、BtrFS、EROFS、ReFS 与 HDFS
- [08 日志与文件系统结构](chapters/08-journaling-and-file-system-structure.md)：LFS 追加写提效，日志文件系统靠原子事务恢复

## 本讲小结

### 概念地图

本讲的各种机制都围绕“磁盘慢、会出错”这一事实，在可靠、一致和性能之间取舍：

```mermaid
flowchart LR
  D["磁盘：慢且会出错"] --> R["可靠：坏块登记、备份转储"]
  D --> C["一致：fsck 两张计数表"]
  D --> P["性能：减少访盘次数"]
  C --> W["写入方式：通写 / 延迟写 / 可恢复写"]
  P --> BC["块缓存 + 预读：加速读"]
  P --> M["块组、寻道与旋转调度、交错排列：减少机械时间"]
  P --> RAID["RAID：条带化并行 + 冗余"]
  BC -->|"缓存写回带来不一致"| W
  LFS["LFS：追加写，加速写"] --> J["日志文件系统：原子事务"]
  W -->|"可恢复写"| J
  RAID -->|"冗余与校验思想"| NEW["新型文件系统：Ceph、BtrFS、ReFS"]
```

块缓存同时是预读和延迟写的前提：预读的块只能放在缓存里，延迟写的修改也先留在缓存里，而后者正是元数据不一致的来源，最终由日志（可恢复写）解决。块组、调度和交错排列都只针对 HDD 的机械动作，对 SSD 基本无意义。

### 核心公式

| 公式 | 含义 |
| --- | --- |
| $T_{\rm access} = T_{\rm seek} + T_{\rm rotation} + T_{\rm transfer}$ | 一次访盘时间；寻道调度减少 $T_{\rm seek}$，旋转调度与交错排列减少 $T_{\rm rotation}$ |
| $L = \sum_{i=1}^{n} \lvert x_i - x_{i-1} \rvert$，平均 $= L / n$ | 磁头移动总道数，$x_0$ 为起始磁道，$x_i$ 为第 $i$ 个被服务的磁道 |
| $t_s = T_{\rm rev} / n_s$ | 每个扇区经过磁头的时间，例如 $20\ \text{ms} / 8 = 2.5\ \text{ms}$ |
| 缓冲区长度 $=$ 逻辑记录长度 $\times$ 块因子 | 记录成组所需的内存缓冲区 |
| $P = D_0 \oplus D_1 \oplus \cdots \oplus D_{k-1}$ | RAID 4/5 块级奇偶校验；任一块可由其余块与 $P$ 异或恢复 |

## 不确定事项

- SCAN 例题：课件写 218 道（平均 27.25），按 LOOK 口径逐段计算为 208，按扫到 0 号柱面口径为 236；笔记以 208 为准并说明两种口径，课件原意无法从转写确定。
- C-SCAN 例题的 382 道依赖假设的 0–199 柱面范围，讲义和课堂都没有给出这一结果。
- 讲者对常用 RAID 级别的说法（RAID 01/4/10）本身不确定；饮水机类比图不在课件中，笔记只作文字提及。
- s3b8 中“文章技术”的 ASR 含义不明（疑为快照或写时复制），笔记按 COW/快照处理。

> [!info]- 来源
> - slides08.pdf：PDF p.1–98
> - L16.docx：DOCX body 1–226
