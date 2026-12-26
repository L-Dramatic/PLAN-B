# PLAN-B 018 · 公开复算与字段

在仓库根用 Python 3.11 以上标准库运行 `python -B src/018/rebuild.py`。禁用优化模式，保留断言。程序只读 [ledger.csv](ledger.csv) 和本轮输出，不需要金标、旧实验、网络或第三方包。验证原分母、覆盖、正负贡献、跨分支首批边缘、全体及 60 次重选，重建另外 13 张表并核对字节。另一路独立求和，以全部纯策略验证双预算见证的支持函数，并核实各单预算折线的可行混合、凹性和对所有纯策略的支配。缓存到逐题账本这一步须在本地审计。

## 精确逐题账本

UTF-8，首行字段名。整数或既约分数，按有理数解析。qid 与 h 必须按字符串读。题集 target 为 H 或 A，qid 为跨策略稳定匿名键。每题每种首轮票型 h、追加 action、代表 sid 各一行，60 × 5 × 2 × 25 = 15,000。没有模拟重复。O 以每行的 stop 和 first_work 表示，只计一次，追加费用和增量恒零。R 和 S 只有共同首批分布，不构造跨分支联合末批。sid、w 对应 [017 参数表](../017/parameters.csv) 的 b=0 代表，赢家见 [017 赢家表](../017/winners.csv)。

| 字段 | 定义及分母 |
|---|---|
| D | 全题两批子集对数。R 为 100079185668000，S 为 113806224000000 |
| mass | 状态内子集对数。mass/D 为状态概率。首批单独计数为 mass × 10668000/D |
| first_work, extra | 状态内首批与追加的 token 总和，各除 D 得联合期望。除 mass 得条件均值 |
| hit, new, miss | 首批有金标、第二批首次补入、两批均缺的组合数。和为 mass |
| stop, correct | O 和当前追加策略的正确份额和，均乘 840。联合正确质量除以 840D，条件正确率除以 840 mass |
| delta, plus, minus | correct−stop，正差之和，负差绝对值之和。均沿用 840D。后两者相减等于 delta |
| safe, safe_stop, safe_correct, clean | 两批都无特殊槽的组合数及其两项正确份额和（乘 840），clean 等于 safe_correct−safe_stop，除以原 840D。特殊组合保留 O，费用始终不变 |

零质量状态的联合量为零，条件量未定义。不对 sid 或状态做等权平均。先算题内联合量，再对范围内的题等权平均。跨状态相加前每个动作每态只选一个 sid。所有主表精确值以 CSV 为准。

## 范围、策略及资源

scope 为 all、H、A、clean 或删除的 qid。clean 与 all 同样 60 题。删除某题后其余 59 题全部重选。所有策略码顺序固定为 4、31、22、211、1111。字母 O、R、S 依次为停、同源补四票、另一来源补四票。各位权重查同范围 [states.csv](states.csv)。混合串用竖线分项，@ 后为概率，双预算混合另用前缀记录先选的来源。各表准确率、gain、D 净值差用比例，后缀 _pp 用百分点。token 均为每请求平均值。

- [states.csv](states.csv) 每范围十行。n 为题数，p、first、stop 是首批联合概率、费用和正确质量，同一 h 在两分支重复。cost 为追加联合费用，gain 为所选 w 的联合增量，equal_gain 为等权参照。full_ 字段均用完整路径分布，含所选权重下的纠错和伤害。clean 行也保留这些完整分布诊断，clean 目标只由 clean 列聚合。
- [balance.csv](balance.csv) 给出等净值 t、每个候选影子价格 x、y 和 D。[geometry.csv](geometry.csv) 给出非负价格网格及截边交点，R、S 为各侧净值。[ray.csv](ray.csv) 给出相对价格 rho、单预算乘子 price、两侧净值和差 D。
- [witness.csv](witness.csv) 给出最优 t、价格、M 码和双预算 R、S（也是 M 的实付）。first 必付，O、M、Mix 为准确率。alpha 是看票前选 R 的概率，paid 和 slack 属于 Mix。[mix.csv](mix.csv) 各合法混合候选的实付 R、S 和相对 O 的增量。chosen=1 为见证，等值取最小候选 alpha。
- [curves.csv](curves.csv) 在两种 rho 的共同折点上逐策略列出预算、两资源实付、折价 paid、准确率、相对 O 的增量及可行混合。kind 中 R 和 S 分别为单源类。相邻点线性插值，末段水平。chosen=1 为同一见证预算的四行。[single.csv](single.csv) 给出该点四类准确率、J_pp 和 source_pp（Mix 减 R-only）。first 另计。
- [summary.csv](summary.csv) 为 64 个范围的 U 与两项 J。J17 对应 17/40，J1 对应 1。[leave_one_out.csv](leave_one_out.csv) 附被删题集，[range.csv](range.csv) 列极值、最不利和最有利删除键及符号次数。相同极值取最小匿名键。[decision.csv](decision.csv) 列四个门槛的指示值和顺序主判，clean17 与 low17 单位均为百分点。
- [examples.csv](examples.csv) 对 all、H、A 最优状态权重，列出每个相关题的分支相对 O 的联合净增量 gain、伤害 harm 和纠错 fix。包含全部零值和反例。它们是各分支的题内贡献，不代表 M 减 Mix。
- [协议](protocol.json)、[输入与阶段锁](inputs.json)、[核验](checks.json) 提供环境、版本、许可范围、合成记录、计时、计数及 SHA-256。时间为北京时间。私有快照按原字节核验。未发布原始题面、槽位、单条长度、答案、标签、逐题完整直方图、映射或私有日志。
