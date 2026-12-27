# PLAN-B 024 · 数据字段与公开复算

在公开副本根目录运行 `python -B src/024/rebuild.py`，保留断言，需标准库与 NumPy。该程序只读 [CSV 清单](manifest.json) 和公开表，逐件核行数、字节、SHA-256。以匿名计划和固定前缀的结果为起点，还原各法、交叉换用、基线重选、损失、放宽上限、配对抽样与主判。输入授权与原始对账的范围见 [报告](REPORT.md)。

## 读表约定

- UTF-8 CSV。先按字符串读入，尤其保留 qid、batch_id、pair_id 的前导零。随机编号仅在本轮可连接。NA 为不适用或为保护隐私而隐藏。整数或 a/b 的有理数用 Fraction 读取。命中率为百分数，差值为百分点。损失用 float64 还原，容差 1e−10。relative、share 和重采样的 J 变化列为比例，乘 100 得百分比。
- domain 的 C、V 表示题集，区别于流程阶段。student 为目标学生，owner 为提供计划的学生。顺序 0–3 为 gemma-2-2b、lfm2.5-1.2b、qwen2.5-1.5b、smollm3-3b。单位为该生 nat/回答 token 的损失仅在同一目标学生内比较。
- [flow.csv](flow.csv) 中 total、zero、N 为原题数、零通过题数、可解题数。positive 为通过行数，n4 为候选至少四条的题数，batches、tail 是批数和末批题数。

## 计划与计费

- [plans.csv](plans.csv) 每题每学生一行，band 为候选数档，f 为已付前二中第二名分数严格更高，单条题 NA。各方法列是实际付费前缀深度，0 表示单条免费，Full 的 pool 表示全池诊断。T1ref、T2ref 分别以教师第一、第二为参照，均取自 T1。K2、K4、Full 不参与简单对照重选。
- 对各交换法，_pair_id、_gap_ok、_cost_ok 记录通过严格分差条件并占用两题的候选对和成本检查。两题在同一批、同一学生和同一策略下共享对号。未占位时三列 NA。分差不通过的终止比较另存 [candidates.csv](candidates.csv)。a 为候选扩展题，b 为候选缩减题，status 为 exchange、cost 或 gap_stop。后者立即结束匹配，未核长度，可能有相同的 a、b，不分配槽。未重新配对。
- [costs.csv](costs.csv) 按域、批、学生和规则列 N、成功交换数 switches、评分行数 rows 和教师长度代理 proxy。first 为已付前二，extra 为新增前缀，delta 为相对 K3 的差，violations 只检查同预算方法。batch_id 为 all 表示域汇总。少于 32 题的批次隐藏长度，C 的 22 题尾批适用，合规标志及域总量保留。每生每批 X 分别使用另三行 P24 的计划，取算术平均。四人汇总时每个计划恰使用三次再除以三。

## 结果与归因

- [repeat.csv](repeat.csv) 每题每生一行。quart 仅对域内 n≥4 的题按教师前二分差和 h 升序四等分，rank 为全池首选的教师名次档。_k 是付费深度。K2、K3、K4 的 _H、_strict、_exact、_near、_J 分别表示输出逐字一致、同候选行、所选分数等于最高、距最高至多 0.005 和最高减所选均分。Full 恒命中且损失为零。其余方法按 _k 取对应固定前缀结果，0 可取 K2 的免费结果。fix、harm 为 P24 相对 K3 改对、改错。
- [transfers.csv](transfers.csv) 按候选对保留状态，未交换的实际增损为 0。g 与 l 为第 4 名新增命中、第 3 名丢失命中，net 为两者之差。benefit 为扩展侧 J3−J4，harm 为缩减侧 J2−J3，J_change 为 harm−benefit。unchanged_ 只计对应一侧命中状态未变时仍产生的连续增损。
- [continuous.csv](continuous.csv) 对实际交换汇总。share_、count_ 为命中状态未变的非零连续增损占该侧总量的比例和次数。max_harm、top5_harm 按缩减侧损害排序，max_J_change、top5_J_change 按对内净增加的损失排序。[examples.csv](examples.csv) 每域每生只取 P24 成功交换中净损失严格增加、严格减少各至多 5 对，按该方向绝对幅度降序，同值按 pair_id 升序。
- [students.csv](students.csv) 的 hit、strict、exact、near 为四口径命中率。fix、harm、delta 相对 K3。J 是均值，J_change 为相对 K3 的绝对差，relative 为差除以 K3 均值，正值为变差。零对零按 0，零升正记 NA 且保护失败。nonworse 表示均值不升，safe 为不超过 1.10 倍。确定性规则给中位数、最近秩 P90、P99 与最大值。X 为另三份计划的指标均值，不求混合分位数。
- [cross.csv](cross.csv) 每域 4×4，每个目标独立按计划深度在自己的评分中重排。owner0–3 对应计划提供者，diagonal 表示本人。[cross_blocks.csv](cross_blocks.csv) 分批记录借用或本人计划的命中数及损失和，own_minus_borrowed 为本人减该计划的命中次数，own_minus_J 为相应损失和差。
- [summary.csv](summary.csv) 与 [blocks.csv](blocks.csv) 给域及批次命中率，F 为最佳整体简单对照，竖线分隔并列，best 为其命中率。delta、gamma、I 分别为 P24 减 K3、F、X。批内 F 只作描述，不能逐批择优汇总。
- [bounds.csv](bounds.csv) 按批、学生列 n4、名次 4 数 t、名次不为 3 或 4 的数量 s，以及忽略长度后的最大净命中 upper 和百分点 pp。all 行逐批上限相加，mean 行 N 是题×学生的分母。[diagnostics.csv](diagnostics.csv) 按 band、quart、f 分开给出题数 questions、题与学生组合数 events、命中率、改对改错、逐人损失及全池首选为第 3 或 4 名的计数 recovered。[anchors.csv](anchors.csv) 只核任务书指定的最大分差档四个控制数。
- [bootstrap.csv](bootstrap.csv) 保留 C 的 10,000 次固定批次抽样和实际分母 N。J0–J3 为各生平均损失相对变化。[decision.csv](decision.csv) 的 stage 为首条命中编号，space 是 C 放宽上限，positive 为 C 严格提升命中人数，nonworse 为损失不升人数。safe、vsafe 分别要求 C、V 人人满足 1.10 倍保护。vd、vg、vi 是 V 的方向值。lo、gl、il 分别为 C 的 Δ、Γ、I 下端，_low 和 _high 给两端。

## 复算边界

公开复算可核封存动作与评分行数、汇总代理量恒等式及状态标志。原始身份、拆分摘要、真实配对顺序、学生分数、精确差值与逐行长度须在本地核。公开文件不包含原始映射，不支持跨轮逐题连接。
