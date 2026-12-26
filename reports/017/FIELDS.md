# 017 公开复算与字段

在仓库根目录运行 `python -B src/017/rebuild.py`。使用 Python 3.14 标准库，保留断言与 LF 字节，无需私有数据。预期为 `Public exact match 15 tables 16440 scores stop_space`。程序独立从合成空间重新构造参数、票型和赢家，从匿名题表、成绩表、题集聚合的带标组合数重算选择、主判及分解。19 张 CSV 中，15 张逐字节重建，3 张为这些统计输入。另有 examples.csv 的逐题局部反例标识，只能由私有带标表定位。读取所有文件时保留 qid、票型、类型的前导零。NA 代表无对应样本。精确分数按整数或分数解析，切勿转成固定宽度整数再乘加。

## 组合计数与单位

H 为 HMMT Feb 2025，A 为 APO_AIME24。模型 4 为 Qwen3-4B-Instruct-2507，1 为 Qwen3-1.7B。每套 30 题，稳定匿名键 qid。每题取两边独立的无放回四位置子集。组合分母 D = 113806224000000。正确质量的缩放分母 Q = 840D = 95597228160000000。命中并列第一时只取一份 840/k，k 是获胜的不同答案数。缺席为零。safe 表示未选中 No、ERR、空串或零长的组合，分母仍用原 D 或 Q。所有 G、U、pp、增量与贡献使用正确率百分点。accuracy、probability、coverage 为比例，pct 是百分数，display 为展示小数。

## 参数与匿名输入

- [parameters.csv](parameters.csv) 列全部 653 个 (w,b)，sid 为全域赢家签名编号，representative 标记规范代表。按 b 小、距等权近、w 大依次优先。允许不同原参数映射到同一 sid。B 对应 b=0，P 包含全部代表。
- [patterns.csv](patterns.csv) 的 zid 为规范票型编号。Z 用竖线分隔各不同答案的两位计数 xy，第一位是模型 4 票数，第二位是模型 1 票数。重复的 xy 仍为不同答案。answers 为答案数，types 为不同计数对数。
- [winners.csv](winners.csv) 由 sid 与 zid 联合索引。winning 以相同编码保留全部赢家，重复出现次数就是该类型获胜答案数，k 为总赢家数。
- [questions.csv](questions.csv) 每题一行。work4、work1 为各自期望生成 token，均按 4 倍池均值。hit 是八票包含金标的组合数，safe 为无特殊位置的组合数，safe_hit 为两者交集。三者除以 D。
- [scores.csv](scores.csv) 共 60 × 274 行，键为 target、qid、sid。correct840 与 safe840 分别为全体及无特殊位置组合上的 840 倍正确质量，denominator 为 Q。无随机重复。
- [marked.csv](marked.csv) 按题集、zid、抽中金标类型 g4 与 g1 聚合组合数 mass、safe。仅在题集层汇总。00 表示八票中金标缺席。每题集 mass 和为 30D。对照赢家表，g 在 winning 中时取 mass × 840/k，不能额外乘以同型赢家重数。程序核对两种口径下每一签名与逐题成绩和一致。

## 主判与迁移

- [source_scores.csv](source_scores.csv) 按来源和签名列代表 w、b，linear 标记是否线性，mass840 为 30 题总正确质量乘 840。accuracy = mass840/(30Q)。
- [selection.csv](selection.csv) 同时锁定两方向完整选择与删题重选。source 为拟合集，omit 为 all 或从该来源删除的匿名键。B、P 为两族选定编号，w0 为线性权重，w_plus、bonus 为扩展权重与奖励。选择锁摘要见 [inputs.json](inputs.json)。
- [transfer.csv](transfer.csv) 每方向一行。target 为被评估集，n 为目标题数。B、P、weight_only 分别为来源线性、来源扩展、仅改为扩展权重且 b=0 的签名。target_B、target_P 为目标自身最优签名。四个 pct 列给出上述两对在目标上的成绩。U_target 为后两者差。G 为前两者差。weight 是仅改权重的差，bonus 是再加奖励的差。vs_target_B 是来源 P 减目标最优 B。clean 屏蔽特殊组合的差，保持原选择。
- [leave_one_out.csv](leave_one_out.csv) 每次移除一道题，removed_from 为其题集。HA 与 AH 前缀对应 H→A 和 A→H。分别重选来源参数或缩小目标分母，方向各占一半，sign 为所得 G 的符号。其余字段同迁移表。
- [decision.csv](decision.csv) 给出两套 U、双向 G 及等权平均、G_clean、平均分解、删题最小最大值、最不利删除键 worst 和符号数。space_ok 检查 U≥0.50，gain_ok 检查 G≥0.25，both_positive 检查两方向严格正，loo_ok 和 clean_ok 分别检查删题最小值与 G_clean 严格正。verdict 按任务顺序取 stop_space、stop_transfer、discuss。

## 诊断与贡献

- [by_question.csv](by_question.csv) 为两方向各题固定选择的 B、仅改权重 mid、P 的 840 倍正确质量，以及两端 clean 质量。G_row 为该题差，G_contribution 和 clean_contribution 均以 60 题为分母分摊，求和恢复全局指标。
- [concentration.csv](concentration.csv) 给出固定全体参数的题级符号数。top 为前两项正贡献键，top_sum、rest 为对应合计和余项。bottom 与 bottom_value 为最小贡献键及数值。方向行也按 60 题分母计算，以便相加。
- [gold.csv](gold.csv) 按金标在抽中八票里的来源分组。none、only4、only1、both 分别为缺席、仅模型 4、仅模型 1、两边都有。[change.csv](change.csv) 优先判定赢家集合相同 same，余下分两端均唯一 unique 和涉及并列 tie。[pattern.csv](pattern.csv) 以 zid 分组。各表按 target 对应输入方向。mass 是组合数，probability 是该组占 30D 的比例。B840、P840 与 delta840、safe_delta840 是各端及差值的缩放质量。pp 为 delta840 × 100/(30Q)。
- [loss.csv](loss.csv) 只统计相对原来源线性 B，单来源正确答案失去得分且 P 有错误共享赢家的组合，和其余分组有交集。[examples.csv](examples.csv) 逐票型记录正负贡献题数、按符号绝对贡献最大的匿名键和 B_win、P_win。并列时取键最小者。未发布逐题组合直方图。
- [budget.csv](budget.csv) 列目标集各模型期望 token、金标覆盖、特殊组合数 trigger 和触发概率，removed = G − clean。详细输入事件顺序、合成测试和资源口径见 [核验](checks.json)。其中 passed 是执行一致性，screening 为科研判据。
