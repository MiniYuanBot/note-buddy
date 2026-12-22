"""练习 4.7。运行本文件打印原题、改题的全部策略与价值表。依赖 NumPy。"""
import numpy as np
from math import exp

def poisson(lam):
    p = [exp(-lam)]
    for k in range(1, 20):
        p.append(p[-1] * lam / k)
    return p + [1-sum(p)]  # 末格聚合不少于 20 的尾部

def site(demand, returns):
    P, income = np.zeros((21, 21)), np.zeros(21)
    for s in range(21):
        for d, pd in enumerate(poisson(demand)):
            rent = min(s, d)
            income[s] += 10 * rent * pd
            for r, pr in enumerate(poisson(returns)):
                P[s, min(20, s-rent+r)] += pd * pr
    assert np.allclose(P.sum(axis=1), 1)
    return P, income

def solve(modified):
    P1, R1 = site(3, 3)
    P2, R2 = site(4, 2)
    i, j = np.indices((21, 21))
    a = np.arange(-5, 6)[:, None, None]
    x, y = i-a, j+a
    ok = (x>=0) & (y>=0) & (x<=20) & (y<=20)
    cost = 2*np.abs(a) - 2*modified*(a>0)
    cost = cost + 4*modified*((x>10).astype(int)+(y>10))
    def backups(v):
        future = R1[:, None] + R2[None, :] + 0.9*(P1 @ v @ P2.T)
        return np.where(ok, future[x.clip(0,20), y.clip(0,20)]-cost, -np.inf)
    v, pi = np.zeros_like(i, float), np.zeros_like(i)
    for it in range(100):
        while True:
            new = backups(v)[pi+5, i, j]
            err = np.max(np.abs(new-v))
            v = new
            if err < 1e-10:
                break
        q = backups(v)
        best = np.argmax(q, axis=0)-5
        improve = q.max(axis=0)-v > 1e-8
        if not improve.any():
            return pi, v, it, np.max(abs(q.max(axis=0)-v))
        pi = np.where(improve, best, pi)
    raise ArithmeticError("策略未稳定")

if __name__ == "__main__":
    np.set_printoptions(linewidth=180, precision=2)
    for modified in (False, True):
        pi, v, steps, residual = solve(modified)
        print("改题" if modified else "原题", "策略改变轮数", steps, "最大残差", residual)
        print("行对应第一店从 20 到 0，列对应第二店从 0 到 20")
        print(pi[::-1], v[::-1], sep="\n")
        for state in [(0,0), (10,10), (11,9), (15,5), (5,15), (20,20)]:
            print(state, int(pi[state]), round(float(v[state]), 3))
