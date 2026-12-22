# 10 TRPO、PPO、GAE 与 DDPG

[课程目录](index.md) · 上一讲 [策略梯度方法](09-policy-gradient.md) · 下一讲 [多智能体强化学习](11-marl.md)

## 1. 步长为何不能只看参数距离（第 1–14 页）

REINFORCE 直接按梯度上升，基线降低方差，Actor-Critic 用估值提供反馈。A2C 用优势和同步批次，A3C 使用异步工作者。若一次更新后策略大幅退化，新策略采到的经验也变差，后续恢复困难。

![相同均值移动对两种方差的影响](assets/10/gaussian.png)

第 9–10 页两组高斯策略均值都右移 $1$，左侧窄分布重叠少，右侧宽分布重叠多。**补充计算**，方差相同时 $D_{\rm KL}(\mathcal N(m,\sigma^2)\|\mathcal N(m+\Delta,\sigma^2))=\Delta^2/(2\sigma^2)$。当 $\sigma$ 从 $0.3$ 变到 $3$，同一位移的散度缩为百分之一。

设旧策略为 $\pi$，新策略为 $\pi'$。每个状态的相对熵为
$$
D_{\rm KL}(\pi\|\pi')[s]=\sum_a\pi(a\mid s)\log\frac{\pi(a\mid s)}{\pi'(a\mid s)}.
$$
可用旧策略的样本求平均。若旧策略常用的动作在新策略下接近零概率，惩罚会很大。KL 非对称，这一方向和交换新旧后的量不同。

## 2. 先求真实性能差，再构造代理目标（第 15–30 页）

设初始分布相同、奖励有界、$0\le\gamma<1$。定义 $J(\pi)=\mathbb E_\pi G_0$，$A_\pi=q_\pi-v_\pi$，以及未归一化访问量 $\rho_\pi(s)=\sum_{t\ge0}\gamma^t\Pr_\pi(S_t=s)$。终止后补吸收态。归一化版本 $d_\pi=(1-\gamma)\rho_\pi$ 总质量为 $1$。

**性能差引理**。沿新策略的轨迹评价旧策略的优势，
$$
\begin{aligned}
\mathbb E_{\pi'}\sum_{t\ge0}\gamma^t A_\pi(S_t,A_t)
&=\mathbb E_{\pi'}\sum_{t\ge0}\gamma^t[R_{t+1}+\gamma v_\pi(S_{t+1})-v_\pi(S_t)]\\
&=J(\pi')-\mathbb E_{\pi'}v_\pi(S_0)=J(\pi')-J(\pi).
\end{aligned}
$$
首个等号使用条件期望，第二个等号中所有中间价值抵消，尾项有界且折扣趋零。最后一步只要求起点分布相同。

记 $\bar A(s)=\sum_a\pi'(a\mid s)A_\pi(s,a)$。真实增益为 $\sum_s\rho_{\pi'}(s)\bar A(s)$。以旧状态访问量代替未知的新访问量，再对动作做重要性采样，得到
$$
L_\pi(\pi')=J(\pi)+\sum_s\rho_\pi(s)\bar A(s)
=J(\pi)+\frac1{1-\gamma}\mathbb E_{s\sim d_\pi,a\sim\pi}
\left[\frac{\pi'(a\mid s)}{\pi(a\mid s)}A_\pi(s,a)\right].
$$
需旧策略覆盖新策略。比率对动作分布是精确改写，误差来自状态分布替换。若只优化增益，可去掉常数与正比例因子。**第 16、20、22–25 页记号辨析**，有的页面写含基准的 $L$，有的只写增益，访问量也有两种归一化，混用会差一个 $J(\pi)$ 或 $1-\gamma$。

### 单调提升下界的完整推导

令 $\epsilon_A=\max_{s,a}|A_\pi(s,a)|$，$\alpha=\max_sD_{\rm TV}(\pi,\pi')[s]$，其中 $D_{\rm TV}(p,q)=\tfrac12\sum_x|p(x)-q(x)|$。

1. 旧策略下优势均值为零，故 $|\bar A(s)|=|\sum_a(\pi'-\pi)A_\pi|\le2\alpha\epsilon_A$。**这是得到二次界的关键**，若只界成 $\epsilon_A$，还缺一个 $\alpha$。
2. 从相同起点耦合两条轨迹。在状态相同时可令动作不一致的概率至多为 $\alpha$，动作也相同就共用转移随机性。到第 $t$ 步曾分叉的概率至多 $1-(1-\alpha)^t\le t\alpha$，因此状态分布的 TV 距离也至多 $t\alpha$。
3. 由三角不等式，$D_{\rm TV}(d_{\pi'},d_\pi)\le(1-\gamma)\alpha\sum_t t\gamma^t=\gamma\alpha/(1-\gamma)$。其中 $S=\sum_{t\ge0}t\gamma^t$，相减得 $(1-\gamma)S=\sum_{t\ge1}\gamma^t=\gamma/(1-\gamma)$。
4. 将状态差和优势界相乘，
$$
|J(\pi')-L_\pi(\pi')|
\le\frac{2D_{\rm TV}(d_{\pi'},d_\pi)}{1-\gamma}\|\bar A\|_\infty
\le\frac{4\gamma\epsilon_A}{(1-\gamma)^2}\alpha^2.
$$
自然对数下由 Pinsker 不等式 $\alpha^2\le\tfrac12D_{\rm KL}^{\max}(\pi\|\pi')$，故可取 $C=2\gamma\epsilon_A/(1-\gamma)^2$，得到 $J(\pi')\ge L_\pi(\pi')-C D_{\rm KL}^{\max}$。使用更松的 $\alpha^2\le D_{\rm KL}^{\max}$ 即原论文常见的系数 $4$。

在旧策略处下界与真值相等，若精确地提高该下界则真性能不会降低。实际算法常用样本平均 KL 代替最大 KL，又有函数近似和有限样本误差，因此没有每步必升的无条件保证。

## 3. TRPO 的局部约束优化（第 31–37 页）

信赖域策略优化（Trust Region Policy Optimization）最大化代理目标，约束旧状态下的平均 KL 不超过 $\delta$。令 $x=\theta-\theta_{\rm old}$，$g$ 为代理目标梯度，$H$ 为平均 KL 的 Hessian。旧点处 KL 和一阶导为零，局部保留
$$
\max_x g^\top x,\qquad \tfrac12x^\top Hx\le\delta.
$$
对拉格朗日函数 $g^\top x-\nu(x^\top Hx/2-\delta)$ 求导得 $g=\nu Hx$。若 $H$ 正定且 $g\ne0$，最优点在边界，代回解出
$$
x_*=\sqrt{\frac{2\delta}{g^\top H^{-1}g}}H^{-1}g.
$$

**TRPO 伪代码**

1. 用旧策略采轨迹，估计优势并固定旧动作概率。计算代理目标梯度 $g$，若梯度为零可跳过。
2. 通过 Hessian 向量积和共轭梯度近似解 $Hy=g$，必要时加小的对角阻尼。按上式缩放 $y$。
3. 从完整步开始回溯线搜索，每次乘 $0<c<1$。用真实网络重新算样本平均 KL 与代理增益，接受满足约束且改善目标的候选。没有合格步则保留旧策略。
4. 拟合价值网络再收集新样本。重复求积与线搜索费时。**第 37 页辨误**，显式 Hessian 才占 $O(d^2)$，共轭梯度可以只调用矩阵向量积，标准实现无需存整矩阵。

## 4. PPO、GAE 和联合训练（第 38–47 页）

近端策略优化（Proximal Policy Optimization，PPO）改用一阶优化。记 $r_t(\theta)=\pi_\theta(A_t\mid S_t)/\pi_{\rm old}(A_t\mid S_t)$，这个 $r_t$ 是概率比。PPO-Penalty 最大化 $\mathbb E[r_t\hat A_t]-\beta\bar D_{\rm KL}$，实际 KL 过大就调高 $\beta$，过小则降低，讲义示例分别乘 $1.5$ 和除以 $2$。

**PPO-Clip** 最大化
$$
L^{\rm clip}=\mathbb E_t[\min(r_t\hat A_t,\operatorname{clip}(r_t,1-\varepsilon,1+\varepsilon)\hat A_t)].
$$
取较小值是选择保守的收益估计。比率本身依然可能越界。

**广义优势估计**（Generalized Advantage Estimation，GAE）。令 $\delta_t=R_{t+1}+\gamma V(S_{t+1})-V(S_t)$。冻结旧价值参数，$n$ 步优势为
$$
\hat A_t^{(n)}=\sum_{k=0}^{n-1}\gamma^k\delta_{t+k}
=\sum_{k=0}^{n-1}\gamma^kR_{t+k+1}+\gamma^n V(S_{t+n})-V(S_t).
$$
按第 07 讲的方法以 $(1-\lambda)\lambda^{n-1}$ 混合，末项接收剩余权重。对每个误差求总系数得到
$$
\hat A_t^{\rm GAE}=\sum_{k\ge0}(\gamma\lambda)^k\delta_{t+k}
=\delta_t+\gamma\lambda\hat A_{t+1}^{\rm GAE}.
$$
$\lambda=0$ 是一步误差。$\lambda=1$ 在完整片段上为 $G_t-V(S_t)$。小 $\lambda$ 更依赖 Critic，长回报可能有大方差。**补充例**，若最后两步误差为 $2,-1$，$\gamma=0.9,\lambda=0.8$，则两步优势依次为 $1.28,-1$。真正终止时续值清零，因批次长度截断时要保留末状态自举，但不能跨重置累积误差。

**训练伪代码**

1. 固定旧策略采一批轨迹，保存状态、动作、奖励、终止标志、旧对数概率和旧价值。倒序算 GAE，固定回归目标 $\hat R_t=\hat A_t+V_{\rm old}(S_t)$。
2. 把本批打乱分成小批，做若干轮较小步长的更新。每轮重算新对数概率，$r_t=\exp(\log\pi_\theta-\log\pi_{\rm old})$，分母始终为采样版本。
3. 若共享主干，最小化 $\mathcal L=-L^{\rm clip}+c_v\mathbb E[(V-\hat R)^2]-c_e\mathbb E[H(\pi_\theta)]$，其中 $H=-\sum_a\pi_a\log\pi_a$。负熵项鼓励探索。分别训练时也保持策略上升、价值损失下降的方向。
4. 同一批完成多轮后刷新行为策略并重新采样。**第 43、47 页辨析**，短期重复利用同批数据不等于可无限混用任意旧轨迹。若数据来自多个版本，只在训练开始时用当前模型重算“旧概率”可能不等于实际行为概率。

## 5. 并行 PPO 和裁剪分段题（第 48–68 页）

![多个工作者采集轨迹、提交梯度与同步参数](assets/10/distributed.png)

第 51–54 页将采集拆给 $K$ 个工作者，每个收集约 $n/K$ 条轨迹，计算优势和梯度，主进程聚合后同步模型。另一架构中 AI Server 交互，Dispatch 转发，Memory Pool 暂存轨迹，RL Learner 训练。异步时须追踪版本差。

![正优势与负优势对应的裁剪平台](assets/10/clipping.png)

第 58–67 页的单样本目标可写为
$$
\ell(r,A)=
\begin{cases}
A\min(r,1+\varepsilon),& A\ge0,\\
A\max(r,1-\varepsilon),& A<0.
\end{cases}
$$
负数乘法反转不等号。**补充解题表**，取 $\varepsilon=0.2$。

| 比率 | $A=2$ | $A=-2$ |
|---|---|---|
| $r=0.6$ | $1.2$，仍要提高概率 | $-1.6$，进入平台 |
| $r=1.1$ | $2.2$，线性 | $-2.2$，线性 |
| $r=1.5$ | $2.4$，进入平台 | $-3$，仍要降低概率 |

平台表示这个样本的策略项不再提供该方向梯度，其他样本、共享价值损失和熵仍可改变其概率。第 55–56 页指出，旧策略对某动作概率极小而新策略大幅提高、优势又为负时，$rA$ 会非常负。Dual-Clip 对 $A<0$ 再取 $\max(\ell(r,A),cA)$，$c>1$，限制极端影响，正优势保持原式。

## 6. 连续控制的 DPG 与 DDPG（第 69–86 页）

确定性策略 $\mu_\theta(s)$ 直接给动作。若 $Q^\mu$ 对动作可微、策略对参数可微，且满足求导与积分交换等条件，则对固定起点分布的折扣目标，
$$
\nabla_\theta J=\int\rho^\mu(s)\,[D_\theta\mu_\theta(s)]^\top
\nabla_a Q^\mu(s,a)\big|_{a=\mu_\theta(s)}\,ds.
$$
**补充推导**。对 $v^\mu(s)=Q^\mu(s,\mu_\theta(s))$ 求导，直接动作变化给出上式中的乘积。后续策略变化给出 $\gamma\mathbb E[\nabla_\theta v^\mu(S')\mid s,\mu_\theta(s)]$。递推展开后汇总成访问量。第 72–74 页说不必显式求状态分布导数，其影响已经在递推中处理。使用回放池的行为状态分布时，实际做的是近似更新。

![DDPG 从交互到评论家、行动者及目标参数更新](assets/10/ddpg.png)

**深度确定性策略梯度（DDPG）**

1. 初始化 Actor $\mu_\theta$、Critic $Q_\phi(s,a)$，复制各自目标网络 $\theta',\phi'$，建立回放池。连续动作无需枚举最大值。
2. 执行 $a=\mu_\theta(s)+\mathcal N_t$，按动作范围截断并保存转移。探索噪声可为高斯或具有时间相关性的 Ornstein–Uhlenbeck 噪声。
3. 抽小批，用目标网络生成 $y=r+\gamma(1-d)Q_{\phi'}(s',\mu_{\theta'}(s'))$。最小化 $\mathbb E[(y-Q_\phi(s,a))^2]$。
4. 固定 Critic 参数，让动作方向的梯度通过 Critic 回到 Actor，最小化 $-\mathbb E_s Q_\phi(s,\mu_\theta(s))$。这里使用当前 Actor 的动作，区别于训练 Critic 时的数据动作。
5. 软更新 $\theta'\leftarrow\tau\theta+(1-\tau)\theta'$、$\phi'\leftarrow\tau\phi+(1-\tau)\phi'$，$0<\tau\ll1$。反复采样与训练。输入量纲差异大时可归一化，评估通常去噪。

| 方法 | 策略与数据 | 控制更新的做法 |
|---|---|---|
| TRPO | 随机，近期同策略 | KL 约束、共轭梯度与线搜索 |
| PPO | 随机，短批复用 | 比率裁剪或 KL 惩罚 |
| DDPG | 确定性目标，带噪行为，异策略 | 动作梯度、回放及双目标网络，易受估值误差影响 |

**原论文核对**。[TRPO 定理与实现](https://proceedings.mlr.press/v37/schulman15.html)、[GAE](https://arxiv.org/abs/1506.02438)、[PPO](https://arxiv.org/abs/1707.06347)、[DPG](https://proceedings.mlr.press/v32/silver14.html)、[DDPG](https://arxiv.org/abs/1509.02971)。

---

[课程目录](index.md) · 上一讲 [策略梯度方法](09-policy-gradient.md) · 下一讲 [多智能体强化学习](11-marl.md)
