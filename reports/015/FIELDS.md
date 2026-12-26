# 015 字段与复算

在仓库根运行 `python -B src/015/rebuild.py`，使用 Python 3.14 标准库，无需私有缓存，保持断言开启。程序只读取 20 个 [分片](repeat/) 和 7 张汇总 CSV，先从分片重新分组、重求两解与诊断，最后与各汇总表逐字节对照。预期输出 `Public exact match 7 tables 12688 knots stop`。摘要见 [checks.json](checks.json)，不含该文件自身。脚本用 LF 字节核对，请保留仓库行尾。

## 逐次分片

UTF-8 CSV。整数或约分后的分数为精确量，NA 表示无定义或不适用。位标记取 0 或 1。读取 qid、h、h0 时保留文本和前导零。[inputs.json](inputs.json) 列文件名、字节、摘要、行数及锁时间。fF-bB 为第 F 折、第 B 个连续 25 种子块，块从 0 起。每片按数值 seed、side、qid 排序，2,000 行。

| 字段 | 口径 |
|---|---|
| qid, fold, seed, side | 沿用 009 匿名键，原折 0–4，种子 0–99，同一排列两段 A、B。四列合为主键，仅配对用 |
| h, u | 决策输入。返回顺序四票的首次出现编码，以及其中来自第 5 槽及以后的票数。H 只读 h，HU 同时读 u |
| h0 | 原槽序前四的首次出现编码，仅核对 |
| C4, C32, c | 停时已付、全程总付、两者之差，单位为生成 token。含所有已启动槽实际完成的工作 |
| same, zero_length, free | 两端同答、32 槽中存在零长、c 为零 |
| crossing, simultaneous | 第四次返回所在批结算完已超过四票、该批至少两个完成者。批次要求物理时刻及微步相同 |
| tie4, tie32, tie0 | 先返回四票、原序全票、原序前四各自最高票并列 |
| win4_No, win32_No, win4_ERR, win32_ERR, win4_empty, win32_empty | 下标对应的赢家为相应特殊值，empty 为空串 |
| y4, y32, y0, d | 接入金标后的早停、全票及原序前四正确位，d = y32 − y4 |
| fix, harm, wrong_switch, absent | 错转对、对转错、换答仍错、本侧 32 槽无金标命中。前三项与 same 互斥且穷尽 |
| p0_num, p0_den, original_p0_num, original_p0_den | 固定本侧 32 票组成，条件于 h 或 h0 的随机参照正确概率，保存约分后的分子分母 |
| matched | 两个排程结果一致，评分对账及两组参照交叉核验完成。冲突时程序中止 |

除 h 和 HU 所用的 u，其他列均用于配对、离线审计或评分。两种动作分别取 y4 和 y32，实付 C4 和 C32。逐行概率以 h 或 (h,u) 连接对应状态表。没有另抽动作。原始事件、频数与单槽账本留在本地，公开复算从以上派生量开始。

## 曲线、判据和诊断

- [frontier.csv](frontier.csv) 全格两条折线的联合折点，包含区间两端。相邻点间线性插值。selected 标出达到最大差的最小 b。H_p_h、HU_p_h_u 后缀代入相应编码，值为统一续算概率。负或零净增益、空格概率为 0。免费正收益取 1。
- [subsets.csv](subsets.csv) 每组独立最优差所在行。group 为 all、A、B、fold0–4、omit 加匿名键、strict 或 count。strict 将任一端点最高票并列的行 d 置零，保留 y4、费用和分母。count 将每行新增费用改为 1，只计算继续请求数。各行分别取自己的最小最优 b。
- 两表及 [decision.csv](decision.csv) 共用 N 路径数、Y4 早停正确数、base_tokens 必付 token 总量。b_max 为全部新增费用，b 为新增上限，cap 为总上限。以 unit 为准，tokens 含必付部分，requests 只计续算次数。b_mean、cap_mean 分别除以 N。H 或 HU 前缀后，gain 为预计净增正确数，correct 为预计正确总数，accuracy 为其除以 N，pct 为百分数显示。extra 为实付增量，spent 为总实付，spent_mean 为每请求实付，unused 为未用上限，均按期望。gap_pp 为 HU 减 H 的正确率差乘 100，gap_display 为九位小数显示。
- decision 的 M、A、B、loo_min、loo_max、strict、count 依次为全格、两侧、删一极值、两种机制核对的最大差，单位百分点。loo_ge_quarter 为删一达到 0.25 的次数。meets_half 为主门槛，robust 检查两侧、删一最小值与 strict 是否全部达到 0.25。verdict 按任务第 5 节，stop 为停止组合，pause 为暂停，discuss 为可讨论独立验证。
- [states.csv](states.csv) 按 method 分列全部状态。n、questions、max_share 为行数、不同题数、最大单题行占比。mean_C4、mean_c、y4_mean、y32_mean 为组内均值。四类变化为总次数。D、C 为 d、c 之和，slope 为 D/C，p 为全格选定点的续算概率。gain_pp 为 100pD/40000，spent、correct 为该组期望总支出及总正确数。
- [fold_fixed.csv](fold_fixed.csv) 固定全格选定点的两张概率表。n 为折内行数，correct、spent 为折内期望和，accuracy、mean_cost 为折内均值，contribution_pp 为两类折内正确数之差乘 100 除以 40,000。
- [mechanism.csv](mechanism.csv) 按 all、原序 original、u、各标记、任一端并列 tie_any 与任一端特殊值 either_ 统计。分组可以重叠。early 为正确次数，accuracy 为组内比例，original 使用 y0，其余使用 y4。变化与费用列为组内和。此表及状态表的 p0_mean、residual 为参照概率均值和观测正确率减参照均值，均为比例，60 位十进制精度汇总后显示 15 位。
- [examples.csv](examples.csv) 各 case 的路径数 n 和首例，按 qid、数值 seed、side 升序取首。max_c 在最大额外费用并列者中取首。其余列同逐次分片。
