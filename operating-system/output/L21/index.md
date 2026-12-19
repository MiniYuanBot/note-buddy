---
schema_version: 1
type: "lecture-index"
title: "L21 银行家算法与死锁处理"
aliases: ["L21 银行家算法与死锁处理"]
course: "os"
lecture: "L21"
excerpt: "操作系统 L21 银行家算法与死锁处理"
tags: ["操作系统"]
---

# L21 银行家算法与死锁处理

[课程目录](../index.md)

还剩一支筷子，为什么有时必须让申请者等一等？沿用 L20 的死锁必要条件和资源分配图，先用银行家算法判断一笔申请能否获批，再用等待关系找出已经形成的死锁并比较解除代价。结合管程、条件变量和信号量的用法，追踪五位哲学家的取筷过程，最后用等待图和双进程资源平面检验超时重试与贪心调度。

## 章节导航

- [01 银行家算法与安全检查](chapters/01-bankers-algorithm.md)：按声明和库存筛查申请，用安全序列决定是否批准
- [02 多类资源的连续申请](chapters/02-successive-resource-requests.md)：用安全序列区分资源不足与试分配后不安全
- [03 死锁检测与恢复](chapters/03-deadlock-detection-and-recovery.md)：沿等待表和分配表查环，比较四种恢复策略
- [04 就餐策略与管程](chapters/04-dining-strategies-and-monitor.md)：比较最后一支筷子的分法，检验管程能否成对取筷
- [05 三态信号量与限座](chapters/05-philosopher-states-and-admission.md)：追踪进食许可，证明四座限制能打破循环等待
- [06 等待图枚举与超时重试](chapters/06-wait-graphs-and-timeouts.md)：按环长和入树枚举等待图，用两把锁检验超时重试
- [07 资源平面与调度选择](chapters/07-resource-plane-and-scheduling.md)：从双进程安全区域推算重试代价，比较调度目标

## 思考题汇总

- [06 等待图枚举与超时重试](chapters/06-wait-graphs-and-timeouts.md)：五个进程陷入死锁的非同构模型
- [06 等待图枚举与超时重试](chapters/06-wait-graphs-and-timeouts.md)：超时后重新调度能消除死锁吗
- [07 资源平面与调度选择](chapters/07-resource-plane-and-scheduling.md)：随机调度下如何估计超时重试的开销
- [07 资源平面与调度选择](chapters/07-resource-plane-and-scheduling.md)：按净归还量贪心能找到最优安全序列吗

## 本讲小结

回到只剩一支筷子的餐桌。把它交给已有一支的邻人，他吃完就能归还两支。给空手的第五人，等五人都伸手去拿第二支时，谁也无法归还。沿着这一步分配的前后，就能区分三种处理方法。

| 决策时机 | 要查的证据 | 餐桌上的动作 |
|---|---|---|
| 设计规则时预防 | 哪个死锁必要条件被排除了？ | 成对预留使等待者空手，限座使五人无法围成等待环 |
| 批准申请前避免 | 试分配后，能否依次让所有进程完成？ | 暂缓第五人拿第一支，让邻人先凑齐一双 |
| 阻塞后检测与解除 | 谁在等谁，收回哪支筷子能打破等待环？ | 撤销一人的就餐请求，收回筷子交给等它的邻人 |

只把等待者唤醒，筷子仍在原主手上。即使允许回退，也得把失败概率、等待和重做时间计入代价。同样，找到一条安全序列只证明存在完成办法。若要保证每人都能吃到或缩短平均完成时间，还要分别考察公平性和各进程的运行时间。

### 核心公式

| 判断 | 计算 | 含义 |
|---|---|---|
| 能否试分配 | $\mathrm{Request}[i]\le\mathrm{Need}[i]$ 且 $\mathrm{Request}[i]\le\mathrm{Available}$ | 各类分别比较，前者不满足时报错，只有后者不满足时等待 |
| 谁能先完成 | $\mathrm{Need}[i]\le\mathrm{Work}$ | 从未标记的进程中选，初始 $\mathrm{Work}$ 为待检查状态下的可用量 |
| 模拟完成后可用多少 | $\mathrm{Work}'=\mathrm{Work}+\mathrm{Allocation}[i]$ | 补足差额后再收回，净增量等于原占有量 |
| 双进程能否安全完成 | $y\le M-A$ 或 $x\le M-B$ | 总量为 $M$，两进程上限为 $A,B$，持有量为 $x,y$。前式允许第一方先完成，后式允许第二方先完成 |

## 不确定事项

- 双进程资源平面的黑板原图未附。坐标和安全边界据口述推导，点号与区号按本文约定，无法核对原图中 $O_2$ 与 $O_3$、第二区与第三区的相对位置。

> [!info]- 来源
> - slides10.pdf：PDF p.38–47, 49–62
> - L21.docx：DOCX body 1–257
