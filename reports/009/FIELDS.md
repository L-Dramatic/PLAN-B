# PLAN-B 009 数据字典与复算

[报告](REPORT.md) · [任务原件](TASK.md) · [协议](protocol.json) · [输入摘要](inputs.json) · [核验](checks.json)

## 公开复算

在项目根目录，以启用断言的 Python 3.11 以上标准库执行以下命令。本轮实测版本见协议。

```shell
python src/009/rebuild.py
```

[重建程序](../../src/009/rebuild.py)只读本轮 20 对公开分片和用于比对的汇总表。按键核对两侧后，依据 h 和 dS、dD 在其余四折重建评分，按精确并列还原动作，与先导表逐项核对。再由端点重算成绩与成本，重做 200 次删除，逐字节比较全部 11 张汇总 CSV。计算公式见[主程序](../../src/009/primary.py)。私有[第二套算法](../../src/009/alternate.py)和[核验入口](../../src/009/verify.py)由原始 JSON 重新执行。公开文件足以复核主判，无法还原原始答案或检查原题分折、槽序、首见赢家及单票长度是否与上游一致。

## 拆分和量纲

- UTF-8 逗号分隔。按 `f{fold}-b{block}.csv` 分片，每片 2,000 行。fold 为 0 至 4，block 为 seed 整除 25 的结果，seed 为 0 至 99。side 为 A 或 B。以 qid、fold、seed、side 联结，一对一。分类和顺序均按字符串保留，尤其是 qid 前导零及 h 中的点。qid 是 16 位随机十六进制匿名键，只用于配对和诊断。公开次序为折、种子、侧、匿名键。
- S 同组目标，D 互斥组目标，M 票差，E 经验熵，R 随机精确期望，8、14、32 为对应固定前缀，ASC 和 ESC 为自适应参照。所有比值、期望、分差均保留整数或约分分数字符串，可用 `fractions.Fraction` 读取。带 pct、pp 的浮点字段仅展示。缺失的分类计数按零，NA 仅指不适用或分母为零，未删未命中金标的题。
- n 为样本数或行数，y 为 0/1 正确位或其期望，t 为生成 token 的静态长度或期望。各方法共用同侧前缀。汇总表的 y、n、t 加方法后缀表示该范围内**合计**。同一槽可在不同种子中重复出现，合计费用不代表实际生成。D−对照统一为准确率百分点，成本差为 token，成本比为倍数。

## 先导区和事后区

[先导分片](pilot/)只含键、输入票型、折外统计和无金标动作。h 为 8 票正频数降序，以点分隔。rows、questions 为该折训练中该状态的行数和不同题数。sumS、sumD 为状态内增量之和。fallback 指没有支持行，使用该折所有训练行。den、numS、numD 为实际采用的分母与分子。S、D 是查表值，M 为票差的负数，E 为各频数自幂乘积的负数，全部按大者优先。p 加方法为追加 24 票的边际概率。edge 表示处于最后分到名额的组，tie 为这个组的大小，take 为这个组分到的名额。即使整组全选也记录。确实要拆分时 take 小于 tie。R 固定 1/4。SC14 恒定投 14 票。ASC、ESC 和固定票数的停止位置由评分前的状态锁保全，公开时与成本一起列在事后区。

[事后分片](repeat/)的 S8、S32、D8、D32 是 X 的两个赢家是否匹配相应训练目标。dS、dD、dg 为 32 票命中位减 8 票命中位，g 为真实标签。kind 包括 same_right、same_wrong、fix、harm、wrong_switch，依次为不改票且正确、不改票且错误、错转对、对转错、错换错。每个基础方法都有 n、y、t 三列。S、D、g 前缀的 reward8、reward32 指终止奖励，net 为从 8 票增至 32 票的净奖励差，含每票 0.0075 的罚项。代理匹配列不作为待评题特征。

对 P 属于 S、D、M、E、R，逐行还原 yP = y8 + pP × dg，tP = t8 + pP × (t32 − t8)，nP = 8 + 24 × pP。SC14 用实测前缀。并列按固定名额在组内均匀无放回分配的边际概率求期望，不能据此逐题独立抽签。

## 汇总文件

| 文件 | 观察单位与字段 |
| --- | --- |
| [summary](summary.csv) | 全部 40,000 行。delta 是题均 D−S，D_minus 为相对各对照的百分点差。tokens_minus 与 D_over 是总 token 差与比。r 是全体移动质量之和，equal 是 pD=pS 行数，net 是实际正确分变化之和。zero_batches 是零移动批数，mean_r 是批均移动量，unsupported 是回退评估行数。 |
| [baselines](baselines.csv) | A、B、all 各法。rows 为评价行数，correct 是正确分和，accuracy 是 0 到 1 的题均正确率，pct 为百分数，samples 和 tokens 是总成本，avg 为每题每次均值。各题重复数相同。 |
| [train_states](train_states.csv) | 每一评估折的 22 种状态，字段同先导区。只有其余四折贡献训练统计。 |
| [folds](folds.csv) | group 为 fold、side 或 block，value 为具体编号。各范围列出各法合计、D 对照差及成本差。 |
| [question_pairs](question_pairs.csv) | 每题 200 行的合计和题内平均分差。每个 delta 除以 200 是该题对主差的百分点贡献。 |
| [batches](batches.csv) | 每批 40 题。edge 加方法为边界优先级数值，tie、take 同先导区。r 是半个概率差绝对值和。各类别 in、out 表示 pD 相对 pS 增加和减少，n、mass、gain 是行数、绝对移动量和带符号正确分变化。与 summary 用同一口径。 |
| [leave_one_out](leave_one_out.csv) | excluded 是删除的匿名题。每行重拟合五折、重新分配，含 39 题批的分数名额。net 除以 398 为 delta 百分点。 |
| [diagnostics](diagnostics.csv) | 整体、评估折、侧、块、题或票型。S、D、g 的 mean、pos、neg、zero、total 是增量均值、正负零行数和增量之和。bias 是代理均值减真实均值，未乘 100。harm_excess 与 switch_excess 是对转错、错换错贡献的多计总分。 |
| [examples](examples.csv) | 在每种改判类型和移动符号内取公开次序首行，gain 是该行 D−S 正确分，token_diff 是期望成本差。其余案例均可由配对分片还原。 |
| [contributors](contributors.csv) | 正、负贡献分别取前五题，同值按匿名键排序。delta 为题内百分点差，contribution 为全体贡献。same_sign_share 按同方向总贡献归一，net_share 除以有符号主差，允许负数。 |
| [decision](decision.csv) | direction 为主差符号。minimum、maximum 是完整重拟合删除后的精确极值。positive 和 loo 字段为正向或各符号计数。threshold、folds、sides、deletions、price、beats 各列给出预设单项检验。passed 是科研筛查，failures 列出未通过项。计算层的通过状态单列于 checks.json。 |

输入清单记录原始摘要、私有阶段锁、分片清单、调用和进程测量。inventory 中 slots、tokens 为原始槽完整性计数和费用。wins 与 winner_path_tokens 为该类成为赢家的次数和这些路径的整个前缀费用。repeated_winner 指实际前缀内赢家至少出现两次，repeat_occurrences_32 与 repeat_tokens_32 只计 32 票内同答首次以后的出现。以上标志不参与分配。
