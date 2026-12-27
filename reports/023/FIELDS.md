# PLAN-B 023 · 公开数据与复算

项目根目录执行 `python -B src/023/rebuild.py`，使用标准库和 NumPy，保留断言。脚本不读取原片、旧轮或主程序。逐份检查 [CSV 清单](manifest.json) 的行数、字节、SHA-256，从匿名分配和结果重建各方法命中、损失、预算行数、公开成本恒等式、上限、全部 10,000 个块抽样结果、区间和首条判定。

公开数据以封存的分配为起点。原始排序、精确分差、拆分摘要、配对次序、教师长度、逐行身份与分数、文件内容及真实计费需要私有证据。公开表只能核查成本通过标志、按候选数汇总的行数与长度总量之间的算术关系。两轮匿名编号不可连接。

## 读表约定

UTF-8 CSV。读入时保留字符串，尤其是随机 24 位十六进制编号、名次档与分数形式的有理数。NA 为不适用。使用 Fraction 解析非损失统计，损失使用 binary64 往返精度。命中率单位为 %，差值为百分点。C 为唯一主分析，V 只检查方向。学生下标 0、1、2、3 依次为 gemma-2-2b、lfm2.5-1.2b、qwen2.5-1.5b、smollm3-3b。mean 行按题内四人等权、题间等权计算，改判和名次分布用题与学生组合数。学生损失不跨学生合并。

## 教师阶段

- [flow.csv](flow.csv) 的 total、zero、N、positive 分别为原题、零通过、可解题、正例行数。both 表示两半都有正例。eligible_n 至少四条正例，paired 为两题块数，single 为未配题数（含 middle 中位题）。按顺序淘汰 d2 非严格、成本过高、深度条件未过的对数为 no_gap、cost_reject、deep_reject。前两项通过余 e 对，三项通过余 m 对。
- [allocation.csv](allocation.csv) 每题一行。qid 为本轮新编号，band 是正例数档，both 以 117 与 118 为界。quart 是域内 n≥4 的 d2 升序四分档。pair_id 只在两题块中有效，role 为扩至四条的 a、免评的 b 或未配 single。E 为可交换。P23、D、Dm 为是否交换，U 为边际交换概率。后缀 _k 表示评分行数，U_k 为期望，实际每次仍为 2＋2 或 4＋0。Full 按频表核算，单条免费。
- [exchange.csv](exchange.csv) 每对一行，含未通过对。d2_ok、cost_ok、d4_ok 各表示独立条件，E 是前两者的交，P23 再要求第三项。a、b 都是 qid。
- [frequency.csv](frequency.csv) 按域、正例数 n 聚合题数 questions。[costs.csv](costs.csv) 中 rows、proxy 为单名学生评分行和教师长度代理总量，后缀 4 为四人合计，_K2、_Full 为比值，_delta 为相对 K2 的差。switches 为交换对数，overlap_P 为与 P23 同时交换的对数。added、saved 是交换规则在 a 侧增加和 b 侧省去的代理总量，violations 为交换超出逐对上限的对数。非交换类的交换统计置零。U 均为期望。
- [anchors.csv](anchors.csv) 为一次历史核账。restored 表示预期三项一致。rate 是本次随机选择命中末次出现步的百分率，expectation 是同题正例均匀选择的解析期望。

## 学生阶段

- [repeat.csv](repeat.csv) 每题每生一行，沿用 allocation 字段。rank 为该生全池首选在教师排序的名次档。winner_class 按同题四人固定顺序首次出现编号，相同表示同一全池首选，跨题无意义。后缀 H、strict、exact、near 分别为输出相同、候选行相同、原分等于最高、距离最高至多 0.005。J 为最高均分减选中行均分，单位 nat/该生 token。contribution 与 vs_Dm 是 P23 相对 K2、Dm 的单题命中差。Full 恒命中、损失为零。U 的各统计量取 (1−U)×K2＋U×D。
- [pairs.csv](pairs.csv) 在 exchange 基础上给每对假设交换时 a 侧新增命中 g、b 侧失去命中 l 和净变化 w，后缀 0–3 为各学生。aJ、bJ 加学生下标是两侧损失新减旧。被拒对也保留潜在变化，汇总收益只在 E 内按对应动作计。disagreement 为 P23 减 Dm 的动作标志。
- [decomposition.csv](decomposition.csv) 对 E、各交换策略、仅 P23、仅 Dm、共同交换、都不交换分别计 count、g、l、w。sign 是该行学生或四人总净变化的符号。pp 以整个域为分母。aJ、bJ 是各侧损失变化的和。U 为精确期望。
- [students.csv](students.csv) 各生的 hit、strict、exact、near 为四口径命中率，fix、harm、delta 相对 K2。J 为均值，另列中位数和最近秩 P90、P99，U 不报分位数。J_delta 为相对 K2 的差，relative 为差除以 K2，正值表示代价增加。零对零为 0，从零升高为 NA。nonworse、safe 指不升及不超过 1.10 倍。
- [summary.csv](summary.csv) 每域整体命中。F 为 K2、D、Dm、U 中的最高者，竖线分隔并列，best 为相应命中率。delta、gamma 分别是 P23 相对 K2 和 F 的差。vs_ 列逐个给出差值。
- [bounds.csv](bounds.csv) 的 any_gain 和 exact_gain 为 E 内任意数量、固定 m 对的最大净增量，mean 行要求共享分配，individual_gain 允许各人独立选择正净收益对。[curve.csv](curve.csv) 的 shared 和 votes 则假设共用最终回答，取同题入围全池首选的最高票数累计。hit 为学生分别选答时的覆盖率。
- [diagnostics.csv](diagnostics.csv) 按 band、both、quart 分开列题数 N、题与学生组合数 events、首选名次计数、命中率及改判。[examples.csv](examples.csv) 每域在 E 内分别按正负净收益绝对值降序，平局按 pair_id 升序，各取至多五对。是否实际交换见 P23。
- [bootstrap.csv](bootstrap.csv) 按生成顺序记录 C 的 delta 和 gamma，每次用相同的两类块重选最强整体对照。[decision.csv](decision.csv) 的 stage 是第 6 节首个命中编号，anycap 与 exact 为 C 的共用上限，dl、gl 是两个区间下端，vd、vg 为 V 方向检查。pos 为命中改善人数，nonworse 为损失不升人数，safe 为四人均满足 1.10 倍保护。
