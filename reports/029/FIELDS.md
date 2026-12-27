# PLAN-B 029　字段与复核边界

## 公开复算

在仅含本轮公开文件的干净副本根目录运行 `python -B src/029/public.py`。需要 Python 3.11 以上，标准库即可。入口核查 [清单](manifest.json)、[冻结对象](protocol.json)、[合成测试](../../tests/029/synthetic.py)，从公开表复算 20 个分区锚点、41 行配对统计、分区方向、最强对照和首项。执行资格取自 [checks.json](checks.json)。原始文件、Ties 排除、逐题映射、候选重配和盲选锁需要本机私有证据，无法从公开表重新生成。

## [summary.csv](summary.csv)

- subset 为 all 或分区名。left 和 right 表示同题左侧减右侧。两臂标为 L、Q、W 时使用对应一列。LQ、LW、QW 是两列相加，R 是三列相加。P 按对手重配的平均信用、再按原分和选优。B 对单个合成对手取平均，再按原分和选优。left_columns、right_columns 是使用的列数，每列每题有四个已有分数，未重新计费或推理。
- P−R 是唯一主比较。R−L、P−L、P−B、R−LQ 和 p_target−R 同样按总体及五区报告。仅总体另有 P 对 Q、W、LQ、LW、QW。p_target 是固定真实目标后重配所得的 p 值，只用于 h 诊断。其他方法都按实际赢家集合计分，目标在 k 个并列赢家中计 1/k，否则为零。p 不是统计检验的显著性概率。
- N 为题数，G 为相同用户提示归并后的簇数。left_total 和 right_total 是双方得分和。up、down、flat 是左侧相对右侧得分升、降、平的题数。gain 和 loss 分别是正差之和与负差绝对值之和。sum_d 和 sum_d2 为差值和、差值平方和。delta、U、H 分别为 sum_d、gain、loss 乘 100/N，单位百分点，delta=U−H。对 h 而言，这些仅是合成诊断的正负分解。
- 对同一提示簇，n 为簇内题数，D 为簇内差值和。D2、nD、n2 分别对 D²、nD、n² 跨簇求和。令 b=sum_d/N。se 为 100/N × sqrt(G/(G−1) × (D2−2b × nD+b² × n2))。row_se 为 100 × sqrt((sum_d2−sum_d²/N)/(N × (N−1)))。low、high 和 row_low、row_high 分别为 delta 加减 1.96 倍对应标准误。合并分区须跨区重新合簇。整数和分数用精确字符串，可用 fractions.Fraction 读取。浮点保留可往返精度。

## [diagnostics.csv](diagnostics.csv)

- L、Q、W、R 为得分和。restored 为逐题 min((L−R)正部, (P−R)正部) 之和。erased 为逐题 min((R−L)正部, (R−P)正部) 之和。net_recovery 为前者减后者，两个 items 列给出非零题数。此处方法符号均指实际指定答案信用。
- dominated 是目标被支配题数。same_champion 是三列唯一最高项相同的题数，same_wrong 是其中共同最高项不为目标的题数。dominated_other 是其余目标被支配题数。
- changed 计 P、R 赢家集合不同的题。swap 为唯一赢家互换，tie_change 为其余涉及并列的变化，nested_tie 为集合严格包含的变化。changed_flat 为改选但得分不变。p_top_tie 是最高 p 有多人的题数，r_resolved 是原分和缩小最高 p 集合的题数。final_tie_P、final_tie_R 统计最终仍并列。h_only 为 h 非零但未改选，flip_h_zero 为改选但 h 为零。分区级交叉细格以 NA 隐藏，不能读作零。

## [decision.csv](decision.csv)

execution_ok 是执行核验结果。U_pass、delta_pass 各要求至少 1.00 个百分点，low_pass 要求簇区间下端严格为正。positive 为 P−R 严格正向区数，direction_pass 要求至少三个。best、best_total 是 L、Q、W、LQ、LW、QW、B 中最高项及得分，lead 要求 P 严格超过它。P_minus_028_best 是 P 相对 028 最高固定对照的原始分数差。first 按冻结顺序取首项，其他值仅供审核。

[inputs.json](inputs.json) 只记录获准复用的官方文件版本、模型、字节和 SHA-256。清单不包含自身、导航和对话。
