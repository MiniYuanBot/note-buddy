---
schema_version: 1
type: "course-note"
title: "01 银行家算法与安全检查"
aliases: ["01 银行家算法与安全检查"]
course: "os"
lecture: "L21"
section: "section-1"
excerpt: "按声明和库存筛查申请，用安全序列决定是否批准"
tags: ["操作系统"]
---

# 01 银行家算法与安全检查

[本讲目录](../index.md) · [课程目录](../../index.md) · [下一节：02 多类资源的连续申请](02-successive-resource-requests.md)

> [!abstract] 本节要点
> - 银行家算法允许分批申请，每次只批准能让系统保持安全的分配。
> - 本次申请超过剩余需求就报错，未超限但库存不足就等待，库存足够才试分配。
> - 安全检查从试分配后的可用量出发，每模拟完成一个进程，只加回它在检查开始时已占有的资源。
> - 试分配后找到一条覆盖全部进程的安全序列就能批准申请。若还有进程未入列却无人合格，就撤销试分配，让申请者等待。

## 分季贷款与死锁避免

银行有 $10$ 万元可贷，却可能签下合计 $10.5$ 万或 $11$ 万元的贷款协议。农户按作物分别谈好 $5000$、$8000$ 或 $10000$ 元的全年额度，春天买种子、耕地，夏天施肥、除虫，秋天再雇人收割、加工。分批提款能少付利息，银行也能把暂时闲置的钱贷给别人。[^s4b1]

和机票超售一样，协议总额超过现有供给。假如最后一笔钱发出去，所有农户都还差一点才能收成，银行就等不到还款。假定拿足款项的农户能收获、卖粮并还钱，银行每次放款前就可以试算一遍，看看能否先让一家收成，再用回款给下一家放贷，直到所有人都能还款。

回顾 L20，**死锁预防**（prevention）靠分配规则破坏必要条件，例如按序申请以排除循环等待。**死锁避免**（avoidance）逐次检查分配后果，允许进程拿着已有资源再等待新资源，即**占有且等待**（hold and wait，也称请求和保持）。[死锁检测与解除](03-deadlock-detection-and-recovery.md)则允许死锁发生，再找出并打破僵局。[^s4b1][^s4b2]

Dijkstra 于 $1965$ 年提出的**银行家算法**（Banker’s Algorithm）属于死锁避免。把农户换成进程，贷款换成可归还的资源，模型有五项条件。[^s2p38][^s2p39]

1. 进程数和各类资源的总量固定。
2. 每个进程事先声明完成工作时可能同时占有的各类资源上限。
3. 单个进程对任一类资源的需求不得超过该类的系统总量。各进程的上限之和可以超过总量。
4. 进程等待资源的时间有限。
5. 一旦最大需求得到满足，进程能在有限时间内完成并归还资源。

第 $4$ 条要求等待者最终有机会得到资源，第 $5$ 条使“先完成、再归还”的推演成立。从安全状态出发，算法保证每次批准后仍有办法让所有进程完成。实际等待多久还取决于调度和分配策略，单次安全检查给不出等待时限。

## 一次申请的判断顺序

银行要分清全年额度、已提款额和今天想提的金额。系统有 $n$ 个进程、$m$ 类资源，按进程 $i$ 和资源类 $j$ 记录下列非负整数，单位为该类资源的实例数。矩阵第 $i$ 行是长度为 $m$ 的向量。[^s2p40]

| 记号 | 维度 | 含义 |
|---|---|---|
| $\mathrm{Available}$ | $m$ | 各类资源当前空闲量 |
| $\mathrm{Max}$ | $n\times m$ | 各进程声明的占用上限 |
| $\mathrm{Allocation}$ | $n\times m$ | 各进程已占有量 |
| $\mathrm{Need}$ | $n\times m$ | 各进程达到上限还差多少 |
| $\mathrm{Request}$ | $n\times m$ | 各进程本次申请量，处理 $P_i$ 时只读第 $i$ 行 |

记第 $j$ 类资源总量为 $T_j$，每次分配前后都可用下式核账。

$$
\begin{aligned}
\mathrm{Need}[i]&=\mathrm{Max}[i]-\mathrm{Allocation}[i],\\
T_j&=\mathrm{Available}[j]+\sum_{i=1}^{n}\mathrm{Allocation}[i,j].
\end{aligned}
$$

例如上限为 $10$，已占有 $5$，还可申请 $5$，本次只要 $2$，此时 $\mathrm{Need}[i]=5$、$\mathrm{Request}[i]=2$。比较向量时，$X\le Y$ 要求每个分量都满足 $X[j]\le Y[j]$。即使总数相等，$(2,0)\nleq(1,1)$，因为第一类缺 $1$ 个。[^s4b2]

```mermaid
flowchart TD
    A{"本次申请是否超过 Need？"} -->|任一类超限| B["报错"]
    A -->|均未超限| C{"Available 是否足够？"}
    C -->|否| D["保持原状，等待"]
    C -->|是| E["试分配，更新三项数据"]
    E --> F{"新状态是否安全？"}
    F -->|是| G["批准并保留更新"]
    F -->|否| H["回滚三项数据，等待"]
```

先查声明，再查库存，最后试分配。一次审批从检查到提交或回滚都使用同一份状态，期间不穿插其他分配或归还。下面的教学伪码中，`leq` 逐分量比较，`safe` 只用临时变量推演。[^s2p41]

```text
R = Request[i]
if not leq(R, Need[i]):    return ERROR
if not leq(R, Available):  return WAIT

Available     = Available - R
Allocation[i] = Allocation[i] + R
Need[i]       = Need[i] - R
if safe(Available, Allocation, Need): return GRANT

Available     = Available + R
Allocation[i] = Allocation[i] - R
Need[i]       = Need[i] + R
return WAIT
```

## 安全序列与模拟归还

库存够付这一笔，能否保证以后还付得出其余各笔？把所有进程排成一列，若每个进程的剩余需求都能由当前空闲量加上排在它前面的进程当前已占有的资源满足，这个排列就叫**安全序列**（safe sequence）。存在至少一个这样的排列，系统就处于**安全状态**（safe state）。[^s4b2]

**安全性检查**（safety check）每轮把一个能完成的进程放在序列末尾。图中的第 $3$ 步会返回第 $2$ 步，刚才资源不够的进程有机会重新入选。[^s2p42]

![银行家算法安全检查的四个步骤](../assets/l21-safety-test.png)

图：左框筛选剩余需求不超过 $\mathrm{Work}$ 的未完成进程，右框把该进程原先占有的资源加回 $\mathrm{Work}$，再返回左框继续查找。

1. 将待检查状态的 $\mathrm{Available}$ 复制到长度为 $m$ 的整数向量 $\mathrm{Work}$。若正在审批申请，就取试分配后的值。长度为 $n$ 的布尔数组 $\mathrm{Finish}$ 全置为假。
2. 任取一个 $\mathrm{Finish}[i]$ 为假且 $\mathrm{Need}[i]\le\mathrm{Work}$ 的进程 $P_i$。找不到就转第 $4$ 步。
3. 记录 $P_i$，令 $\mathrm{Work}\gets\mathrm{Work}+\mathrm{Allocation}[i]$，把 $\mathrm{Finish}[i]$ 置真，返回第 $2$ 步。
4. 全部标记为真才安全。还有未完成者却无人可选，说明无法保证它们都按上限取用后再归还。此时状态不安全，实际死锁未必已经发生。进程可能只用到声明上限的一部分就完成了。

为何第 $3$ 步只加原占有量？先借足差额，完成后连同差额一起归还，两笔差额恰好抵消。

$$
\mathrm{Work}'=\mathrm{Work}-\mathrm{Need}[i]
+\bigl(\mathrm{Need}[i]+\mathrm{Allocation}[i]\bigr)
=\mathrm{Work}+\mathrm{Allocation}[i].
$$

> [!note] 补充解释
> 为什么任选合格进程都不用回溯？假设已有一条完整安全序列，把当前也合格的 $P_i$ 从中移到最前。现有空闲量足够它完成，原本排在它之前的进程现在可用的资源只会增加或保持不变，原本排在它之后的进程仍能得到同样多的资源。每一步都能这样交换，所以若某轮遍查未完成者仍无人合格，改选先前的进程也无济于事。参见 [Dijkstra 对安全检查的证明](https://www.cs.utexas.edu/~EWD/transcriptions/EWD06xx/EWD623.html)。

## 单类资源的两条完成路径

> [!example] 只有 $2$ 个空闲实例，哪些进程能先完成？
> 三个进程共享同一类资源，总量为 $2+1+4+5=12$。[^s2p43]
>
> | 进程 | 已占有 | 声明上限 | 还需 |
> |---|---:|---:|---:|
> | $P_1$ | $1$ | $4$ | $3$ |
> | $P_2$ | $4$ | $6$ | $2$ |
> | $P_3$ | $5$ | $8$ | $3$ |
>
> 起初只有 $P_2$ 合格，恰好借走 $2$ 个，归还 $6$ 个，故 $\mathrm{Work}=2-2+6=6$。余下两者都只差 $3$ 个，谁先都行。全部安全序列及每一步的 $\mathrm{Work}$ 如下。[^s4b3]
>
> - $\langle P_2,P_1,P_3\rangle$ 对应 $2\xrightarrow{+4}6\xrightarrow{+1}7\xrightarrow{+5}12$。
> - $\langle P_2,P_3,P_1\rangle$ 对应 $2\xrightarrow{+4}6\xrightarrow{+5}11\xrightarrow{+1}12$。

> [!warning] 易错点
> $12$ 是模拟结束时的总量，实际空闲量仍为 $2$。安全序列证明存在可行的完成顺序，调度器无需照序串行执行。若随后有新申请，应从实际状态开始[处理连续申请](02-successive-resource-requests.md)。

> [!question]- 自测：沿用上表，若 $P_1$ 现在只申请 $1$ 个，能批准吗？
> 不能。虽然 $1\le3$ 且 $1\le2$，试分配后仅剩 $1$ 个，三个进程分别还差 $2,2,3$ 个，谁都不能先完成。撤销试分配，把空闲量恢复为 $2$，把 $P_1$ 的占有量和剩余需求恢复为 $1$ 和 $3$，让它等待。

> [!question]- 自测：从原表分别考虑 $P_3$ 申请 $4$ 个、$P_3$ 申请 $3$ 个、$P_2$ 申请 $1$ 个，处理结果有何不同？
> 第一笔超过 $P_3$ 的剩余需求 $3$，报错。第二笔符合声明，但空闲量只有 $2$，直接等待。第三笔可批准，试分配后 $P_2$ 占有 $5$ 个，只差 $1$ 个，恰能用剩下的 $1$ 个完成，随后 $\mathrm{Work}=1+5=6$，足以依次完成 $P_1$ 和 $P_3$。

> [!info]- 来源
> - slides10.pdf：PDF p.38–43
> - L21.docx：DOCX body 1–80

[^s4b1]: L21.docx-DOCX body 1-23
[^s4b2]: L21.docx-DOCX body 24-44
[^s2p38]: slides10.pdf-PDF p.38
[^s2p39]: slides10.pdf-PDF p.39
[^s2p40]: slides10.pdf-PDF p.40
[^s2p41]: slides10.pdf-PDF p.41
[^s2p42]: slides10.pdf-PDF p.42
[^s2p43]: slides10.pdf-PDF p.43
[^s4b3]: L21.docx-DOCX body 45-80

[本讲目录](../index.md) · [课程目录](../../index.md) · [下一节：02 多类资源的连续申请](02-successive-resource-requests.md)
