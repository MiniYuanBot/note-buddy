---
schema_version: 1
type: "lecture-index"
title: "L15 文件系统实例与实现"
aliases: ["L15 文件系统实例与实现"]
course: "os"
lecture: "L15"
excerpt: "操作系统 L15 文件系统实例与实现"
tags: ["操作系统"]
---

# L15 文件系统实例与实现

[课程目录](../index.md)

L14 画完 UNIX 与 FAT16 的磁盘结构后，文件系统还缺两块：一是 FAT32、NTFS 等更新的实例如何突破字段宽度和映射方式的局限，二是磁盘布局之外的实现——空闲空间管理、打开文件的内存结构、各文件操作的步骤以及文件共享与挂载。本讲先讲 FAT32 的长文件名目录项，再依次讲成组链接法、两张打开文件表、create/open/seek/read 的实现和硬链接的链接计数，最后由 ext4 的 extent 与 VFS 过渡到 NTFS 的 MFT、属性、run 映射、B+ 树目录和 16 簇压缩。阅读前应掌握 L13「06 索引结构与UNIX混合索引」、L14「03 目录项分解与 i 节点」和 L14「05 FAT16 文件系统」的内容。

## 章节导航

- [01 FAT32与长文件名](chapters/01-fat32-and-long-file-names.md)：FAT32 根目录可增长，长文件名每项 13 字符
- [02 磁盘空闲空间管理](chapters/02-disk-free-space-management.md)：位图、空闲块表与成组链接法的分配和回收
- [03 打开文件的内存结构](chapters/03-in-memory-open-file-structures.md)：用户/系统打开文件表、ICS 三张表与 dup2
- [04 文件操作的实现](chapters/04-implementing-file-operations.md)：open、read 等的实现步骤与 rename 对比
- [05 文件共享与挂载](chapters/05-file-sharing-and-mounting.md)：硬链接靠链接计数，软链接存路径，挂载合并
- [06 ext4、VFS与NTFS概念](chapters/06-ext4-vfs-and-ntfs-concepts.md)：extent、VFS 与 NTFS 的 LCN/VCN
- [07 NTFS主控文件表与属性](chapters/07-ntfs-master-file-table-and-attributes.md)：MFT、常驻属性与 run 的 VCN→LCN 映射
- [08 NTFS目录与数据压缩](chapters/08-ntfs-directories-and-compression.md)：索引根与 B+ 树目录，16 簇压缩与空 run

## 本讲小结

本讲的各章都在回答同一个问题：给定一个文件名，怎样找到它的 FCB 和它占用的块，又怎样记录哪些块还空着。下图把各章的结构串在一起：左侧是 FAT/UNIX 一线，右侧是 NTFS 一线，中间的“起点 + 长度”思想把空闲块表、extent 和 run 连成一条线。

```mermaid
flowchart LR
  NAME["文件名"] --> DIR["目录项：FAT32 短名项 + 长名项"]
  NAME --> NTDIR["NTFS 目录：索引根 / B+ 树"]
  DIR --> FCB["FCB / i 节点"]
  NTDIR --> MFT["MFT 项：文件 = 属性集合"]
  FCB --> OPEN["打开文件表：用户表 + 系统表"]
  OPEN --> OPS["create / open / seek / read"]
  FCB --> LINK["硬链接：链接计数"]
  FREE["空闲块表：起点 + 长度"] --> EXT["ext4 extent"]
  EXT --> RUN["NTFS run：VCN → LCN<br/>压缩时用空 run 对齐"]
  MFT --> RUN
  VFS["VFS 统一接口"] --> OPS
```

### 核心公式

| 用途 | 公式 | 所在章节 |
| --- | --- | --- |
| FAT32 长文件名项数 | $k=\lceil n/13 \rceil$，文件共占 $k+1$ 个目录项 | [FAT32与长文件名](chapters/01-fat32-and-long-file-names.md) |
| 位图定位 | $\text{块号} = i \times w + j$；$i=\lfloor \text{块号}/w \rfloor$，$j = \text{块号} \bmod w$ | [磁盘空闲空间管理](chapters/02-disk-free-space-management.md) |
| read 涉及的块 | $b_{\rm start}=\lfloor p/B \rfloor$，$b_{\rm end}=\lfloor (p+n-1)/B \rfloor$，块内偏移 $p \bmod B$ | [文件操作的实现](chapters/04-implementing-file-operations.md) |
| run 映射 | $\text{LCN}(v)=l_0+(v-v_0)$，其中 $v_0 \le v < v_0+n$ | [NTFS主控文件表与属性](chapters/07-ntfs-master-file-table-and-attributes.md) |

## 不确定事项

- s1p73 成组链接示意图中最后一组记为“空块数 99”，同时列出 0 和 499…401，图内计数与列出的块号数目难以完全对应；笔记按分配算法（计数含 L+1 项，0 为结束标志）解释
- 成组链接回收部分的转写数字严重误识别，回收例子按讲义 s1p75 的算法自行构造（已标“据课程内容整理”），不是课上给出的数字
- 课间、课后对个别学生的画图批改（s3b5、s3b9）转写较乱，“画图规范”和二级索引例题的参数（12 个直接项、每块 20 项、文件 50 块）按转写可辨部分整理
- 课堂派四题的参考要点（exFAT 目录项、ext3/ext4 改进、块组）来自外部常识，课上未给答案
- s1p78 以外的 ICS 页（p77、p79）只有图片，笔记内容依据对页面图像的核对

> [!info]- 来源
> - slides07.pdf：PDF p.63–68, 70–121
> - L15.docx：DOCX body 1–246
