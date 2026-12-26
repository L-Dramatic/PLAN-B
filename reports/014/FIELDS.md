# PLAN-B 014 字段与复算

## 公开入口

在仓库根目录用启用断言的 Python 3.11 或以上执行 `python -B src/014/rebuild.py`。仅读 [012 分片](../012/repeat)、[013 分片](../013/repeat)、[旧混合](../013/mixtures.csv)、[014 分片](repeat)，并调用 [013 下凸包](../../src/013/hull.py)。按先导 d 分桶重组 71 个对照，复算各子集最优混合与指标，逐字节比对四张结果表。全程整数、有理数运算，百分数显示六位小数，不用于判定。无需模型、NumPy、网络或私有记录。公开表无法验证原答案身份或重演逐槽时间线。

## 逐次数据

[repeat](repeat) 下每格 b0 至 b3 对应 25 个连续种子一块，每块 1,500 行。以 cell、qid、seed、side 联结旧表，分别为格、16 位匿名题键、0 至 99 种子、A 或 B。每格 30 题各 200 条，先题内平均再等权。分母为全格或指定子集的 G 总 Z。行、两侧、跨配置同题均非独立样本。

| 列 | 含义 |
| --- | --- |
| n, W | 串行首次停点与必要工作 |
| K_V, K_X, K_Z | K 虚拟完成时刻、多余工作、五倍实付主时钟。Z=4V+W+X，T=Z/5 |
| tau1 至 tau4 | 恰好 k 路工作的虚拟 tick 数。和为 V，按 k 加权和为 W+X |
| issued, finished, cancelled, unused | 开工、完工、终止取消、已完未消费数。取消含暂停中未完成 |
| cancel_work, waste | 取消前实做、已完未消费工作。两者相加为 X |
| peak | 最高活跃路数 |
| necessary, winner, matched | 必要答案及进度一致、赢家一致、两实现核验通过位 |
| over, dominance, loss_bound | 20X−W、逐必要槽 Q1/K/R/G 相邻完成时差、41 max(0,Z_K−Z_G)−Z_G 的最大正违反量。零表示无违反 |

## 结果表

- [decision](decision.csv) 每格一行，全格主值、两侧 side_A/B、30 次删题最小最大和严格正次数。stable_possible 为 32 个子集上界均严格正，仅表示正向稳定性未被排除。excluded 只给 H4，其余 NA。
- [subsets](subsets.csv) 全格 all、A/B 各侧、omit 加删去的 qid。每次重算 013 对照，i、j、p、q 为按原顺序破平的策略名与概率。B 是该子集的 B3 总 Z，G 为 G 总 Z。上限取 X_R。单点第二策略为 NA。每格 33 行。
- rows 为条数。W、V_Q1、V_K、V_R、X_R、X_K、Z_R、Z_K、T_K 均为总量。D=V_K−V_Q1，dv=V_R−V_K，dx=X_K−X_R，dz=Z_K−Z_R=dx−4dv。fast、tie、slow 按实付 Z 比较 K 与 R。offset 计 dv>0 且 dz≥0，reverse 是其中 dz>0 的严格反转。
- L_Q1、L_K 为去掉额外工作后的 4V+W。U_Q1、U_K、U_R 为 (B−对应 L)/G，J_K=(B−Z_K)/G。clock_cost=4D/G，work_cost=X_K/G，X_ratio=X_K/X_R。within 表示 X_K≤X_R。critical 是 D 的严格比较界，first_excluded 是严格超过它的首个整数。below 为 U_K<1/100，positive 为 U_K>0。_pct 列为乘百后的数值。
- [strata](strata.csv) 按题 qid 或停点 n 分解。value 标记组。每个差的 _share 使用整格 G 分母，D 和 dv 乘 4，dx 和 dz 直接除。各组只分解，不另选混合。
- [examples](examples.csv) 对 D、dv、dx、dz 分负、零、正三组，另列 offset、reverse 成立组。rows 为组内条数。按 qid、数值种子、侧取 first。extreme 在符号组内按绝对差最大选取，抵消组按 |dz|，并列取首。空组留 NA。所有零值和反向样本保留在分片中。

## 私有证据

主记录保存原配对、开工、返回、消费、转正、进度及紧凑区间。每区间依次为起时、h、已消费数、返回掩码、E、U、必需活动槽、首次许可步号（0 表示无资格）、跨度 d、新增投机 y、同刻到达集合。已隔离完成者不可投票。第 s 步由任务书 §5.1 的 y(s)−y(s−1) 还原，不能把 y 看成连续工作。副记录保存对应三轮主日志行摘要、K 和 Q1 的索引递推、确认时间、逐槽完成时间及 R/G 必需完成。原编号、答案、槽级时间和日志均不公开。
