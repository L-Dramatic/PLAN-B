# PLAN-B 019 · 公开字段与复算

在仓库根执行 `python -B src/019/rebuild.py`。只读公开表，使用标准库并保留断言。不用下载或加载原样本。程序按匿名题表、四格材料总量重建各项决策和诊断，核对输出字节。真实步号、槽位、题面、回答、概率和映射留本地。公开用户不能独立验证原始 token 等值、具体槽位、逐 token 量化或重新选择三元组。

## 文件及单位

CSV 用 UTF-8，精确分数请按有理数读入。NA 表示不适用或无分母。零表示实际计数或数值零。百分率用 pct，J、D 和相对 50% 的差用**后期入选率百分点**。所有跨题均值按题等权。任何题内候选或配对重复使用都不会改变题权重。E、L 对应早期、后期。E1/E2 是步 1–32/33–64，L1/L2 是 937–968/969–1000。cell 仅保留两窗所属半区。

- [inputs.json](inputs.json) 固定版本和官方 LFS 摘要、状态、实得摘要、各分片响应体与请求次数，阶段锁与结构检查。received 含元数据、重定向及重试，文件 size 是内容字节。另见 [resources.json](resources.json)、[protocol.json](protocol.json) 和 [checks.json](checks.json)。
- [flow.csv](flow.csv) 记录两窗分片、物理组、唯一题、重复、单窗题、交集与损耗。within_group_repeats 是每组第一条之外的 15 个相同题面，extra 是重复题超出首次的组数，repeated 是出现多次的题数。once_both 为隔离前两边都恰好一次的交集。gts_all 含单窗冲突，交集冲突数等于 intersection 减 eligible（本次为零，未额外列 gts_excluded），eligible 为隔离后交集。冲突检查覆盖该题的所有原始出现。
- [counts.csv](counts.csv) 两窗通过数 0 到 16 的 289 个组合，含全零格。分类 00/10/01/11 按两窗是否通过，读作字符串。[attrition.csv](attrition.csv) 重建分类和清洁损耗，conflict_any 含非 11，conflicting_answers 为奖励冲突的不同题答组合数。

## [逐题账本](ledger.csv)

一行对应一题，含 00 和没有配对的题。qid 是本地随机产生的 24 位十六进制匿名键，按字符串读取。repeatE、repeatL 为各窗多次出现的指示，选择该窗最早组。nE、nL 为原始通过行数，tE、tL 为全局最高量化平均分在两边的并列行数。rawE、rawL 是未量化时的最高并列数。没有候选时计数为零，概率未定义。

- 在 Q+ 上用 tL/(tE+tL) 与 nL/(nE+nL) 计算 T、R。D 为前后两比例之差的题均值乘 100。11 上另算。large 为 E、L、equal 或 NA。m、N 为较小和较大侧候选数，a、c、b 为大侧高于、等于、低于小侧最高分的个数，t 是小侧并列第一数。等大时直接取 T。B_num、B_den 为配平后 L 入选概率的最简分子分母。
- conflict 为同题同答奖励冲突的不同回答数。completeE/L 为各自完整通过行数，uniqueE/L 为同侧去重后数，冲突题也保留这些原始支持量。reason 依次区分 not11、conflict、incomplete（至少一侧无完整通过）、identical（跨侧无异答）、length（无长度匹配）和 included。
- same、p0、match、filtered、float 后缀 W/D/L 依次为后期胜、平、负。分别对应完全同答、全部异答、主配对、排除任一疑似循环、原配对未量化。每题该口径的候选对数是三项之和，正数时 A=(2W+D)/(2(W+D+L))。changed 是量化到未量化三分类改变的对数，reversed 仅计严格翻转。all_ 与 top_ 为通过行和量化最高行中的非 EOS、满长、末尾循环计数。同一行可有多个标记。
- triple、uncapped 是有无满足 2048 上下文限制和取消该限制后可行三元组的指示。主 J 没有这项长度上限。未导出训练样本。

## 派生表

- [rates.csv](rates.csv) 的 plus、both、matched 对应 Q+、Q11、QM，passes 为全部通过行数，balanced_candidates 是配平后每题 2m 之和。B_pct 是配平入选率，B_pp 为其减 50%。[paired.csv](paired.csv) 对每个口径列题数 n、参照题数 base、覆盖率、相对 Q11 的覆盖率、配对数、胜平负总计和按题等权入选率。primary、p0_all、same 以 Q11 为覆盖参照，once 和 no_loop 以 QM 为参照。无支持写 NA，不能用池化的总胜率代替题均值。
- [cells.csv](cells.csv) 中 J 为该格主差值，dropJ 为去掉该格后的差值。[groups.csv](groups.csv) 按两侧通过数相对大小统计题内后期胜率大于、等于、低于 50% 的题数与题均差。[influence.csv](influence.csv) 给出题内差、删除该题后的 J 及其相对全体 J 的改变量。[extremes.csv](extremes.csv) 列出两个方向最极端的题内差、并列数与一个匿名键。
- [risks.csv](risks.csv) 按题内标记占比再题均，all 表示均匀随机，top 表示最高分均分。[ties.csv](ties.csv) 汇总并列数及未量化变化。raw_share_changed 是最高分选择的后期份额改变的题数。
- [materials.csv](materials.csv) 按格给 N3 与三种回答 token 合计 SE、SL、SA，分别为早期替换、后期替换、共同后期部分。[decision.csv](decision.csv) 给主判和材料资格，cap_ratio 为 N3/uncapped，arm_gap 为 (SE−SL)/(SA+SL)，两项用比例。ready 只表示同时达到两个规划门槛。
