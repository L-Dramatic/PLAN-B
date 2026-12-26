# PLAN-B 022 · 匿名数据和复算说明

在项目根目录运行 `python -B src/022/rebuild.py`。仅需 NumPy 和标准库，保留断言，离线只读。程序校验 [manifest.json](manifest.json) 中每份 CSV 的行数、字节和 SHA-256，从已锁动作与匿名比较量独立计算，无需模型、旧轮或私有档案。

公开复算始于评估集两侧动作及其相对学生第一名的差量。无法从公开表重做题文匹配、哈希拆分、教师评分、校准中位数、原槽顺序、学生原始分数或作者文件逐行核对。本地通过原片二次遍历、逐题对账和独立出现序号匹配完成这些检查。请保留 qid、cell 和 group 为字符串。CSV 为 UTF-8，精确统计为整数或有理数，损失为 binary64 往返小数。NA 表示不适用或分母为空。

## [逐题评估表](repeat.csv)

V₊ 每道题四行，分别对应四个学生。以 qid 配对和抽样。匿名键为独立随机 24 位十六进制字符串，不使用题面摘要。无校准题的逐题记录。

| 字段 | 含义 |
|---|---|
| both | 1 表示两半程都有正例，即 V₂，0 表示单侧 |
| cell | 前半赢家在 1–59 或 60–117 映为 1 或 2，后半赢家在 118–176 或 177–234 同理，拼接成四种粗格 |
| group | 在 cell 后加 E、T、L，分别为前半正例多、相同、后半多 |
| bin、local | 按教师晚减早分差升序的全局及格内四分档，哈希破平，取 1 至 4 |
| P、R、E、L、S、G、N、M、U、Q | 选择后期赢家的概率，所有学生共享。Q 只给粗格选晚比例。单侧全部回退到唯一可用侧 |
| same | 双侧赢家输出字符串完全相同，单侧记 0 |
| Ehit、Lhit | 该侧教师赢家输出与学生全池第一输出完全相同 |
| Estrict、Lstrict | 该侧教师赢家与学生第一名为同一原始候选行 |
| Eexact、Lexact | 该侧学生分数与最高分完全并列或独占最高 |
| Enear、Lnear | 该侧与学生最高分相差至多 0.005 |
| Eloss、Lloss | 学生全池最高分减该侧所选行的学生分数，单位为 nat/该学生 token |
| diff | 同一学生的后半赢家分数减前半赢家分数。单侧及缺失侧指标为 NA |

P 用校准题配对差的中位数，M 用两个边际中位数之差。R 为原始教师，E、L 固定早、晚，S、G 选短、长，N 选正例更多的一侧，U 两侧各半，Q 抹去格内差异。P、M、R 阈值相等取早，S、G、N 同值回退 R。U、Q 对命中和损失都取期望。教师分数、原始身份、单条长度及精确长度比不公开。

## 覆盖与结果

- [flow.csv](flow.csv) 的 domain 为全档、校准 C 或评估 V，kind 为可解、双侧、单侧。total_questions、zero 是该域总题数和零通过题数，在各行重复。positive 为通过行数，mean 为每道题平均通过行数。repeated 按同题完全相同输出超出首行计数，duplicate_pct 为占通过行的百分数。multivisit 和 multipositive 分别要求原始访问或通过覆盖多个步。
- [anchors.csv](anchors.csv) 给出可解题整体、至少两个访问步及至少两个有通过行的步。latest 为教师选到指定末步的题均百分数，random 在每题所有通过行均匀选择求精确期望。[distribution.csv](distribution.csv) 分别统计正例数、原始不同访问步数、正例不同步数、后半赢家长度减前半长度的符号，仅给聚合频数。
- [summary.csv](summary.csv) 的 dual、plus 为 V₂、V₊。各规则列均为百分数。D 是 P 减 R 的百分点差。F 列出全部并列最强的整体简单规则，best 为其命中率。DF、DQ、DM 为 P 相对 F、Q、M 的百分点差。PMdifferent 只数输出不同题。
- [students.csv](students.csv) 每学生、每规则分别列 hit、strict、exact、near 百分率，J、median、P90、P99 为题级期望损失均值、通常中位数和最近秩分位。P_R 与 relative 在同范围同学生内重复，分别为 J_P−J_R、(J_R−J_P)/J_R。零对零相对降幅记零，原损失为零且新损失大于零记 NA 且保护失败。
- [changes.csv](changes.csv) 的 EL、LE、stay 表示 R 改到 P 时早转晚、晚转早、阶段不变。fix、harm、both、neither 分别数改对、改错、两者命中、两者错过。mean 行的计数为题与学生组合数，题权不变。各方向的百分点贡献以整个范围为分母。
- [bounds.csv](bounds.csv) 的 shared 为事后同题四学生共用一个最优侧，individual 为各自选最优侧。gain 后缀为相对 R 的百分点余量，unreachable 为两侧均无法命中比例。
- [diagnostics.csv](diagnostics.csv) 全局及各时间格按学生分档。median 为 diff 中位数，late 为差严格大于 0.005 记 1、严格小于 −0.005 记 0、其余半权的选晚百分数。hit 和 J 始终对全池计算。[sensitivity.csv](sensitivity.csv) 分别给出逐格删除、排除同输出、近似最优、精确最高分和同行命中结果，保持原门槛与 Q 权重，每次重选 F。
- [bootstrap.csv](bootstrap.csv) 按实际抽样顺序列出每次整题重采样的四人命中数差。PR、PF、PM 分别相对 R、重选的 F、M，乘 25/双侧题数得百分点。逐列排序取 1 起第 250、9750 个值。[decision.csv](decision.csv) 的 stage 是第 7 节首条命中编号，positive 和 nonworse 是改善命中和损失不升的学生数，其他非区间列为 1 表示满足继续条件。区间只反映固定校准与本批题的波动。
- [examples.csv](examples.csv) 各取至多五道改对或改错学生数最多的匿名题，至少一次改判，同数按 qid。无例时 qid 为 NA。
