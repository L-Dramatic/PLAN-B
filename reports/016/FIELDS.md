# PLAN-B 016 字段与复算

在仓库根目录运行 `python -B src/016/rebuild.py`。推荐原环境 Python 3.14，公开重算仅用标准库，保留断言、UTF-8 和 LF。脚本只从 [repeat](repeat/) 读逐次输入，分别重求 D、V 的所有对照、分组、删题与停止判据。重建后与两阶段各 13 张表逐字节对照，并核对逐次表的事后选择与改判位。预期输出 D 0.330000000、V 0.058333333、V passed False。最后的 False 是科研判据。程序若发现复算不一致会抛出异常。

## 逐次表

D 的 f0 至 f4 为原五折，V 的 H4、A4 为题集。b0 至 b3 分别含连续 25 个种子，从 0 开始。各片按数值 seed、side、匿名 qid 排列。D 每片 2,000 行，V 每片 1,500 行。单元格为空表示不适用，汇总的 NA 同义。除显示列外使用整数及约分分数。保留字符串的前导零。所有成本单位均为模拟生成 token。

| 字段 | 含义 |
|---|---|
| cell,qid,seed,side | 联合主键。D、H4、A4 三格，沿用匿名题键，种子 0–99，原排列 A、B 两段，均只作配对 |
| fold | D 原折 0–4，V 留空 |
| h,u,C4 | 首四个完成者的首次出现编码、其中后补槽个数、四路全部已付工作量。C4 除以 4 得停点时刻 |
| tie,low | h 属于 0011、0101、0110 的指示位，以及 C4 严格低于 32,768 的指示位。low 在所有行记录 |
| no,err,empty,zero,equal | 首四票中存在 No、ERR、空串、零长、任意两个物理完成时刻相同 |
| crossing,simultaneous | 边界整批结算后累计超过四票、边界同一时刻同一微步至少两票。后者仅供与 015 对账 |
| flag | no、err、empty、zero、equal、crossing 的并集 |
| T,E,L,U,R,I,S,G | 两两平局时选后见者的概率。T 依低费选后见，E 总先见，L 总后见，U 等概率，R 首个重复，I 已返四票中最早启动，S/G 取两条完成长度和较小/较大的一类，等值先见。非两两平局全为 0，均用常规赢家 |
| matched,scored | 独立事件与选择核验位、独立评分核验位 |
| yE,yL,common | 两两平局为两候选正确位，common 空。其他行为常规赢家正确位 yE=common，yL 空。非适用行的 L 列为改选概率 0，不表示候选存在 |
| H,HU | 全阶段事后 H*、HU* 选后见的指示位，组键为 h 和 (h,u)。仅事后使用，不作为特征。每个子集重新择优 |
| change,fix,harm,wrong | T 相对 E 的换答、错转对、对转错、换答仍错。后面三项之和等于 change |
| h0,m0,y0 | 仅 D 在评分后追加，原序前四票型、最大重数、原序赢家正确位 |
| p0_num,p0_den,lower,upper,old_match | 仅 D，015 的早答条件参照分子分母、两两平局后见正确位的逐行上下界、历史对齐位 |

对 tie=1，选择概率 p 下得分为 (1−p)yE+p yL。U 无额外抽样。两候选最多一个正确。其他行取 common。所有方法只付同一 C4。私有日志保留时间、微步、已开工单槽账本、完成者及选择证据。公开分片可检查状态与统计关系，不能还原答案、单槽长度或完整时间线。

## 交付表

文件名前缀 D_、V_ 表示各自阶段。scope 取 all、clean、sideA、sideB、fold0–4、H4、A4 或 omit 加匿名题键。clean 对任一标记行以 E 的正确位统一替换各法得分，重新拟合事后选择，保留 N 和费用。

| 表 | 字段与单位 |
|---|---|
| main、leave_one_out | N 为路径数，tokens 为共同总工作量，各方法列为正确数。best 含全部并列最强对照，best_fixed 在 E/L/U/R/I/S/G 中取最强，竖线分隔并列。J 为全体正确率百分点，J_display 仅供显示 |
| decision | delta 为 T 比最强对照多答对的行数。sideA/B、clean、minimum、maximum 均为各自 J，worst 为最差删除键，positive/negative/zero 为删题符号数。H4_vs_E、A4_vs_E 为整格 T 减 E 正确数。passed 为任务第 6 节阶段结论 |
| baselines | 每范围每法正确数 correct，正确比例 accuracy、显示百分数 accuracy_pct，T_minus、diff_pp 为 T 减该法的正确数差与百分点，strongest 标记并列最强对照 |
| support、groups | support 为评分前两费段的两两平局行数 n 与题数 questions。groups 在两两平局内按各维度和费段重算。both 合并两段。max_share 为最大单题行占比，E/L/neither 为正确或两者皆错数。L_minus_E 为两者差除以 n，coverage 为任一正确占比，L_if_present 为命中时后见者占比 |
| identity | u 为 NA 时是 H*，否则为 HU*。低费 L−E 和高费 E−L 的正确数差分别为 low_L_E、high_E_L。choose_L 为该范围事后选择，contribution 为两个差的较小者，分别在各对照内求和恢复 T 的净增。空组贡献 0 |
| changes、examples | T 相对 against 的纠错、伤害、换错和同答计数，U 用期望。各类变化按 qid、数值 seed、side 取首例。count 为类别总数 |
| anomalies | 逐标记记录行数 rows、两两平局数 ties、总成本 tokens 和 T 相对 E 净增。标记可重叠 |
| questions、extremes | 每题 low、high 为两段两两平局数，low_delta、high_delta 都按 L−E 计。r 为两段行均差之差，w 为两段行数乘积除以和。方法列为全体策略固定后的题级 T 减各对照正确数。extremes 列各对照最大、最小贡献及全部并列题键 |
| within | 按 min_per_band 取共同支持题。low/high 为覆盖路径数。weight 为 w 总和，max_share 为最大权重占比，hhi 为归一权重平方和，mean 为题等权 r，weighted 为 w 加权 r。均为比例尺度 |

[输入与执行顺序](inputs.json) 给出原件、版本、摘要、阶段时间与公开清单。[核验记录](checks.json) 包含实验检查、两次计时、修复记录及公开报告文件摘要，略去自身。私有锁链不入仓。
