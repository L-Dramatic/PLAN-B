# 008 字段与复算边界

[任务](TASK.md) · [协议](protocol.json) · [清单](inputs.json) · [核验](checks.json) · [报告](REPORT.md)

## 从公开分片复核

在仓库根目录使用常规 Python 3.11 以上标准库，保持断言开启。无需 001 至 007 的私有文件。

```shell
python src/008/rebuild.py
```

[重建程序](../../src/008/rebuild.py)从本轮分片重新训练 AIME WR U 表并核对来源和动作摘要，检查配对、预算、最高集合得分、动作与得分关系，从分片恢复 13 张 CSV 并逐字节比较。[计算公式](../../src/008/metrics.py)使用正部求和。[独立实现](../../src/008/alternate.py)、[逐次核验](../../src/008/verify.py)与[枚举核验](../../src/008/audit.py)在本地读取对应锁定证据。协议中的私有执行命令仅供审计，需原始锁、只读快照和未使用的输出目录。不得重跑采样入口。

公开数据可复算状态条件下的所有统计与主判。无法公开还原原始判等、槽号、单条费用、原始票表、赢家身份、先导信号的真实来源或模型生成过程。旧轮次完整保留。私有证据用同一匿名键定位，含原轨迹锁、两路支出和原序列、完整有序计票、验证统计、时间与异常凭据。公开文件不含逐候选标签或题目文本。

## 逐行配对

- 两个目录均按 `{dataset}-{model}-{regime}-b{block}-p{part}.csv` 切分。dataset 为 AIME 或 BRUMO，模型 M14、G20 单独统计，regime 为 WR 或 NR。每题集每模型按 qid 字典序切三片，每片十题，每题四块，每块连续 500 次。trial 从 1 开始，block 为向上取整的 trial/500。qid 是历史匿名文本，按字符串保留前导零。五元键为 dataset、model、qid、trial、regime，另核对 block。两种回放有依赖，不视为独立加倍。
- [来源表](source_policy.json)按模型和 T、TA、TB、T0 分表，分别使用 S、A、B、常数。每格 rows、questions、positive、negative、net、action 为支持行数、不同题数、C−I 正分和、负分和、有符号总分与动作。精确净分大于零才选 C。每行等权。来源的时间、实现摘要和历史输入锁随表保存。
- [先导区](pilot/)只含键、A、B、S 和四张来源表的动作 I 或 C。A 指两个初答类别相同，B 指费用和严格超过 15,625。S 必须按两位字符串读取。模型只用于选表，键只用于配对。动作在评分前写入，以[摘要](actions.json)绑定来源表。历史文件是混合对象，解析容器与决策函数取值分开，后者无正确性和续答输入。
- [事后区](repeat/)的 same_slot 为前两次付费命中同一原槽，Qstar 为有效组池全体父费用和大于 250,000，full_pool 指 V 与有效组池按槽集合相等。无一进入选择。I/C/L/T 的 top、in、U、F 为最高集合大小、正确入围位、均分的精确正确分、原顺序首见正确位。T 与 TA、TB、T0 均可直接按先导动作取对应路线的所有结果。
- I/G/T 的 n、unique、parent、child、cost、remain、stop、exact_exhausted 为纳入次数、不同槽数、父费、续费、总费、余额、停止原因、恰用满且池尽位。I 计初答，G 计完整组，C 与 L 共用 G，T 取选中路线。budget 表示首超额，exhausted 表示无放回池尽。所有费用均为模拟生成 token。两次初答已计入，WR 重复逐次计费。
- TI、TC、TL 比较从固定基线变为 T，set 指最高集合变化，flip 指首见赢家变化。kind 的 same 表示有序最高表相同，both_tied 表示两边均平票但有序表不同，to_tie、from_tie 为进入、退出平票。其余唯一赢家切换按纠正 rescue、损害 loss、错换错 wrong_switch 区分。均分改善和损害以精确得分差为准。

## 汇总表

所有分数以整数或约分的有理数字符串为准。pp 是百分数或百分点展示，准确率乘 100，差值以百分点计。U 与 F 独立汇总，共用同一动作。每题先在指定重复范围求平均，各题等权。下述 total 等计分和均为未乘 100 的分值。

| 表 | 字段与读法 |
| --- | --- |
| [summary](summary.csv) | 各固定路线、选择表与固定配对差。metric 左减右，n 行数，total 有符号和，positive、negative 为正、负部分之和，squares 平方和，up、down、zero 按符号计行。mcse_pp 仅用于固定差，按题内无偏方差合成。 |
| [actual](actual.csv) | 实际成绩。I、C、L、T、TA、TB、T0 为总分。best 列出并列最高固定路线。G 是精确百分点，strict 为严格正位。T_minus_TA/TB 是分数和之差。各表后缀 C 为选择 C 次数，mixed 为两种动作均出现的题数。W 是同题内匹配增量，单位为百分点。question_oracle 为逐题事后选固定 I/C 相对全体最佳 I/C 的空间，不能用作当次动作的上界。 |
| [policies](policies.csv) | 仅事后上界。V_T、V_TA、V_TB、V_T0 是四种划分各自可达的最优平均分，V_pct 为四状态上界百分数。H 相对最佳 I/C/L，IC_space 相对最佳 I/C，gap 相对冻结 T，均为精确百分点。无目标训练部署表。 |
| [states](states.csv) | 各状态覆盖和 C−I 差，net 为分数和。T_minus_I 为 T−I 总分。same_slot 是与状态重叠的诊断层，不参与四格求和。 |
| [diagnostics](diagnostics.csv) · [question_pairs](question_pairs.csv) | 每题支持行数 n_状态、D_状态 净分、各法和各差总分、动作次数、题内 W 贡献及各配对详细矩。 |
| [blocks](blocks.csv) · [block_pairs](block_pairs.csv) | subset 为块号，每题 500 次，U 主检查与固定差误差。 |
| [leave_one_out](leave_one_out.csv) · [sensitivity](sensitivity.csv) | subset 分别为删除的单题和三个互不叠加的独立筛选条件。rest27 固定删任务指定三题。Q 指题数，空集 NA。每次重取最佳固定基线，动作表不变。 |
| [budget](budget.csv) | 各法 cost、remain、n 的合计、均值、极值、最近秩中位数与第 90 百分位。C_actions 仅记选择 C，固定 L 走 G 但不计 C。exhausted、exact_exhausted 为池尽数和其中恰用满数，count_two 仅对 n 计恰两次。 |
| [examples](examples.csv) | 按条件、规则、基线、得分差符号和改判类型，取 qid、trial 最早的变化实例。sign 为 T 减基线的符号。所有其余反例仍在逐次区。 |
| [decision](decision.csv) | 仅 BRUMO。space、transfer 分别指 H、G 达到 0.25，varying 为 T 非常数，beats 为严格优于。每种回放检查 36 项严格正、全体 U 的 W 严格正，三子集共 12 项严格正。failures 逐一列未过位置。passed 仅为科研筛查，计算核验另看 checks.json。 |
