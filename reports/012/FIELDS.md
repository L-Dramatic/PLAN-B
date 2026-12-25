# PLAN-B 012 字段与复算

在项目根目录用 Python 3.11 以上标准库执行 `python -B src/012/rebuild.py`。该脚本只读本轮 [repeat](repeat/) 分片与 8 张比对表，使用 [simplex.py](../../src/012/simplex.py) 求概率顶点，使用 [planes.py](../../src/012/planes.py) 求服务曲线顶点。不导入私有回放、主聚合程序或上游文件。按字节比较全部重建表。输入身份、每槽运行、隔离标签、赢家身份和事件顺序依赖本机证据，公开表可复核一致位和账本汇总。

## 逐次表

每格按种子连续 25 个分为 b0 至 b3，每片 1,500 行。格内按 qid、seed、side 升序。分数为约分后的有理数，整数分母为 1。使用 fractions.Fraction 精确读入，比例乘 100 才是百分数。NA 代表无定义、无该类样本或不适用。仅特定策略适用的字段在宽表只给相应策略建列。

| 列 | 含义 |
| --- | --- |
| cell, qid, seed, side | 联合唯一键，沿用 011。qid 保留前导零，跨配置按同一匿名题键联结 |
| n, W | S0 的首次停点和必要工作。串行耗时为 W |
| ERR, No, empty | 串行消费前缀内三类特殊返回次数。保留精确字符串语义 |
| P_V, P_Z | 由 011 已锁 P 时间和工作得到的描述性参照，没有运行 P |
| G、F、R、Q 后接 _V, _W, _X | 等速虚拟时间、实际工作、实际减必要工作。取消前执行部分和结束未用部分均入账 |
| Z, T30 | 主时钟的五倍 4V+实际工作，示例时钟的三十倍 30τ₁+40τ₂+45τ₃+48τ₄ |
| n, same_stop, same_winner | 方法原序消费数及停点、赢家与 S0 一致位 |
| issued, finished, cancelled, unused | 首次开工数、自然完成数、终止时未完成数（含暂停）、完成未消费数。恢复不算新开工 |
| waste, cancel_work | 完成未用的全额工作与未完成的已执行工作，两者和为 X |
| peak, simultaneous | 峰值并发及至少两个槽同微步自然完成的事件数 |
| start_early, finish_early, finish_late, advance | 对照 G 的必要槽首次开工提前数、完成提前数、完成较晚数、完成提前量总和 |
| gain5, loss5 | G 的 Z 减本法 Z，及该差的负部绝对值。正收益代表本法更快 |
| tau1…tau4 | 各并发度的虚拟时长。暂停与已完成隔离不占位 |
| F、R 的 S, promoted, U, violation | 未确认期累计工作、已转正的预先工作、末态未确认工作、事件中预算超额最大正部。S=promoted+U，U=X |
| pauses, resumes, transfers, paused_promo | 暂停次数、从暂停回到运行的次数（含转正恢复）、既有预先槽转正次数、其中曾经暂停的槽数 |
| isolated | 本微步结束仍在 h 以外的新完成槽次数。与同刻转正区分 |
| F_minus_R_Z, R_minus_F_X | 正值分别表示 R 主时钟更快、R 花费更多工作 |
| verified | 独立扫描与日志逐项相等且逐槽账本检查通过。冲突中止并留证 |

## 汇总与对照

- [summary](summary.csv) 每格每法一行。工作 W 在该表是各法实际工作。裸字段是合计，peak、violation 为最大值。extra_starts 为相对串行额外开工。X_over_W_max 为逐行额外工作占必要工作之比的最大值。mean 是均值，p50、p95、p99 为最近秩分位。Z 系列除 5，T30 系列除 30 得两种共享时间，T_mean、example_mean 已换算。fast、flat、slow 与 max_loss5 比较本法对 G。
- [mixtures](mixtures.csv) 每格 all、A、B、omit 加匿名题键共 33 个子集。每个子集列出全部可行顶点，含单点和严格跨费组合。单点在费用上限上也保留。pG、pF、pQ 为同一子集全局概率，Z 和 X 为期望总量。cap 是 R 的额外总工作，slack 是 cap−X，residual 是最优 Z 减该点 Z。optimal 和 GQ_best 分别标记全对照和限 G、Q 的最优选择。所有最优点按 G、F、Q、GF、GQ、FQ 顺序破平。
- [decision](decision.csv) 和[逐题删除](leave_one_out.csv) 的 B_Z、B_X、best 是最优混合的时间、额外工作、点名。J=(B_Z−R_Z)/G_Z，A=(G_Z−R_Z)/G_Z。GQ、GQ_Z、GQ_X、J_GQ 是只用 G 和 Q 的同预算参照。J_A、J_B 为两侧重求权重的结果，loo_min 与 loo_positive 为删一题最小值与严格正次数。margin_J、margin_A 为相对门槛的差。带 ok 后缀的是量化条件，primary 和 follow 只读 H4，前置硬约束见 [checks](checks.json)。resume_offset 为每次恢复足以抵消总收益的主时钟开销。equal_rate 和 example_rate 是 R 相对 G 的等速与示例降幅。
- [strata](strata.csv) 按侧、停点区间、是否消费 ERR 分组。只有侧重求混合。[question_pairs](question_pairs.csv) 每格每题 200 行汇总。GF、GR、GQ、FR 依次以前者为基准，fast、flat、slow 是后者在主时钟的快、平、慢数，max_loss5 为最大非负损失乘五。空层比值 NA。主表、分层和逐题表中的 W 是串行工作，带方法前缀的是各法工作。
- [envelope](envelope.csv) 每格固定 r=5/2 的全部可行顶点。f 是四档单位耗时，四法各自以占用总和做点积，rate 为 R 对 G 的降幅。worst 只标记最小值中字典序首个。
- [examples](examples.csv) 以 qid、seed、side 排序选 first，并以本法 Z 减参照 Z 最大选 largest_loss，同值取首例。全为快时后者是最小收益。more_only 为 R 比 F 工作多且等速时间相同。faster_F、slower_F、flat_F 为 R 相对 F 的主时钟比较，slower_G、flat_G 同理。virtual 按等速比较。R_more_no_gain 为多工作且主时钟无改善，R_released_gain 为有转正工作且快于 F。其余为完成未用、部分取消和曾暂停后转正。完整例型可从分片筛选。

## 私有核查

每行包含匿名键、入选槽序和五法轨迹。主日志按槽保存首次开工、自然完成、消费时刻、费用、预先执行量和已返回类别。事件顺序为虚拟时刻、到达槽、完成掩码、h、消费数、E、S、U、B、L、下一间隔运行集合、暂停、恢复、累计逐槽进度、可见掩码、转正槽、终止位和确认依据。槽号从 1 开始，掩码低位为首槽。确认依据为旧 h、已见数、前两名计数、未知数、是否扩展。S0/Q 不用逻辑边界，内部用上限占位。终止不重新授额，B 与 L 保留最后冻结值和余额。副日志绑定主行摘要及每个零基槽的半开执行区间和是否处于未确认期。原始轨迹与对应关系不公开。
