# PLAN-B 010 字段与复核说明

[报告](REPORT.md) · [任务书](TASK.md) · [协议](protocol.json) · [输入、计时与锁](inputs.json) · [核验记录](checks.json)

## 公开复算

在仓库根目录用 Python 3.11 以上标准库执行下列命令。无需安装第三方包或持有 009 私有材料。

```shell
python src/010/rebuild.py
```

[复算程序](../../src/010/rebuild.py)只读本轮 [repeat](repeat/) 下 20 个 CSV 和作为比对目标的 9 张汇总表。核对键、覆盖和路径约束，从分片重建分位数、主判与全部预设诊断，按字节比对。成功输出 Public match 9 及判据。读表须保留匿名键的前导零，用 fractions.Fraction 读取整数或约分分数。display 后缀仅供展示。NA 表示分母为零或不存在该类样本。空层保留行数和原始和，不据此补值。没有空白代表未计入的轨迹。

公开材料可复算汇总，无法从无身份数据还原答案、原排列、真实单槽用时、赢家身份和逐事件信息。验证这些内容须用本机锁定的 009 输入、调度日志和独立核验凭据。私有程序依次为 synthetic、schedule、score、verify、release、rebuild，精确调用和版本见协议。各写入阶段要求新目录，不要覆盖历史结果。

## 逐次表

文件名为 `f{fold}-b{block}.csv`，每片 2,000 行。按 fold、seed、side、qid 排序。qid 沿用 009 匿名字符串，fold 为 0 至 4，seed 为 0 至 99，block 为 seed 整除 25，side 为 A 或 B。四字段联结同一路径，B 侧和 B 策略为不同维度。五种策略列前缀为 S0 串行、B 同步安全分批、P 连续前缀滚动、G 全部已返票滚动、Q 积极补满后取消。

| 方法列后缀 | 含义与单位 |
| --- | --- |
| T、W、idle | 模拟完成时间、累计生成 token、空闲位置时间 4T−W。一个位置每时间单位生成一个 token。 |
| n、issued、finished、cancelled | 实际按原序消费的停止票数、启动数、已完成数、取消数。Q 可能完成但未消费。 |
| peak、bursts、events | 峰值并发数，至少发一票的派发微步数，完成事件微步数。相同时刻已在运行的完成槽合并。同刻新发零时长槽在下一微步返回。 |
| certified | 每次通过必要性检查才启动的槽数，仅 B、P、G 使用。S0、Q 记 0。 |
| same_winner、same_stop、same_work、correct | 与 S0 赢家、停止位置、生成费用相同的指示位，及最终正确位。身份核实后再写入。 |
| S0B、BP、PG、GQ 后接 gain、early、advance、late | 从前者到后者的完成时间节省、严格提前的必要槽数、必要槽开始时间差之和、较晚启动的必要槽数。正差代表后者更早。Q 比较仅取前 n 槽。 |
| holes、local | G 的非终止到达事件中有已返票越过空洞的微步数，含已达 32 票的事件。local 为在 G 同一状态只用前缀将不准发、而 G 实际发出的槽数。同一微步可放行多票。 |
| extra、wasted、waste_work、cancel_work、extra_work | Q 额外开工数、已完成的额外槽数、其全额工作、取消前实际工作、两项之和。 |
| same_time_Q、zero_cost_slots | Q 与 G 同完成时间的指示位、串行所需槽中零时长个数。 |
| history_error、unsafe_issues | 历史失配位、违反保证的开工数。冲突将停止交付并保留私有证据。合格回放均为零。 |

## 汇总和精度

- [summary](summary.csv) 按方法汇总。rows 为行数，mean_ 为题次平均，其他同名字段为合计，max_peak 为峰值最大值，p50、p90、p95、p99 为 T 的最近秩分位，zero_time 为 T 等于零的行数。正确率为 mean_correct。
- [transitions](transitions.csv) 按相邻方法比较。before、after 为时间总和，gain 为前减后，percent 为总和降幅百分数，factor 为前除以后，share 为该段占 S0 到 Q 全部降幅的比例。positive、equal、negative 数轨迹，max_gain 是最大单条时间节省。early_rows 数有提前的轨迹，early_slots、equal_slots、later_slots 数必要槽。advance 和 max_row_advance 为启动时间差总和与单行最大和。work_change 为后减前工作量，same_work 数工作相同的轨迹。
- [strata](strata.csv) 中 all、fold、side、block、n 表示总体、原折、侧、连续种子块、串行停止长度分段。各法 T、W 均为总和。R 为 100 × (P_T−G_T)/P_T，单位百分数。positive、zero、negative 为主比较的正零负行数。
- [question_pairs](question_pairs.csv) 每题 200 行，增加按节省量降序、并列按匿名键升序的 rank 和占全体节省量的 share。[leave_one_out](leave_one_out.csv) excluded 指删除的题，余 199 题的原始和重新取比值。
- [mechanism](mechanism.csv) 给出四个布尔位 gap、release、advance、gain 的全部 16 个组合，各自对应 holes、local、PG_early、PG_gain 是否正。末五列为相应逐行数值合计，含 PG_advance。
- [speculation](speculation.csv) 为 Q 诊断总量，_rows 为该指标严格正的行数。same_time_Q 与 Q_same_work 分别为时间或工作相同的行数。
- [examples](examples.csv) 按 case 给出首例和最大节省例，Q 类用 GQ_gain，其余用 PG_gain。并列依分片内相同的全局顺序。count 是该类行数，零时样例字段记 NA。类别可重叠。
- [decision](decision.csv) 给出主值、时间倍数、正向折侧题数、200 次删除的极值、前五题贡献比例、余 195 题的 R 和逐项判断。main、folds、sides、questions、deletion 为阈值通过位。passed 为本轮筛查结果。失败项用竖线连接，none 表示无失败项。该表仅在计算核验通过后生成。

## 私有日志格式

每键包含五套轨迹的完整事件。starts 为启动时刻，ends 为原定完成时刻，cut 为终止时尚在运行的槽号，实际服务截止为 min(ends, T)，cost 为逐槽已执行时长，consumed 为原序逐票消费时刻。答案仅在本地保留。每个事件依次存时刻、新到达槽及类别、累计完成掩码、消费前缀旧值、逐票判停记录、消费后前缀、派发前活跃数、派发前已发掩码、逐次许可记录、派发后已发掩码、当时活跃数、终止位。终止事件的活跃数在取消之前计数。槽号从 1 开始，最低位标记槽 1。

到达增量与掩码重建当时的全部已知信息，P 只向判定函数传连续部分。许可记录依次是已发数、已知数、前两名票数、未知数、保守置信下界 C(a,b+u)、精确上界 C(a+u,b)、是否放行，G 另存同状态只看前缀的决定。上下界均存整数分子分母。下界仅作审计。每次许可后已发数增一，当前微步已知集合不变。独立事件扫描逐项核实整份日志，另校验执行区间总面积等于 W。
