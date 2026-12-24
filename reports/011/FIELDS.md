# 011 字段与复算

在仓库根目录用 Python 3.11 以上标准库执行 `python -B src/011/rebuild.py`。只读 [repeat](repeat/) 中 16 个分片和作为比对目标的 9 张表。预期输出 `Public match 9 primary True system False`。该程序与 [planes.py](../../src/011/planes.py) 不依赖私有目录、网络或 NumPy。它独立检查配对覆盖、保真标志、时间和工作恒等式、八顶点分类、分层和判据，按字节比较输出。输入身份、未接触声明、真实停点、赢家、隐藏信息和逐事件一致性须结合[协议](protocol.json)、[输入清单](inputs.json)、[核验](checks.json)与本机私有证据。主判以这些前置条件通过为前提。

## 分片与单位

文件名为格名加 -b0 至 -b3，每片 25 个连续种子、1,500 行，按匿名键、种子、侧升序。不要把 qid 转为数。比例为 0 至 1 的精确分数，乘 100 才是百分数。读分数可用 fractions.Fraction。时间单位均为模拟工作时钟，正时间差是 P 比 G 用时多。NA 表示未定义、不适用或无例，零保持原义。

| 字段 | 含义 |
| --- | --- |
| cell, qid, seed, side | 联合唯一键。H4 主格，A4、H1、A1 辅助。匿名题跨格对齐。种子 0…99，侧 A 或 B |
| old, n, W, S0_T | 与 009 题面精确重合位、串行停点、工作量及串行时间。S0 单路开工、完成、消费均为 n |
| P_ 或 G_ 的 T, W, n | 完成时间、工作量、原序停点 |
| issued, finished, consumed, cancelled, certified | 启动、完成、消费、取消、通过必要性判断后启动的槽数 |
| peak, bursts | 峰值并发、至少发出一票的派发微步数，含初始派发。后续补位微步为 bursts 减一 |
| same_stop, same_winner | 与 S0 停点和赢家一致位。含特殊类别 |
| P1…P4, G1…G4 | 等速下各并发度占用时间，零长区间不计 |
| early, advance, late, gain | G 相对 P 严格提前的槽数、启动时差合计、较晚槽数、完成时间差 P−G |
| gaps, local | G 非终止时有空洞的返回微步数，G 实发但同状态只看连续票将拒绝的槽数 |
| D1…D3, risk | 各档累计工作差和存在允许曲线使 G 变慢的指示位 |
| delta30, reverse, min_delta12 | 统一示例时间差乘 30、等速严格快而示例慢的指示位、无附加吞吐限制下单行最小时间差乘 12 |
| empty, No, ERR 及 _won | 串行消费的空串和两类特殊返回次数、相应类别胜出位 |
| zero, zero_votes_for_winner, zero_winner | 零长消费数、其中给赢家的票数、至少一个零长槽投给赢家的指示位 |
| verified | 整行通过独立事件和路径核验。冲突会中断，未过滤失败后再汇总 |

## 汇总

- [summary](summary.csv) 每格总和。rows 为路径数，positive、equal、slower 按等速时间差数正、零、负，n 为消费总数，risk、reverse 为相应行数。P_mean、G_mean 为均时，question_mean、question_median 是逐题降幅的算术平均与中位数。p50、p90、p95、p99 取升序第 ceil(p×行数) 项。P_T、G_T 为等速，P30、G30 为示例曲线时间乘 30，delta30 为配对差乘 30。分别取分位，差的分位不能用两个分位相减替代。
- [strata](strata.csv) 按 group 和 value 分层。side、block、n 分别按侧、连续 25 种子块、停点区间。filter 的 short 去掉 32 票，new 去掉与 009 重合题。share 为该层节省量除全格节省量。各层可交叉。
- [question_pairs](question_pairs.csv) 每格每题一行。rank 按节省降序，平局按 qid 升序。share 与分层同义。[leave_one_out](leave_one_out.csv) 每次去除 excluded 题再算余下 5,800 行。
- [occupancy](occupancy.csv) 先合计各档占用，再算 D、risk、最小时间差。这里 risk 是全格存在统一损失曲线的标志，与 summary 逐条累加有别。
- [uniform_test](uniform_test.csv) 固定示例曲线。fast 和 equal 前缀代表等速结果，后缀 fast、equal、slow 代表示例结果，risk 代表全族中可能变慢。worst30 和 best30 为统一曲线最小和最大配对差乘 30。
- [envelope](envelope.csv) 按最低四路总吞吐 r 列可行顶点数、最低降幅 R_min、按字典序选取的 f 及该点 P、G 时间总和。
- [examples](examples.csv) 按 case 列总数和选择方式。first 取 qid、seed、side 最小者。worst_example 取示例差最小，worst_family 取全族差最小，同值仍依上述键排序。无负差的分组取最小节省。交叉分组同 uniform_test，另有提前但持平 advance_flat、示例损失 loss、可能损失 risk、严格提前 early、等速缩短 gain、较晚开工 late、等速变慢 slower、各类特殊消费。完整反例可用分片的数值列筛选。
- [decision](decision.csv) A、B 为两侧降幅，improved 是改善题数，loo_min 为逐题剔除最低值，top3_share 为前三题贡献，rest_R 为去前三题降幅，no32_R、share32 为去跑满的降幅和跑满贡献，overlap 按题计数，new_R 为固定剔重结果。R_min_2_5 为系统参考。magnitude、sideA、sideB、coverage、deletion 对应原五个量化要求，辅助格仅对照数值。primary_pass 和 system 只读 H4 行。

## 私有链

按协议命令顺序执行，合成通过后、网络获取前锁定只读快照。各阶段禁止覆盖。私有池保存原序、匿名键及类别映射，排列流为种子、原行、128 个 uint8。堆引擎记录每行匿名键、入选槽序及三法完整日志。events 依次为时刻、到达增量、完成掩码、旧前缀、逐票检查、新前缀、派发前占用、原已发掩码、许可、派发后掩码、占用和终止位。低位对应首槽。许可含已发数、可见数、最高两数、未知数、上下界整数对、决定，G 另记前缀决定。审计流按同一键绑定原行摘要，逐微步存时刻、已发数、连续前缀、可见数、最高两数、未知数、距离 d 和实际加发数。私有数据不随公开脚本提供。
