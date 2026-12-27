# 025 续跑 01 核验范围

## 公开副本

从项目根目录使用原有 Python 与 NumPy，执行 `python -B src/025/resume01/public.py`。它复核原第 1 条阻断、续跑冻结对象、来源台账、汇总之间的算术关系和按给定区间的首条判定。命令没有配对数据，不能重算拟合、抽样或区间。无需访问上游。公开交付按研究者补充授权限定为原创代码、来源与不可还原逐题记录的汇总及说明。

| 文件 | 字段与口径 |
|---|---|
| summary.csv | 固定 Gemma、LFM、Qwen、SmolLM 和 macro。n 为学生与题目组合数，correct 和 covered 为答对次数、至少一次成功数。Tk、Rk 为各组百分数，delta 为 T−R，B 为共同赔率参照差。D=B8−delta8。beta 为对数赔率变化，residual 为每题平均配平误差。pi 为同列不一致时 T 胜出比例，pair_B8、D_pair 为同列敏感性预期差及缺口，omit_D 为删去该生后的均值。宏行计数加总，其余等权，NA 表示不适用 |
| diagnostics.csv | 每生和 pooled。cell 取 T_only、R_only、both、neither，both_gt、both_eq、both_lt 为双方均覆盖时按 T 相对 R 答对次数细分，不再重复加总。n 为格内数，denom 为全域数，x 和 y 为两组格内总成功数，diff=x−y，delta1 和 delta8 为全域百分点贡献 |
| intervals.csv | 每生与宏平均，value 为实测或拟合点估计。lower 和 upper 是 10,000 次整题重采样排序后的第 250、9,750 项，无插值。唯一决策区间为 macro 的 D |
| decision.csv | execution 表示核算核验。minimum 为投入线，positives 为正向人数，min_leave 为留一最小值。stage 为首次命中条款，按未舍入值判断。与上次阻断分开保留 |
| protocol.json、inputs.json | 冻结时点、原方案、顺序、阈值、访问来源、各项摘要和核验时刻。cache 指本机旧 11 件，import 指私下提供的 7 件。Git blob 为原始字节带 blob 头的对象摘要。只列已核准的来源事件，详细读取日志留本机 |
| checks.json、resources.json | 实测计数、容差、人工授权边界和资源快照。内存为进程峰值工作集，时间为秒，大小为字节。没有测整机峰值 |
| manifest.json、delivery_manifest.json | 前者只列四份公开 CSV 的行数、字节数与 SHA-256。后者列本轮公开交付摘要，不含清单本身、导航和对话 |

单次分母为每生每组 10,552 次，覆盖分母为 1,319 题。差和区间单位为百分点。计数与索引逐一精确核验，频率和配平容差 1e−10，逐次统计容差 1e−8 个百分点。

## 本机完整核算

原始 025 的 17 组合成测试沿用历史证据。续跑依次执行新目录的 synthetic.py、resume.py freeze、resume.py execute（显式私有包参数）与 private_check.py，均启用 Python 的 -B 选项。旧网络入口未执行。测试与冻结仅用于本次授权的初始阶段，不要在已锁定目录重做。私有完整复算由旧 rebuild 的算法读取本轮本地完整表清单，旧算法固定打印的 “Public rebuild OK” 是函数原有文本，运行时实际输入为私有副本。

本地另存 9×9 联合表、17 层表、逐列计数、配置审计、作者与计算指标比较、每题 12 整数计重表及 10,000 行逐次拟合结果。各生依次占 x、y、b 三列，b 为同列同时成功数。重采样保持四生整题同抽，重复不删。源 ID、原串、原顺序与对应关系只能在私有端审计。
