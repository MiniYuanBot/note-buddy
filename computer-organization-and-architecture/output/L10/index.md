---
schema_version: 1
type: "lecture-index"
title: "L10 同态加密加速与大模型推理"
aliases: ["L10 同态加密加速与大模型推理"]
course: "coa"
lecture: "L10"
excerpt: "计算机组织与体系结构 L10 同态加密加速与大模型推理"
tags: ["计算机组织与体系结构"]
---

# L10 同态加密加速与大模型推理

[课程目录](../index.md)

同态加密（FHE）让服务器不解密就能在密文上计算，但计算量和数据量都膨胀了几个数量级。本讲以 KeySwitch 等额外开销为线索，演示怎样用体系结构与系统知识把它变快。路径是：先理解 CKKS 的数据表示（槽位、RNS、NTT）和 Rescale、Bootstrapping、KeySwitch 等维护开销（01–02），再把开销归纳为工作量 $C$、数据字节 $D$、利用率 $u$ 的统一性能模型（03）；然后沿“少算、少搬数据、用好硬件”三条主线看 FHEFusion、CipherPrune、WPC、HyperDrive、Helios、TensorFHE、FAST 等案例（04–06），在密文大模型推理系统 HELM 中综合（07），最后把同一框架迁移到明文大模型推理（08）。需要的前置知识是流水线与 RAW 冒险、存储层次、GPU 的 SIMT/Warp 执行模型，以及矩阵乘法和取模运算。

## 章节导航

- [01 同态加密的数据表示](chapters/01-fhe-data-representation.md)：CKKS 编码、旋转选择与 RNS 数据表
- [02 噪声预算与密钥切换](chapters/02-noise-budget-and-keyswitch.md)：Rescale 耗层、刷新与 KeySwitch 读密钥
- [03 统一性能模型](chapters/03-unified-performance-model.md)：用 C、D、u 与额外开销估算时间并判断瓶颈
- [04 少算：改写与剪枝](chapters/04-reducing-computation-rewrite-and-prune.md)：等价改写降乘法深度，剪枝降阶需验证质量
- [05 GPU 背景与少搬数据](chapters/05-gpu-background-and-data-movement.md)：GPU 占用率与存储层次，三案例少搬数据
- [06 用好硬件：TensorFHE 与 FAST](chapters/06-hardware-utilization-tensorfhe-fast.md)：NTT 矩阵化用 Tensor Core，FAST 可调字长
- [07 密文大模型推理 HELM](chapters/07-encrypted-llm-inference-helm.md)：LLM 推理背景与 HELM 的三类优化
- [08 明文大模型推理的迁移](chapters/08-plaintext-llm-inference-transfer.md)：用 C/D/u 分析九篇明文 LLM 推理研究

## 本讲小结

### 概念地图

FHE 的数据表示带来额外开销，统一性能模型把这些开销拆成可以分别下手的几项，三条优化主线在 HELM 中合在一起，再迁移到明文大模型推理：

```mermaid
flowchart TD
  REP["FHE 数据表示<br/>槽位 / RNS / NTT"] --> OV["额外开销<br/>Rescale / Bootstrapping / KeySwitch"]
  OV --> M["统一性能模型<br/>C、D、u 与额外开销"]
  M --> C["少算：减 C<br/>FHEFusion / CipherPrune"]
  M --> D["少搬：减 D、提 u_b<br/>WPC / HyperDrive / Helios"]
  M --> U["用好硬件：提 u_c<br/>TensorFHE / FAST"]
  C --> H["HELM 密文 LLM 推理"]
  D --> H
  U --> H
  H --> P["明文 LLM 推理<br/>Prompt Cache / ZipServ / Sarathi-Serve"]
```

### 按瓶颈选机制

先测出瓶颈落在哪一项，再选机制；每种机制都有必须一起核算的代价。

| 测到的现象 | 改变哪一项 | FHE 案例 | 明文 LLM 案例 | 必须核算的代价 |
| --- | --- | --- | --- | --- |
| 运算冗余、乘法深度超出层预算 | 减 $C$ | FHEFusion（深度 $27\to13$）、CipherPrune | Prompt Cache、CacheBlend、ALISA | 剪枝、稀疏、部分重算都要验证质量 |
| 数据放不下、跨接口字节多 | 减 $D$ | WPC、HELM 基础权重块、Helios | ZipServ、InfiniGen | 恢复权重或预测所需项的开销 |
| 字节不多但访问零碎 | 提 $u_b$ | HyperDrive 预先转置、TensorFHE 批处理布局 | DistServe | 布局变换与 KV 迁移的成本 |
| 计算单元频繁停顿 | 提 $u_c$ | TensorFHE 矩阵化、FAST 可调字长 | Sarathi-Serve、DECA | 算术量增加、时延目标与数据就绪依赖 |

### 核心公式

| 公式 | 含义 | 出处 |
| --- | --- | --- |
| $\mathrm{Dec}\big(\mathrm{Eval}(f,\mathrm{Enc}(x))\big)\approx f(x)$ | CKKS 的正确性，结果是近似的 | [01](chapters/01-fhe-data-representation.md) |
| $T_{\rm comp}=\frac{C}{P\times u_c}$，$T_{\rm data}=\frac{D}{B\times u_b}$ | 计算时间与数据搬运时间 | [03](chapters/03-unified-performance-model.md) |
| $T_{\text{阶段}}\approx\max\left[\frac{C}{P\times u_c},\frac{D}{B\times u_b}\right]+T_{\rm overhead}$，$T_{\text{总}}\approx\sum T_{\text{阶段}}$ | 阶段内重叠取较慢项，阶段之间相加 | [03](chapters/03-unified-performance-model.md) |
| $W_{\max}\approx\left\lfloor\frac{R_{\rm SM}}{32\cdot r}\right\rfloor$ | 只看寄存器约束时，一个 SM 可驻留的 Warp 数 | [05](chapters/05-gpu-background-and-data-movement.md) |
| 蝶形 NTT $O(N\log N)$ → 矩阵形式 $O(N^2)$ | 复杂度升高，但停顿减少，NTT 总周期约减 32.3% | [06](chapters/06-hardware-utilization-tensorfhe-fast.md) |
| $a=\sum_{i=0}^{3}a_i\,2^{8i}$，$A\mathbf x=\sum_{i,j}2^{8(i+j)}(A_i\mathbf x_j)$ | 32 位整数拆成 8 位片段在 Tensor Core 上相乘再重组 | [06](chapters/06-hardware-utilization-tensorfhe-fast.md) |
| $\mathrm{softmax}\left(\frac{QK^T}{\sqrt{d}}+\text{mask}\right)V$ | Attention 输出 | [07](chapters/07-encrypted-llm-inference-helm.md) |

## 不确定事项

- FAST：新 KeySwitch 算法需同时读取的评估密钥份数，转写中似乎是 32，但识别噪声大，正文只写“多份”；把图例 KLSS 对应到 CRYPTO 2023 的 Kim–Lee–Seo–Song 方法依据的是外部知识，已标为补充解释。
- section-1 中“RNS 依据中国剩余定理”是外部补充：转写只说“通过什么定理”，已保留补充解释标签。
- 以下数字只来自口述且转写有噪声，正文都标明是讲者口述，不当作基准数据：评估密钥约 280 MB；WPC 的 80 GB 只放得下 ResNet-20 规模、压缩后低于 40 GB；HELM 进展里的约 2 小时、8 卡 70–80 秒、单卡 1 分钟以内；Helios 在新卡上低于 10 ms、A100 约 11 ms。
- section-5 对显存容量的举例（A100 80 GB、H100 96 GB、新卡约 200 GB）在转写中有误识别，只作量级说明。
- DECA 的 1.82 倍是由 124.6/68.3 算出的，幻灯片本身只给了两个时间；FPGA 问答在讲到定制 V80 卡时被截断，这部分没有写入。

> [!info]- 来源
> - L10-Guest-Lecture.pdf：PDF p.1, 3, 7–77
> - L10.docx：DOCX body 1–355
