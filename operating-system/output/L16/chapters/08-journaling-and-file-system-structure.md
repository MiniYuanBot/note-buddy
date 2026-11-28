---
schema_version: 1
type: "course-note"
title: "08 日志与文件系统结构"
aliases: ["08 日志与文件系统结构"]
course: "os"
lecture: "L16"
section: "section-8"
excerpt: "LFS 追加写提效，日志文件系统靠原子事务恢复"
tags: ["操作系统"]
---

# 08 日志与文件系统结构

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：07 新型文件系统概览](07-modern-file-systems-overview.md)

> [!abstract] 本节要点
> - 文件系统按层次实现：文件系统接口 → 逻辑文件系统层 → 文件组织模块层 → 基本文件系统层 → 基本 I/O 控制层；VFS 在多个具体文件系统之上提供统一接口。
> - LFS 针对写效率：把整个磁盘看作日志，把 i 节点和文件内容一起按段追加到末尾，避免寻找写位置；清理线程回收旧内容、生成新段。
> - 日志文件系统借用 LFS 思路追求鲁棒性：把多步操作当作**原子事务**，先写日志项并落盘，再执行操作，最后擦除日志项；崩溃后查日志补完未完成的操作。
> - xv6 用 `begin_op`/`end_op` 包住文件系统调用，`commit()` 中写日志头才是真正的提交点，`recover_from_log()` 开机时重放已提交的块。

## 文件系统的层次模型与虚拟文件系统

> [!info] 依据讲义整理
> 本小节内容课上未讲解，依据讲义整理；VFS 的概念可参见 L15「06 ext4、VFS与NTFS概念」。

设计文件系统要回答几个问题：如何定义文件系统对用户的接口（文件及属性、文件操作、目录结构）？如何把逻辑文件系统映射到物理磁盘设备上（数据结构与算法）？实现时如何分层？[^s2p63]

文件系统的通用**层次模型**从应用程序到物理磁盘分为以下几层：[^s2p64][^s2p65]

![文件系统层次模型](../assets/l16-fs-layered-model.png)

图：文件系统接口之下依次是逻辑文件系统层、文件组织模块层、基本文件系统层和基本 I/O 控制层，最底层才是物理磁盘。

1. **文件系统接口**：定义一组使用和操作文件的方法。
2. **逻辑文件系统层**：用目录结构为文件组织模块提供所需信息，负责文件的保护和安全。
3. **文件组织模块层**：对具体文件以及这些文件的逻辑块和物理块进行操作。
4. **基本文件系统层**：向相应的设备驱动程序发出读写磁盘物理块的一般命令。
5. **基本 I/O 控制层**：由设备驱动程序和中断处理程序组成，实现内存和磁盘之间的信息传输。

**虚拟文件系统**（VFS，Virtual File System）是对多个不同文件系统的抽象。它提供相同的文件和文件系统接口，管理所有文件和文件系统关联的数据结构，提供遍历文件系统的高效查询例程，并与特定文件系统模块交互。[^s2p66] 在 Linux 中，一次 `read()` 依次经过：用户态的库函数/API（`open()`、`read()`、`write()`）→ 内核的系统调用接口（`sys_open()`、`sys_read()`、`sys_write()`，讲义写作 sys-open() 等）→ 虚拟文件系统转换（`vfs_open()`、`vfs_read()`、`vfs_write()`）→ 具体文件系统 MS-DOS、EXT2、EXT3、`/proc` 等。[^s2p67]

![从库函数到具体文件系统的VFS分层](../assets/l16-vfs-layers.png)

图：用户态的 open()/read()/write() 经系统调用接口 sys-open()/sys-read()/sys-write() 进入内核，再由虚拟文件系统转换 vfs-open()/vfs-read()/vfs-write() 分派到 MS-DOS、EXT2、EXT3、/proc 等具体文件系统。

## 日志结构文件系统（LFS）

块高速缓存和预读解决了**读**的性能：多读一些、命中了就快（见[块高速缓存与预读](03-block-cache-and-prefetching.md)）。但**写**没有解决。日志结构文件系统源于一篇专门研究如何提高磁盘写操作效率的论文。[^s3b8]

**问题在哪里**：写操作要到处找写的位置。一个典型的写操作要依次写目录的 i 节点、目录的目录项、文件的 i 节点、文件本身。[^s2p68] 这与画 UNIX 文件系统结构图时的情况一样，至少涉及三处，东一块西一块；文件末尾没有空间时还要另找一块，以后访问这个文件又要到多处去找它的块。当时还没有 SSD，在 HDD 上这些大跨度的磁臂移动开销很大。[^s3b8][^s3b9]

**日志结构文件系统**（LFS，Log-structured File System）的思路是**避免寻找写的位置**：[^s2p68]

1. **整个磁盘看作一个日志**：每次都写到日志末尾，挨着写。
2. **集中写入**：先在内存中攒够一段，按段集中写入日志末尾。
3. **i 节点与文件内容一起写**：被修改的 i 节点也随数据一起追加写出，并建立 i 节点表，用来找到每个文件最新的 i 节点。
4. **清理线程**：写的时候为了快，什么都往后写，盘上会留下许多已被修改、过时的旧内容。清理线程从头扫描日志，删除被新版本取代的内容，把仍有效的数据整理成新的段，回收空间。[^s2p68][^s3b9]

> [!info] 可视化资源
> - [OSTEP 第 43 章 日志结构文件系统（PDF）](https://pages.cs.wisc.edu/~remzi/OSTEP/file-lfs.pdf)：看把所有更新按段顺序追加写、inode map 定位 inode、检查点区和段清理的过程。

之所以叫“日志”，是因为日志只能往后写、不能补：轮船值班人员填写的航海日志必须按时如实记录，不允许事后补写；小学暑假最后一天把一假期的日记全补上，那就不是日志了。[^s3b9]

> [!note] 补充解释
> LFS 由 Rosenblum 与 Ousterhout 在 1991 年提出（论文 *The Design and Implementation of a Log-Structured File System*）。因为 i 节点每次修改后位置都会变，LFS 用一个 **i 节点映射表**（inode map）记录每个 i 节点号当前在盘上的位置，这就是讲义所说的“建立 I 节点表”；该映射表本身常驻内存并定期写入检查点。

### 拓展：LSM Tree

> [!info] 拓展内容
> 本小节为讲义标注的拓展内容，留作课后自学。[^s3b9]

日志结构的写入不仅用于文件系统，在其他领域也有类似运用：**LSM Tree**（Log-Structured Merge-Tree）用追加写把随机写入转换为顺序写入，提高写性能，常配合**预写日志**（WAL，Write-Ahead Log）使用，LevelDB、RocksDB 都采用这种结构。[^s2p74]

## 日志文件系统与原子事务

LFS 论文本身后来没有流行，但它“先往日志里写”的思想被文件系统借用，形成了**日志文件系统**（journaling file system）。它借鉴的是 LFS 的设计思路，目标是**鲁棒性**：保存一个日志，记录系统下一步将要做什么；系统出错后，恢复时查看日志，把未完成的操作做完。Windows 的 NTFS、Linux 的 ext3、ReiserFS 都采用这一技术。[^s2p69][^s3b9] ext3 相对 ext2 的变化就是增加了日志，这正是[可靠性与一致性](01-reliability-and-consistency.md)中的**可恢复写**。

**为什么需要事务**：一个逻辑上完整的操作往往要修改磁盘上好几处。以删除文件为例，要做三步：[^s2p69]

1. 在目录中删除文件；
2. 释放 i 节点到空闲 i 节点池；
3. 将所有磁盘块归还空闲磁盘块池。

如果做到一半系统崩溃，元数据就不一致：比如目录项删了，i 节点和磁盘块却没有释放。**原子事务**（atomic transaction）是由多个操作组成的整体，要么都做，要么都不做，不能只做一半。[^s3b9] 这和在 ATM 存钱一样：钱放进去被吞了，账户余额却没增加，交易就不完整，只能去找银行。

日志文件系统执行一个事务的步骤：[^s2p69]

```mermaid
sequenceDiagram
  participant FS as 文件系统
  participant LOG as 磁盘日志区
  participant META as 目录 / i 节点 / 空闲池
  FS->>FS: 1. 写日志项（3 个将完成的操作）
  FS->>LOG: 2. 把日志项写入磁盘
  FS->>META: 3. 执行操作（逐项完成）
  FS->>LOG: 4. 擦除日志项
```

这像一张待办清单（to-do list）：动手前先把要做的几件事列出来，做一件勾一件；中途被打断，回来按清单继续做。[^s3b9]

删除文件的三步是事务的内容，日志的四步是保证这三步“要么都做、要么都不做”的手段，二者合起来构成一个原子事务。

**崩溃恢复**：因为日志项在执行操作之前已经写到盘上，重启时只要查看日志：[^s3b9]

- 日志中仍有未擦除的事务：说明操作可能没做完，按日志把剩下的操作完成；
- 日志项还没写到盘上就崩溃了：说明一个操作都还没开始，相当于事务“都不做”。

两种情况下，元数据都回到一致状态。

> [!note] 补充解释
> 恢复时系统并不知道崩溃前具体做到了哪一步，通常会把整个事务的日志操作再重做一遍，所以日志中记录的操作必须是**幂等**的（重复执行结果相同）。例如“把块 $b$ 标记为空闲”重复执行无害，而“空闲块计数加 1”重复执行就会出错，应改记为可幂等的形式。

> [!example] 例：删除文件时在不同时刻崩溃（据课程内容整理）
> 删除文件 `a` 的事务包含：①目录中删去 `a`；②释放其 i 节点；③归还其磁盘块。
> 1. **写日志项之前崩溃**：盘上没有日志，三步都未执行，文件 `a` 完整存在。结果是“都不做”。
> 2. **日志已落盘、①已完成后崩溃**：恢复时发现未擦除的日志，重做①②③。①已做过，重做无害；②③补完。结果是“都做了”。
> 3. **三步都完成、擦除日志之前崩溃**：恢复时再重做一遍三步，结果不变，然后擦除日志。

## xv6 的日志系统

> [!info] 依据讲义整理
> 本小节内容课上未展开（“类似东西就不说太多了”），依据讲义整理。

xv6 的日志系统在没有活跃的文件系统调用时才提交日志，因此磁盘日志中一定不包含未提交的写入。[^s2p70] 日志区的数据结构如下：

```c
struct logheader {
  int n;                 // 日志中记录的块数
  int block[LOGSIZE];    // 每个日志块对应的目标块号
};

struct log {
  struct spinlock lock;
  int start;             // 磁盘日志区第一个块的块号
  int size;              // 日志区块数
  int outstanding;       // how many FS sys calls are executing.
  int committing;        // in commit(), please wait.
  int dev;
  struct logheader lh;
};
```

`logheader` 缓存文件系统写入操作涉及的日志块，随后批量提交；`start` 为磁盘日志区域第一个块的块号，`size` 为块数。[^s2p70]

**`begin_op` / `end_op`**（同步写，op 开始时需要加锁）：[^s2p71]

1. 每个文件系统调用开始时调用 `begin_op()`。它先获取 `log.lock`。如果日志正在提交（`log.committing`），就睡眠等待；如果 `log.lh.n + (log.outstanding+1)*MAXOPBLOCKS > LOGSIZE`，即本次操作可能耗尽日志空间，也睡眠等待提交。否则令 `log.outstanding += 1`，释放锁后返回。
2. 每个文件系统调用结束时调用 `end_op()`。它令 `log.outstanding -= 1`。若已无正在执行的调用（`outstanding == 0`），就置 `committing = 1`，在不持锁的情况下调用 `commit()`，完成后清 `committing` 并唤醒等待者；否则只唤醒可能在等日志空间的 `begin_op()`。

**`commit()`** 按日志文件系统的四步执行：[^s2p72]

```c
static void
commit()
{
  if (log.lh.n > 0) {
    write_log();     // Write modified blocks from cache to log
    write_head();    // Write header to disk -- the real commit
    install_trans(0); // Now install writes to home locations
    log.lh.n = 0;
    write_head();    // Erase the transaction from the log
  }
}
```

- `write_log()` 把缓存中被修改的块逐个复制到磁盘日志区（`log.start+tail+1`），对应“写日志项并写入磁盘”；
- 第一次 `write_head()` 把内存中的日志头写到磁盘，源码注释称之为“真正的提交点”：日志头写完之前崩溃，事务等于没发生；写完之后崩溃，恢复时会重做；
- `install_trans(0)` 把日志块复制到它们的目标位置（home location），即“执行操作”；
- 令 `log.lh.n = 0` 后再写一次日志头，就是“擦除日志项”。

**`recover_from_log()`** 在启动时执行：[^s2p73]

```c
static void
recover_from_log(void)
{
  read_head();
  install_trans(1); // if committed, copy from log to disk
  log.lh.n = 0;
  write_head();     // clear the log
}
```

它读取日志头，获取磁盘上记录的需要重做的块；根据日志头重放这些块，把修改写到目标地址；最后清空日志区域。[^s2p73] 若日志头中 $n=0$，说明没有已提交的事务，`install_trans` 什么也不做。重放是把整块复制到目标位置，重复执行结果相同，天然满足幂等性。

## Windows 文件系统模型

> [!info] 拓展内容
> 本小节为课后自学内容：Windows 文件系统模型课上未展开，留给感兴趣的同学自行阅读。[^s3b9]

Windows 的 I/O 由 **I/O 管理器**负责处理所有设备的 I/O 操作。从上到下依次是：I/O API → 过滤驱动程序 → **文件系统驱动程序**（FSD）→ 过滤驱动程序 → 中间驱动程序 → 过滤驱动程序 → 设备驱动程序 → HAL → 物理设备。FSD 要向 I/O 管理器注册。[^s2p76]

**FSD**（File System Driver，文件系统驱动程序）分为本地 FSD（访问本地计算机的数据）和远程 FSD（通过网络访问远程计算机的数据）。Windows 文件系统的有关操作都通过 FSD 完成，包括五类：显式文件 I/O、高速缓存滞后写、高速缓存提前读、内存“脏”页写、内存缺页处理。[^s2p77] FSD 与高速缓存管理器、虚拟内存管理器、存储设备驱动程序之间的调用关系是：显式 I/O 经 `NtReadFile()`/`NtWriteFile()` 以 IRP 交给 FSD，FSD 用 `CcCopyRead()`/`CcCopyWrite()` 访问高速缓存；高速缓存管理器通过 `MmFlushSection()` 等与虚存管理器交互；虚存管理器通过 `IoPageReadFile()`、`IoAsynchronousPageWrite()` 回到 FSD；非缓存页面 I/O 由 FSD 直接交给存储设备驱动。[^s2p78]

1. **显式文件 I/O**：
   - 创建文件：`CreateFile`（Win32 API，在 Kernel32.dll 中）→ `NtCreateFile` → 通过 `ObOpenObjectByName` 解析名称字符串 → 通过 `IopParseDevice` 创建 IRP（I/O request packet，I/O 请求包）→ 通过 `IoCallDriver` 把 IRP 交给合适的 FSD 以创建文件。[^s2p79]
   - 读文件：`ReadFile` → `NtReadFile`，先把已打开文件的句柄转换为文件对象指针并检查访问权限，再创建 IRP 读请求，通过 `IoCallDriver` 交给 FSD。若文件可放在高速缓存，就检查 `PrivateCacheMap`：有效表示已有私有缓存映射结构，无效则调用 `CcInitializeCacheMap` 初始化。最后通过 `CcCopyRead` 从高速缓存读数据；数据不在缓存时，`CcCopyRead` 会引起缺页异常，间接调用 `MmAccessFault`。[^s2p80]
2. **高速缓存延迟写、提前读**：滞后写线程定期把高速缓存中已修改的页面写出，具体是调用内存管理器的 `MmFlushSection`，再由它通过 `IoAsynchronousPageWrite` 把数据交给 FSD。提前读线程分析已做的读操作来决定提前读多少，并通过缺页异常完成。[^s2p81] cache manager 的职责见[块高速缓存与预读](03-block-cache-and-prefetching.md)。
3. **内存“脏”页写**：脏页写线程定期清洗缓冲区，通过 `IoAsynchronousPageWrite` 创建 IRP 写请求。这些 IRP 被标识为非缓存 I/O，所以 FSD 直接把它们送给磁盘存储驱动程序，把内存数据写到磁盘。[^s2p82]
4. **内存缺页处理**：显式 I/O 与高速缓存提前读都会用到缺页处理；应用访问内存映射文件且所需页面不在内存时，也会触发缺页处理。`MmAccessFault` 通过 `IoPageRead` 向文件所在的文件系统发送 IRP 来完成。[^s2p83]

> [!question]- 自测：LFS 和日志文件系统都叫“日志”，它们的日志各起什么作用？
> LFS 的日志就是数据本身的存放方式：所有数据和 i 节点都追加写在日志末尾，目的是提高写效率。日志文件系统的数据仍放在原来的位置，日志只是一块额外的区域，记录将要执行的操作，目的是崩溃后能把事务补完，保证一致性（鲁棒性）。

> [!question]- 自测：xv6 的 `commit()` 中，若在 `install_trans(0)` 执行到一半时断电，重启后会怎样？
> 日志头已在第一次 `write_head()` 时写到磁盘，且 $n>0$，事务已提交。重启时 `recover_from_log()` 读到日志头，调用 `install_trans(1)` 把全部日志块重新复制到目标位置，覆盖写了一半的结果，然后清空日志。整个事务最终完整生效。

> [!question]- 自测：日志文件系统为什么必须“先把日志项写入磁盘，再执行操作”，而不能先执行再记日志？
> 若先执行操作再写日志，在执行过程中崩溃时盘上没有任何记录，恢复程序不知道哪些修改做了、哪些没做，元数据就可能处于半完成状态。先让日志落盘，任何时刻崩溃都只有两种可能：日志不存在（什么都没做）或日志存在（可按日志补完），从而保证原子性。

> [!info]- 来源
> - slides08.pdf：PDF p.63–83, 98
> - L16.docx：DOCX body 185–226

[^s2p63]: slides08.pdf-PDF p.63
[^s2p64]: slides08.pdf-PDF p.64
[^s2p65]: slides08.pdf-PDF p.65
[^s2p66]: slides08.pdf-PDF p.66
[^s2p67]: slides08.pdf-PDF p.67
[^s3b8]: L16.docx-DOCX body 185-206
[^s2p68]: slides08.pdf-PDF p.68
[^s3b9]: L16.docx-DOCX body 207-226
[^s2p74]: slides08.pdf-PDF p.74
[^s2p69]: slides08.pdf-PDF p.69
[^s2p70]: slides08.pdf-PDF p.70
[^s2p71]: slides08.pdf-PDF p.71
[^s2p72]: slides08.pdf-PDF p.72
[^s2p73]: slides08.pdf-PDF p.73
[^s2p76]: slides08.pdf-PDF p.76
[^s2p77]: slides08.pdf-PDF p.77
[^s2p78]: slides08.pdf-PDF p.78
[^s2p79]: slides08.pdf-PDF p.79
[^s2p80]: slides08.pdf-PDF p.80
[^s2p81]: slides08.pdf-PDF p.81
[^s2p82]: slides08.pdf-PDF p.82
[^s2p83]: slides08.pdf-PDF p.83

[本讲目录](../index.md) · [课程目录](../../index.md) · [上一节：07 新型文件系统概览](07-modern-file-systems-overview.md)
