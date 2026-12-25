# PLAN-B 013 字段与复核

## 只读复算

在仓库根目录运行 `python -B src/013/rebuild.py`，启用断言。只需 Python 标准库、[012 分片](../012/repeat)、[013 分片](repeat) 与 [本轮源码](../../src/013)。程序检查键、费用、停点和一致位，按 d 桶加总，再用下凸包求解并以支撑线核实全库，重建下述 11 张表并逐字节比较。误差容限为零。主程序另走逐行选表、累计整数、枚举单点和严格跨费对的路径。两个方向均保留同名次序与重复点。

CSV 为 UTF-8、LF。分数为约分后的分子/分母或整数，百分比需乘 100。NA 表示不适用、空集合不能取均值或分母为零。模拟工作和虚拟时间都不表示设备秒数。单条 Z=5T=4V+W+X，V 为虚拟完成时刻，W 无前缀时为串行必要工作。整格先每题两侧各百次等权，再题等权，平衡设计直接用总量比。分层解读为对应行的条件描述。按键重用 012 的 G、F、Q、R 以及是否消费 ERR，见 [012 字典](../012/FIELDS.md)。

## 逐次分片

每格 b0 到 b3 各覆盖相邻 25 个种子，每片 1,500 行。主键 cell、qid、seed、side 为格、沿用的 16 位匿名键、0 至 99、A 或 B。n 为首次停点。d 为共同 G 历史上按完成时刻、微步、槽次序最早四个返回的类别数。d 只在先导决策时可见。n、W、键和事后结果不用于选动作。

Q1、D_F、D_Q1、D_Q、D_R、P4_F、P4_Q1、P4_Q 各有以下前缀列。

| 后缀 | 含义 |
| --- | --- |
| n, complete, same | 消费数、串行必要槽全部完成且费用一致、赢家一致。私下另查逐槽类别 |
| W, X, V, Z, tau1…tau4 | 总实做、额外工作、虚拟时间、五倍主时间、活跃 1 至 4 路各占的时间。总实做等于各档按路数加权之和 |
| peak, issued, finished, cancelled | 峰值活跃、开工、完成、取消数。暂停到终止也算取消 |
| cancel_work, unused, waste | 所有取消前实做、已完成未消费数、对应浪费量。cancel_work + waste = X |
| pauses, resumes, transfers | 暂停、恢复次数（含暂停中转正后继续）、已开未确认槽转正事件数 |
| S, promoted | 未确认期间累计实做、其中最终转正工作。全速 Q 族切换后无 h 隔离，这两列及 transfers 记零，多余工作仍全额进入 X |
| violation, over | 有额度分支的最大正超支量，逐微步核对已借额度与 U 对 E 的约束，无额度记零。over 对所有分支标记 20X>W |
| switched | D 或 P4 当次确实切换。Q1 无切换。先停则沿用 G |

## 对照与统计

- [policies](policies.csv) 每格全部 71 个具名策略。index 从 0 起，hard 为保证逐请求上限，feasible 为整格单独使用可满足平均上限。d1…d4 为实际引用的分支。M 后三项依次为 d=2、3、4 选择，d=1 固定 G。P4 分支总量含共同先导。X、Z、tau、over、pauses、resumes 为加总，T_mean 为平均 T，risk_rate 为超限比例，gap 为相对 R 的时间差除以 G。
- [mixtures](mixtures.csv) 的 subset 为 all、A、B 或 omit 加被删题匿名键。level 为 B0…B3 或仅整格 hard。每子集重求预算 cap 和权重 p、q，对应策略 i、j。单点的 j 缺省。cost、slack 为期望 X 和未用额度，Z、G、R 为对照及参照总时钟，J=(Z−R)/G。risk 是按概率加权的超限请求数，vertices 统计保留名称的可行单点及严格跨费对。先单点再按索引对字典序破平。
- [decision](decision.csv) 为整格 A、J0…J3、相邻下降量 drop1…3、单侧 J3_A/B、逐题删除最小值及正数次数、曲线最小值 worst、B3 权重及风险。median_gap 为逐请求 (期望 B3−R)/G 中位数。hard_J 限硬策略且匹配平均预算。free 为免除平均限制的最快硬策略，附 Z、X 和差。magnitude、sideA/B、delete 是各条件，primary、follow 只给 H4。辅助格没有主判资格。
- [leave_one_out](leave_one_out.csv) 保留每次删题重求四级差与 B3 解。[envelope](envelope.csv) 的 f 为一条全格时钟的四个有理数，Z、G、R 在此表用 f 与四档时间的内积，逐顶点重求 B3。
- [question_pairs](question_pairs.csv)、[strata](strata.csv) 按题、侧、d、消费 ERR 与否、实际停点组分解整格固定混合。rows 为行数，带层级前缀的 Z、X、risk 为期望总量，contrib 用整格 G 作分母，各分组分别加回整格 J。B3_local_gap、A 用组内 G。此处侧的固定分解与重新优化的侧判据分列。
- [risk](risk.csv) 给全格和四个 d 桶内原始分支及整格固定混合的总量、均值、超限、暂停恢复。time_ratio 为本法总时间除以组内 G，gap 用组内 G，contribution 用整格 G，gap_median 为相对 R、以逐条 G 归一的差的中位数。
- [mechanism](mechanism.csv)、[transition](transition.csv) 给整格、四票停和其余请求。fast、flat、slow 相对 G，max_loss5 为相对 G 最大正损失的五倍，delta_A=A(D_R)−A(R)。vs 给对应 F 类，time_saved 为 F 类总 T 减对应 R 类，extra 为对应 R 类总 X 减 F 类。
- [examples](examples.csv) 按 case 提供出现次数、匿名键排序首条和最大有符号损失条，空组保留 NA。loss5 为事件左法减右法的 Z，protected_four 取 R 减 D_R，超限和 slower_G 取该法减 G。B3_Z 为整格权重在该行的期望。所有负例均可按逐次分片复核。

## 证据范围

[protocol](protocol.json) 锁定程序、条件、已见结果和历史摘要。[inputs](inputs.json) 给出配对、分片、阶段回执及资源。[checks](checks.json) 对照预期与实得并列明缺口。私有事件保留开启及完成时刻、逐槽已做量、消费、已返与允许使用的掩码、闭包、动作、E/S/U 及余额。触发状态依次为时刻、微步、累计返回、h、消费数、E、占用数、返回掩码、仍在运行的槽。副程序保存半开执行区间、先导状态和对应主记录摘要。私有复核才能从输入判定胜者身份、还原时间顺序与每次许可。公开表只能重建派生统计并检查一致位。
