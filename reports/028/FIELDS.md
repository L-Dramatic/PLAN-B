# PLAN-B 028 字段与复算

## 公开复算入口

在仅有本轮公开交付的干净副本根目录使用 Python 3.11 以上运行 `python -B src/028/public.py`，无需联网、安装依赖或准备原文。核验器对照 [manifest.json](manifest.json) 和 [protocol.json](protocol.json) 核文件，再跑 [54 项合成检查](../../tests/028/synthetic.py)。它从公开汇总核 15 格单列总分、54 组配对算术、分区贡献、正向区数、最强简单对照及首触发项。执行资格取自 [checks.json](checks.json)。原始文件、正文匹配、逐题标签及赢家锁仅在本机核验。

## [配对表](summary.csv)

- subset 为 all 或五个分区之一。每个范围 9 行。left 减 right 为正方向。总表和分区均按题等权。精确值用整数或分数（如 3/2），可用 Python fractions.Fraction 读取。区间和标准误按浮点可往返精度保存。
- A、F 的可选赢家都是三列原分的非支配集合。A 在四项上估计均值和样本标准差，F 只在前沿估计。分母加 0.0001。zeroA、zeroF 只去掉这个稳定项，常数列贡献为零。LQA、LQF 只保留 L 和 Q 重新判断支配。六个简单对照在四项上选。L、Q、W 单列，raw 等权加原分，global 使用无标签全局样本标准差加 0.0001，Borda 给各列并列者平均名次，名次和最低获胜。
- N 为题数，G 为完整用户提示的不同值数。left_total、right_total 为指定答案所获分数之和。并列且含目标计 1/k，否则与目标不同计零。up、down、flat 为左臂相对右臂得分增加、减少、相等的题数。gain 和 loss 分别累加正差和负差绝对值。sum_d、sum_d2 为差值总和及平方和。delta、U、H_minus 分别是 sum_d、gain、loss 乘 100/N，单位百分点。contribution 使用固定总分母 1,763。
- D2 为簇内差值和的平方再求和，nD 为各簇大小乘簇内差值和再求和，n2 为簇大小的平方和。令 b=sum_d/N。se 为 100/N × sqrt(G/(G−1) × (D2−2b × nD+b² × n2))。row_se 为 100 × sqrt((sum_d2−sum_d²/N)/(N × (N−1)))。low、high 及 row_low、row_high 分别是 delta 加减 1.96 倍对应标准误。合并簇时跨区相同提示由总体重新聚合。

## [诊断表](diagnostics.csv)

- front1 至 front4 按前沿候选数量分组。target_dominated 指指定答案被支配。winner_change 按完整赢家集合计变动，changed_flat 只计改选但得分不变。unique_swap 为两个唯一赢家互换，tie_involved 为至少一侧并列的变化，tie_only_nested 为一侧赢家集合严格包含另一侧。ties_ 和 near_ 前缀分别表示最高分并列题数和最高分容差内存在非零数值差的题数，两者可重叠。
- zero_changed 和 zero_tie_status 表示相对有稳定项时同臂赢家集合及有无并列发生改变。zero_flips、LQ_flips 是各诊断内部两臂选项不同的题数。
- can_remove 是存在被支配项的题数。逐个移出一个被支配参考项，对原 A 计算 any_flip 和 any_score_change，分别为至少一次改变赢家或指定答案得分的题数。sum_max_abs_credit 为逐题最大绝对得分变化之和，max_abs_credit 为其最大单题值，max_changed_members 为赢家集合对称差最大大小。没有可移出项的题贡献零。每题只计一次。细分的并列、支配及移除记录不公开，NA 不表示零。

## [判定表](decision.csv) 与溯源

execution_ok 检查执行资格，upper_pass 要求 U 至少 1，delta_pass 要求净增至少 1，lower_pass 要求簇区间下端严格大于零。positive 是严格正向的分区数，direction_pass 要求至少 3 区。best 和 best_total 给出六个简单对照中总分最高的名称和总分，lead 要求 F 严格更高。first 按原顺序取首项。后续栏只是同批诊断。

[输入清单](inputs.json) 的 size 是文件字节，attempts 内 bytes 含跳转响应体，actual 是最终文件 SHA-256。仅使用任务指定官方版本。清单不收录自身、根导航或对话。私有逐题资料和原文不随汇总发布。
