# 09 策略梯度方法

[课程目录](index.md) · 上一讲 [深度 Q 网络](08-dqn.md) · 下一讲 [TRPO、PPO、GAE 与 DDPG](10-policy-optimization.md)

## 1. 直接优化动作分布（第 1–14 页）

基于价值的方法先估 $Q$ 再据此导出策略。策略梯度（Policy Gradient）直接参数化 $\pi_\theta(a\mid s)$，沿 $\theta\leftarrow\theta+\alpha\nabla J(\theta)$ 提高期望表现。动作分布本身可微，适合随机策略、连续动作、策略结构比价值结构简单的任务。梯度估计方差和步长敏感性是主要困难。

离散动作可设偏好 $h_\theta(s,a)=\theta^\top x(s,a)$，令
$$
\pi_\theta(a\mid s)=\frac{\exp h_\theta(s,a)}{\sum_b\exp h_\theta(s,b)},\quad
\nabla_\theta\log\pi_\theta(a\mid s)
=x(s,a)-\sum_b\pi_\theta(b\mid s)x(s,b).
$$
**补充推导**。先取对数，分子给出当前特征，分母的对数求导后是按策略加权的平均特征。第 01 讲强盗就是只有一个状态、用独热动作特征的情况。

![五格通道与陷阱、金币的位置](assets/09/coin.png)

**找金币题**（第 10–13 页）。机器人只观察四周能否通行，横向五格中第 $1,5$ 格下方为陷阱，第 $3$ 格下方为金币，进入任一即结束。第 $2,4$ 格都只有左右可走，形成感知混淆（perceptual aliasing）。固定朝右会从 $2$ 靠近金币、从 $4$ 靠近陷阱，固定朝左则相反。讲义给出左右各半并在合适位置下行的直觉。

**题设辨析与补充解答**。若到端点仍可识别仅向内的一侧并折返，而中点可识别两侧都通且下方通，则在端点折返、在中点下行，每次回到混淆格都有 $1/2$ 概率到中点，最终成功概率为 $1$。若强制到端点就掉下去，从两混淆格等概率起步，仅随机左右的成功率仍为 $1/2$。能否折返和如何辨认出口很关键。完全可观测有限折扣 MDP 仍存在确定性最优策略。

## 2. 策略梯度定理（第 15–18 页）

设起点分布 $d_0$ 和环境动力学都不依赖 $\theta$，策略可微，支持集稳定，可交换求导与求和。有限折扣任务或满足相应可积性条件的终止任务中，令
$$
J(\theta)=\mathbb E_{S_0\sim d_0}v_\pi(S_0),\quad
\mu_\pi(s)=\sum_{t\ge0}\gamma^t\Pr_\pi(S_t=s,t<T).
$$
若固定起点，$J=v_\pi(s_0)$。这里 $\mu_\pi$ 是未归一化折扣访问次数。**定理**为
$$
\nabla_\theta J(\theta)=\sum_s\mu_\pi(s)\sum_a q_\pi(s,a)\nabla_\theta\pi_\theta(a\mid s).
$$

**证明**。记 $g(s)=\sum_a q_\pi(s,a)\nabla_\theta\pi_\theta(a\mid s)$。从 $v_\pi=\sum_a\pi q_\pi$ 用乘积法则，
$$
\begin{aligned}
\nabla v_\pi(s)
&=g(s)+\sum_a\pi(a\mid s)\nabla q_\pi(s,a)\\
&=g(s)+\gamma\sum_a\pi(a\mid s)\sum_{s',r}p(s',r\mid s,a)\nabla v_\pi(s')\\
&=g(s)+\gamma\sum_{s'}P_\pi(s,s')\nabla v_\pi(s').
\end{aligned}
$$
递推展开为 $g+\gamma P_\pi g+\gamma^2P_\pi^2g+\cdots$。折扣或终止使尾项消失。左乘起点分布，收集相同状态的系数即得定理。策略影响未来访问概率的效应已由递推计入，无需另外对采样轨迹中的状态求导。

## 3. REINFORCE 与基线（第 19–29 页）

用 $\nabla\pi=\pi\nabla\log\pi$ 将动作求和变成按策略采样，再用 $\mathbb E[G_t\mid S_t,A_t]=q_\pi(S_t,A_t)$，
$$
\nabla J=\mathbb E_\pi\left[\sum_{t=0}^{T-1}\gamma^tG_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)\right].
$$
外面的 $\gamma^t$ 从起点折到本时刻，$G_t$ 内部从本时刻向未来折扣。概率分母来自对数求导，不能把 $\nabla\log\pi$ 直接换成 $\nabla\pi$。

**蒙特卡洛策略梯度伪代码**

1. 初始化 $\theta$，冻结本局采样策略，按其生成完整轨迹，令 $G=0$。
2. 从 $T-1$ 到 $0$ 反推 $G\leftarrow R_{t+1}+\gamma G$，保存为 $G_t$。
3. 在采样参数处累加 $g=\sum_t\gamma^tG_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)$。取 $\theta\leftarrow\theta+\alpha g$，生成新局。讲义逐项写更新，这里按同一批次合并，便于对应定理。

**为什么可以减基线**。在状态固定时，任何不依赖当前所选动作的 $b(s)$ 都满足
$$
\sum_a b(s)\nabla_\theta\pi_\theta(a\mid s)=b(s)\nabla_\theta1=0.
$$
于是可把 $G_t$ 换成 $G_t-b(S_t)$。基线适当时减少方差。常用 $\hat v(S_t,w)$，它近似平均表现。策略更新中将基线当常量，不能让该项额外反传到策略。

**带基线版**。在前两步之外另初始化 $w$。对每个时刻保存误差 $e_t=G_t-\hat v(S_t,w)$，策略项改用 $\gamma^te_t\nabla_\theta\log\pi$，价值参数用 $w\leftarrow w+\beta e_t\nabla_w\hat v(S_t,w)$。仍需完整回报。**补充例**，若某动作回报 $4$，该状态平均可得 $6$，则误差 $-2$，尽管收益为正仍应该降低相对偏好。

第 23 页以大数定律说明大量样本有助于估计期望。它不单独保证不断变化的非凸策略优化收敛到全局最优。

## 4. Actor-Critic 和围棋（第 30–38 页）

优势函数 $A_\pi(s,a)=q_\pi(s,a)-v_\pi(s)$ 衡量一次选择比平均好多少。若价值准确，$\mathbb E[\delta_t\mid S_t,A_t]=A_\pi(S_t,A_t)$，因为下一状态价值加当前奖励的条件期望为 $q_\pi$。把完整回报改为一步自举，得到 Actor-Critic（行动者与评论家）。

1. 初始化策略参数 $\theta$、价值参数 $w$。每局取 $I=1$，从起点开始。
2. Actor 采 $A\sim\pi_\theta(\cdot\mid S)$，观察 $R,S'$。Critic 用旧值算 $\delta=R+\gamma\hat v(S',w)-\hat v(S,w)$，终止后续值为零。
3. 更新 $\theta\leftarrow\theta+\alpha I\delta\nabla_\theta\log\pi_\theta(A\mid S)$，$w\leftarrow w+\beta\delta\nabla_w\hat v(S,w)$。
4. 令 $I\leftarrow\gamma I$，$S\leftarrow S'$，直至终止。相较 MC，更新更及时，价值近似误差也会进入策略梯度。

![AlphaGo 各网络的训练数据与初始化关系](assets/09/networks.png)

第 33–35 页中，专家棋谱训练快速走子策略 RPN 和监督策略 SLPN，后者初始化强化策略 RLPN。自博弈得到改进策略并为价值网络 VN 提供局面与胜负。策略网络输出落子分布，价值网络输出标量。**辨析**，第 34 页按 Actor-Critic 的角色讲解，原图的策略梯度和价值回归可分阶段进行，不能因此认定使用了上面的一步 TD 联合更新。参见 [AlphaGo 原论文](https://doi.org/10.1038/nature16961)。

![围棋搜索中的选择、扩展、评价和备份](assets/09/search.png)

**搜索如何使用网络**。第 36–38 页的 MCTS 在树内选择使 $Q(s,a)+u(s,a)$ 最大的动作，
$$
u(s,a)=c_{\rm puct}P(s,a)\frac{\sqrt{\sum_bN(s,b)}}{1+N(s,a)}.
$$
$P$ 是策略先验，$N$ 为边访问次数。扩展叶子后，把价值网络估计和快速模拟胜负按 $(1-\lambda)v(s_L)+\lambda z_L$ 混合，再沿路径更新计数与均值。这一 $\lambda$ 是两种评价之间的混合比例。

## 5. 没有自然终点时优化什么（第 39–68 页）

第 40–48 页把长期系统转成单位时间的奖励率。数据中心权衡吞吐与电力、冷却，信号灯权衡通行量与等待时间，电梯权衡乘客耗时与能耗，库存控制权衡利润、仓储和缺货。做市例中，状态含订单、波动与库存，动作是报价和数量，奖励扣除手续费与库存风险。单靠平均奖励目标并不能自动保证公平或安全，需要把这些代价纳入模型。

**三种表示**。在有界奖励、稳态分布存在且从不同起点收敛到同一稳态时，
$$
r(\pi)=\lim_{H\to\infty}\frac1H\sum_{t=1}^H\mathbb E_\pi R_t
=\lim_{t\to\infty}\mathbb E_\pi R_t
=\sum_s\mu_\pi(s)\sum_a\pi(a\mid s)r(s,a).
$$
若链有周期，时间平均可能存在而中间的单时刻极限不存在。此处 $\mu_\pi$ 是总和为 $1$ 的稳态分布。第 54–64 页重访差分 Sarsa 和十台服务器例，直接用 [函数近似、平均奖励与资格迹](07-approximation.md) 的差分更新，比较接收的即时费用与占用容量的长期代价。

**平均奖励策略梯度的补充证明**。令 $g=r(\pi)$，差分方程为 $v=r_\pi-g\mathbf1+P_\pi v$。求导，把策略概率的导数项合并为 $f(s)=\sum_a q_\pi(s,a)\nabla\pi(a\mid s)$，得到 $\nabla v=f-\mathbf1\nabla g+P_\pi\nabla v$。左乘稳态分布，因 $\mu_\pi^\top P_\pi=\mu_\pi^\top$，价值导数抵消，
$$
\nabla g=\sum_s\mu_\pi(s)\sum_a q_\pi(s,a)\nabla_\theta\pi_\theta(a\mid s).
$$
这里的 $q_\pi$ 为差分动作值。在线实现以 $\delta=R-\bar R+\hat v(S',w)-\hat v(S,w)$ 替代折扣误差，更新均值与价值，Actor 去掉 $I$ 因子。第 67 页的股票例依赖平稳性和充分状态假设，单看当前价格一般不能保证这些条件。

## 6. 连续动作的高斯策略（第 69–72 页）

对标量动作，令 $m=\theta_\mu^\top x(s)$，$\sigma=\exp(\theta_\sigma^\top x(s))>0$，则密度为
$$
\pi_\theta(a\mid s)=\frac1{\sqrt{2\pi}\sigma}\exp\left(-\frac{(a-m)^2}{2\sigma^2}\right).
$$
**补充推导**。取对数得到 $-\tfrac12\log(2\pi)-\log\sigma-(a-m)^2/(2\sigma^2)$，分别求导，
$$
\nabla_{\theta_\mu}\log\pi=\frac{a-m}{\sigma^2}x(s),\qquad
\nabla_{\theta_\sigma}\log\pi=\left[\frac{(a-m)^2}{\sigma^2}-1\right]x(s).
$$
若 $m=1,\sigma=2,a=4,x=1$，两项分别为 $0.75,1.25$。正优势会在这次更新中提高均值和对数标准差。连续情形用密度代替单点概率，策略梯度仍可用采样估计。

---

[课程目录](index.md) · 上一讲 [深度 Q 网络](08-dqn.md) · 下一讲 [TRPO、PPO、GAE 与 DDPG](10-policy-optimization.md)
