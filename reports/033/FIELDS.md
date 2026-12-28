# 033 数据字典与复算

在干净目录保留本轮 reports、src、tests 三个子目录和原字节，使用 Python 3.11+ 执行 `python -B src/033/public.py`。不需要联网、模型、原始数据或 Git。脚本逐文件检查 [清单](manifest.json) 和 [冻结协议](protocol.json)，运行标准库合成测试，从汇总还原超参、六个主比较、端点最小值、四类转移、退化与警报及首触发项。清单排除自身和会变动的仓库导航。数值优化合成测试另需 PyTorch，正式前已在本机执行。

## 计数与分母

记号严格沿用 [任务](TASK.md) 第 5 节。A 保留原模型标量，P 学习保持带符号的反应分量，B 为残差 BT，T 为从零 BT，Y 为固定正负回归，Z 为零目标，L 只用长度校正。P₀₃₂ 专指上一轮的错配条件。K 为直接标准，S 为用户情境。各自 x 要求 a 胜，y 要求 b 胜。差为 a 分减 b 分。单向正确、平局和错误各计 1、1/2、0，双对和 H 均须严格正确。表内比率用 0–1，差与区间用百分点，秒为本机实测，空值表示不适用。

| 文件 | 单位和主要字段 |
| --- | --- |
| [selection](selection.csv) | 每头每档正则一行。n 为选择题数，double 为双对数，credit2 为全部方向信用的两倍，ties 为平局方向数。按 double、credit2、reg 依次取大，chosen 标识入选。seconds 为验证逐候选评分时间 |
| [fit](fit.csv) | 每次拟合一行。stage 为选择或最终重拟合，m 为拟合要求行数，dim 为参数数目，norm 为参数二范数。objective 含正则，gradient 为梯度无穷范数，check 前缀为第二路。updates 为牛顿更新次数或一次直接解。seconds 含迭代日志，不含独立复算。weight_digest 是含尺度的参数摘要 |
| [summary](summary.csv) | 每头 1,024 题。Kx 等为方向均分，ok、tie 后缀为对应方向严格正确和平局数。avg 为两方向均分。每种表述的 both、reverse、a、b、tie 为双对、双反、只选 a、只选 b、至少一平的互斥题数。mean 为四方向均分 |
| [paired](paired.csv) | P 减 control 的 S 双对。up 即仅 P 成功，down 即仅对照成功，both 和 neither 为都通过和都未通过。same 为两者之和。临界值 2.64 |
| [warnings](warnings.csv) | P 减 A 的 K 双对、S 双对、H、四方向均分。up/down/same 按题比较，临界值 1.96 |
| [guard](guard.csv) | 各头减 A。每题先平均偏好边信用，160 题等权。mean 为精确分数。fixed 和 broken 仅指边错转对和对转错，wrong_tie、right_tie 为错或对转平，correct 和 ties 为现有对和平，A 无平。题级区间取 1.96 |
| [decision](decision.csv) | D 和两端分别取六项最小值，strongest 列出全部最强头。gain 是 P 对 A 的 S 双对增幅。H、mean、K、IF 是四个退化检查差值，alarm 指触发第 4 条相应条件，IF_risk 指描述下界低于 −2，trigger 按未舍入值锁首项 |

上述配对表中的 left_sum、right_sum 是两侧题级指标和，sum_diff 与 sum_sq 是题差和与题差平方和，分数用整数或 p/q。令 s、q 为后两列，delta = 100s/n，se = 100√[(q−s²/n)/(n(n−1))]，lower 和 upper 为差加减临界值乘 se。identical 表示逐题相同引起的退化，不代表已证明等效。主差的端点可以来自不同的对照。

## 诊断与证据

- [transitions](transitions.csv) 的 before 为 A，after 为当前头。H 要求四向全对。其余若两个 x 的较小值大于两个 y 的较大值，归 W。再依次判定各自 x 都大于 y 的 X 及其余 F。逐头 H 净增为其他三类进入 H 减去 H 流失。
- [subgroups](subgroups.csv) 的 base 按 A 分类。W_a、W_b 为四次均选同一侧，W_K、W_S 为仅一种表述双对，W_rest 为余项。to_H 包含 H 留存，lost_H 单列。lost_correct、gained_correct 按单向严格正确的流失与新增计，correct_to_error 排除改平。
- [old032](old032.csv) 与 [old_cross](old_cross.csv) 只来自旧 R 原分。W_K、W_S 如上，W_errors 为 W 单次错误数，same_errors 为所有题中要求反转却仍选同侧导致的错误。无学习头在旧拟合题上的泛化评估。
- [directions](directions.csv) 按头和 K/S 分列方向，含平局及双对。 [components](components.csv) 按题平均 |C|、Tg、|Tg|、Tg 为正比例、|C|/(|C|+|Tg|) 及方向平均 |g|。zero 为比率分母为零的剔除数，both 另用 Tg>|C| 复核。[mechanism](mechanism.csv) 中 change 为 S 救回 +1 或损坏 −1，依次列仅 |C| 减、仅 Tg 增、二者皆有、二者皆无。不同头数值尺度可变。
- [lengths](lengths.csv) 的 short、equal、long 按 a 相对 b 的单独分词长度比较。near 是十倍绝对长度差不大于较长者的重叠层。sum 后缀是信用或成功数之和。零分母留空。[joint](joint.csv) 为四头两两 S 双对联合题数。
- [verification](verification.csv) 中 n 为核对分差数，max_error 为逐候选比分与直接分差的最大绝对偏差，near 为直接分差绝对值不超过百万分之一的次数。raw_near 仅在 A 记录原标量差。[timings](timings.csv) 为共享前向后的逐候选推理耗时及单分交叉核对误差。
- [输入](inputs.json)、[核验](checks.json)、[资源](resources.json)、[失败表](failures.csv) 记录来源、锁、预算和异常。私有逐条输入、分数、向量、尺度与权重、映射、各题转移及反例、迭代和日志仅保存在本机。公开表不含题目键或跨表可追踪单题的行。小格只保留不附样本信息的聚合计数、信用或比率。
