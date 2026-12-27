# PLAN-B 026　按教师评分选择偏好对，会让 DPO 的正负回答看到不同的题面吗？

v1.0 · 2026 年 12 月 28 日 · 研究者转交并明确授权后执行 · 一次 CPU 筛查 · 不训练 · 止于 026

## 1　问题和边界

PLAN-B 研究怎样利用已有数学推理轨迹改进学生模型的训练数据。022–024 终止了几项 SFT 正例挑选及评分预算规则。025 续跑 01 从已训练检查点独立重建了单次成功率和八次覆盖。前者提高 2.113 个百分点，后者提高 0.607 个百分点。覆盖缺口 +0.609 的区间跨零，停止用这批结果推动覆盖方法。不改旧轮、不补跑。在新交接中分开记载 025 初次第 1 条输入阻断、按完整交付口径第 1 条公开交付受限、续跑本地科学判定第 3 条。

026 改查直接偏好优化（DPO）的训练输入。同一题的正确和错误回答分别接在题目后面。若从末尾留 2,048 个 token，长回答可能挤掉全部题面，短回答保留全部题面。**从同题正负池各取教师平均对数概率最高者，相比各自均匀抽一条，是否明显增加“一边保有全部可用题面，另一边完全失去题面”的偏好对比例？** 只查预处理后的可见文本，不能声称偏好标签失效、模型理解改变或性能下降。

[作者论文附录 B.2](https://arxiv.org/html/2611.26803v1)已报告独立 DPO 在更长窗口下可能退步，两阶段多数相近。不能假设保留越多就越好。已有[截断偏好数据研究](https://arxiv.org/abs/2505.17122)。旧版实现差异本身不构成方法贡献。负责人设计前看过配置、构建器、两种文件字节数和旧轮汇总，尚未统计本轮发生率。T1 已反复探索，026 只作筛查。

## 2　先检查并冻结

1. 只在 [L-Dramatic/PLAN-B](https://github.com/L-Dramatic/PLAN-B) 的 main 按 `AGENTS.md`、`DIALOGUE_SYNC.md` 执行。核 `git status -sb`、分支、身份、读取与全部推送目标、远端 main、断点和待推提交。运行 `python tools/archive.py status`。先查最新脱敏对话、回执及暂停状态，再看 `HANDOFF.md`、`CODEX_NEXT.md`、025 续跑报告与判定、024 输入清单。研究者的本次明确授权仅解除等待 026 的状态。
2. 基准 `e19b2aa0857949006ea166c7b331084ba260b969`，含成果 `3e970409ccf58c65a226462415e398f6ec21f6c2`。若只新增脱敏对话，核实后记录实际头。已有 026、其他实验、冲突或无法隔离的改动时先报告，不覆盖。将任务原字节存 `reports/026/TASK.md` 并计算 SHA-256。仅新增 `src/026/`、`tests/026/`、`reports/026/`、确认忽略的 `.private/026/`，及必要导航、交接、脱敏对话。复核稿、转交提示和外部附件不入库。
3. 先实现主程序、独立校验器和合成测试。读取真实轨迹前冻结任务、代码、测试摘要、输入清单、分词器版本、公式、顺序、种子、门槛、发布与预算到 `protocol.json`。核验公开清单、分词器和合成样例可提前完成。记北京时间首次读入与失败时间。真实输入后只修客观实现错误，保留原版本、证据、改动和重核记录。不能改假设、挑模型或事后加阈值。
4. **费用 0 元**。本机 CPU 最多 4 逻辑核，数值库单线程，内存上限 8 GiB，新增磁盘 2 GiB，含开发、执行和复核共 10,800 秒，至少预留 900 秒收尾。项目 Git 同步单列。分块编码、流式验算，禁存全量 token 列表。禁租卡、GPU、权重、模型推理、训练、远程打分、执行上游仓库脚本或更改全局环境。不得访问 T2、保留的 345 题、学生评分、025 矩阵和其他项目。

## 3　输入及最少依赖

**训练池。** 对照 `reports/024/inputs.json` 原始 Git 字节的 SHA-256 `cfcfe22c4de0797504edfcf3f2d19c4985df26ec3c4e8b5430d16c6e67a5e256`。只取 `files` 中 `math/t1/rollouts/1.jsonl` 至 `234.jsonl`，去掉 `math/t1/` 后从 `.private/022/raw/` 下只读。固定 [T1 数据版本](https://huggingface.co/datasets/vashistht/rollout-reuse/tree/dfc397923191a0ec3813b0feec74d94709a1619c) 共 234 片、691,385,400 字节。逐片核 `path,size,observed,actual` 即路径、字节、行数和 SHA-256。拒绝路径逃逸。不下载补片、不读其他历史私有文件。

**分词器。** 固定 Qwen/Qwen2.5-1.5B 基座版本 `8faed761d45a263340a0528343f099c05c9a4323`。首选本地可核准的同版本 `tokenizer.json` 及 `tokenizers==0.22.1`。除项目 Git 外网络响应体合计上限 32 MiB，每个资源至多重试一次，仅限以下官方来源与对应文件的官方重定向。完整校验 TLS，不发送私有数据，不写入账号凭证。

- 必要时从 [HF 固定版本树](https://huggingface.co/api/models/Qwen/Qwen2.5-1.5B/tree/8faed761d45a263340a0528343f099c05c9a4323) 或该版本已有可信元数据核验 [tokenizer.json](https://huggingface.co/Qwen/Qwen2.5-1.5B/resolve/8faed761d45a263340a0528343f099c05c9a4323/tokenizer.json)。普通 Git 对象核 blob SHA-1，LFS 对象核内容 SHA-256。记录大小、来源与实算 SHA-256。禁止浮动版本、镜像及远程自定义代码。
- 仅当缺组件时，允许从 [PyPI 0.22.1](https://pypi.org/pypi/tokenizers/0.22.1/json) 和 files.pythonhosted.org 取唯一匹配本机 ABI 的官方二进制 wheel，下载前从发布清单取名和 SHA-256，验完后 `pip install --no-index --no-deps --target` 到本轮忽略目录。Windows x64 常用 `tokenizers-0.22.1-cp39-abi3-win_amd64.whl` 的 SHA-256 为 `65fd6e3fb11ca1e78a6a93602490f134d1fdeb13bcef99389d5102ea318ed138`。不装其他包，不从源码构建。用已有 Python 3.11+ 和 NumPy。
- 记录真实网络尝试、字节、缓存及失败。缺依赖或输入无法核验，完成合成测试和明确的缺项回执即可。不要用字符数、教师的长度字段或另一分词器替代。下列文献和代码链接只供溯源，无须额外联网。

## 4　从同一候选池重建配对

参考作者 [构建器](https://github.com/vashistht/rollout_reuse/blob/2bd66456403a55e5d8b2ea4e18717fd064142aaa/decompose_rl/sft/build_grouped_rollout_datasets.py)、[教师组配置](https://github.com/vashistht/rollout_reuse/blob/2bd66456403a55e5d8b2ea4e18717fd064142aaa/configs/math/t1/qwen2.5-1.5b/dpo_top1_shuffled.yaml)、[随机组配置](https://github.com/vashistht/rollout_reuse/blob/2bd66456403a55e5d8b2ea4e18717fd064142aaa/configs/math/t1/qwen2.5-1.5b/dpo_random.yaml)。按下列规范独立实现。

1. 按文件名的数值顺序及片内物理行序读取。以 `question_key or input` 为题键，验证题键与原始 `input` 一一对应。检查 step 与文件编号、uid、输入和 output 类型。要求 239,592 行、14,976 个 (step,uid) 组、11,916 题、10,897 题有正例。按原数值 score 分正 1 和负 0，共 139,923 正和 99,669 负。保留物理行权重，报重复输出，不擅自去重。正负都存在的 **10,378 题** 构成固定分母。不得挑子集或按候选数加权。
2. 教师分按 `behavior_logp_mean`、`rollout_logp_mean`、`logp_mean` 顺序取首个非 null 值，要求有限。T 在两侧分别按分数降序、整数 step 升序、片内先后取第一。记录并列。U 在每题两侧各自独立均匀抽取，**主对照直接算精确期望**。R42 作作者随机臂诊断，按题键首次出现顺序仅遍历混合题，用一个 Python `random.Random(42)` 依次在原行序正、负池各 choice 一次，再用同一 RNG shuffle 所有对。T 文件顺序用题目正例比例降序、原 input 升序，再用 `random.Random(43).shuffle`。统计按题配对，不按两文件行号。
3. 独立检查 T、R42 的题键与行选择。另试按附录重建作者文件摘要。若只因序列化或运行时差异未对齐，明确标“按规则重建，未验证文件字节一致”，不得写成精确复现作者实际训练。若影响分组、排名或主估计，按第 7 节第 1 条停止。

## 5　分词、事件及唯一主估计

按作者[训练入口](https://github.com/vashistht/rollout_reuse/blob/2bd66456403a55e5d8b2ea4e18717fd064142aaa/decompose_rl/sft/dpo_trainer.py)和 TRL 0.26.2 [编码](https://github.com/huggingface/trl/blob/v0.26.2/trl/trainer/dpo_trainer.py#L712-L733)、[截断](https://github.com/huggingface/trl/blob/v0.26.2/trl/trainer/dpo_trainer.py#L1511-L1555)模拟纯文本 decoder-only、无 token_type_ids 路径。使用 `Tokenizer.from_file`，关自动 truncation 与 padding，分别对原 input 与各 output 做 `encode(..., add_special_tokens=False)`。不 strip、不拼起来分词、不加模板或 BOS。即使末尾已有 EOS，也依旧版再计一个 EOS。用固定文件模拟，未验证历史机器实际安装情况。

定义 p 为原题 token 数与 768 的较小者，先保留题面的末 p 个 token，要求 p>0。c 为原回答 token 数，u=c+1。主窗口 L=2048。`keep_end` 取拼接序列最后 L 个 token。保留题面长度和状态为

$$
r=\min(p,\max(0,L-u)),\quad F=[r=p],\quad Z=[r=0],\quad P=[0<r<p].
$$

F 表示完整保留**先截到 768 后的题面**，另报原题本已超过 768 的比例。单独统计正负两侧 F/P/Z 九格。主事件为一侧 F、另一侧 Z，保留两种方向的计数。双方均 Z 或部分丢题都不计入主事件。

$$
A_q(T)=F_+ Z_-+Z_+ F_-,\qquad
A_q(U)=f_+z_-+z_+f_-,\qquad
\Delta=100\,\mathrm{mean}_q[A_q(T)-A_q(U)] .
$$

小写 f、z 分别是该题该侧池内 F、Z 行所占比例。H 表示 100 倍题均事件率，单位 %。Δ 为百分点。对固定 10,378 题，U 的均值没有抽样误差。另报题间敏感性。按原始题键 UTF-8 字节升序，使用 NumPy `Generator(PCG64(26026))`，每次 `integers(0,10378,size=10378,dtype=int64)`，连续 10,000 次有放回整题抽样，整题携带所有比较。排序取第 250 和 9,750 项，无插值。唯一决策区间用于 Δ，不把负例、候选对或抽样轮次当独立训练重复。

## 6　随主分析一次计算的诊断

- **哪边在驱动。** 用上式分别算 T 正配 U 负、U 正配 T 负的两个精确混合值。令 H(X,Y) 第一位为正、第二位为负，正侧贡献取 [H(T,U)−H(U,U)+H(T,T)−H(U,T)]/2，负侧同理，和应等于 Δ。另报 T、U、R42 的完整九格、两边回答长度分位数及按方向的反例总数。
- **同阶段对照 S。** 对每题正侧只在 T 正例所属 step 的正池均匀取，负侧同理，两个 step 可不同。精确算 H(S)，保留所有退化池，报告单候选比例。不能因此宣称完全排除阶段混杂。
- **窗口和实现。** 原配对不变，L=4096 重算 T 和 U。另在 2048 用 `keep_start` 模拟各臂。此时题面保留，原回答丢失数为 `max(0,c−(L−p))`，单列仅少 EOS 的情形。报告仅一侧丢失原回答 token 的概率及两侧损失分布。新版 [TRL 1.14 文档](https://huggingface.co/docs/trl/v1.14.0/en/dpo_trainer) 默认保留开头。不能把回答缺尾等同于丢题、答案错误或梯度失效。
- **简单修复的上限。** 2048 下若两侧均有 F 候选，各选最高分 F。否则两侧都回退 T，不丢题。报可行比例、原 T 主事件中可消除的比例、残余事件、正负各自降了几名、分数及长度变化。原事件数为零时消除比例记 NA。另算直接剔除非双 F 的 T 对会损失多少题。此处没有量化训练收益。
- 分解每题 T−U 为正、零、负的数量和贡献。私下保留双 Z、部分丢题、T 优于 U、修复失败的例子和定位信息。所有诊断必须和主分析一次冻结，不能挑选诊断替换主结果。

## 7　按顺序判定，记首个触发项

门槛是负责人预设的计算投入标准，属于探索性筛查。以未舍入值判断，科学条件所用的汇总在同一次执行中产生。命中停止后只做核验和交付。

1. 输入、分母、主规则、独立核验或预算不合格，记执行受阻，无法科学判定。若仅公开范围有限，具体列出影响，另列本地有效结果。
2. 若 H(T) < 10% 或 Δ < +5.00 个百分点，停止。主事件太少或选样带来的增量太小。
3. 若 Δ 的区间下端 ≤0，或 H(T)−H(S) ≤0，停止。证据不稳或同阶段对照未保留方向。
4. 若 4096 的 H(T) 高于 2048 的一半，停止将其作为集中在短窗口的机制推进。更长窗口诊断不评价训练质量。
5. 若简单修复能消除至少 95% 的 T 主事件，归为简单预处理可以处理的现象，停止复杂选样方法投入。要明确修复仍可能有代价。
6. 全部通过也只记“历史配置下存在值得复核的输入差异”，由负责人决定是否另查现实配置、偏好信号和独立资料。禁止认定方法成立、宣称 ICML 创新、自动启动训练或 027。

## 8　核验、保存、同步

- 合成测试覆盖空池、二元标签、重复、打平、跨 step、早晚两组的随机顺序、UTF-8、题面 768/769、p+u=L 与 L+1、u=L−1/L/L+1、仅 EOS 丢失、两方向主事件、双 Z、退化池、修复回退及判据等号。
- 第二实现独立解析、排序，核对所有混合题的正负数、入选物理行及类别。长度用单条与批量编码交叉核至少前 256 题全部候选及边界案例。用显式 token 类型序列切片验证长度公式。按题直接枚举正负组合核对 U、S 和混合对照，不保存笛卡尔积。核九格和、两侧贡献和、修复单调性。用独立聚合途径重算主估计、10,000 次整题重采样和首触发项。计数精确，百分点容差 1e−8。交代共用依赖，保留失败及修复证据。
- **本地私有**保存行与题的稳定配对键、每题两侧数量、长度、分数、排名、step、状态、各臂主事件与期望、修复动作、例外、每次重采样主值、复算命令和摘要。原轨迹保持只读。禁止公开源数据、文本、token、题号、映射、哈希题键、逐例记录、可逆细格、分词器文件、wheel、本机路径、凭据、原始聊天及任何旧轮私有材料。
- **仓库公开**仅本项目原创代码与合成测试、任务、来源清单、`protocol.json`、`REPORT.md`、`summary.csv`、`diagnostics.csv`、`decision.csv`、`checks.json`、`resources.json`、`FIELDS.md` 和清单。只给无法复原单题的大组统计。给完整分母、两方向计数与期望总和、区间、同阶段及跨窗口结果、简单修复成本、限制和失败。若罕见格组合可还原，合并或私存，说明缺失。公开端在干净副本重算汇总算术、判定和测试，私有端独立重算全流程。标明公开材料能核到哪一步。不得推定上游代码许可覆盖所有材料。
- 更新导航、任务入口和交接。按现有授权逐项审暂存差异和待推历史，仅将允许公开的成果普通推送至指定仓库，回读验证。每次主对话结束前，含阻断与失败，按 `DIALOGUE_SYNC.md` 另行同步经人工检查的脱敏交流、索引与交接指针。不可安全同步时留本地待办，说明原因。禁止强推、全仓暂存或上传原始对话。回执含实际轮次、两次完整 SHA 或未提交原因、远端回读结果、对话相对路径、费用和首个停止项。**止于 026。**

## 附录　作者文件一致性参考

只在本地逐行计算摘要，无需保存或下载作者派生文件。顺序参见第 4 节。原行读取保留 JSON 字段次序。按下列次序构造，默认 Python `json.dumps(..., ensure_ascii=False)`，UTF-8，每行 LF。

1. `prompt` 为原 input，`group_key` 为题键，`question_key` 取正行 `.get("question_key",题键)`，`chosen,rejected` 为正负原 output，`uid` 为正行 uid，`num_pos_available,num_neg_available` 为题内两侧行数。
2. 先正后负，各自按输入顺序复制除 input、output 外的原键，分别冠 `chosen_`、`rejected_`。仅 T 再追加 `pair_rank_within_question,chosen_teacher_rank,rejected_teacher_rank,teacher_topk_limit` 均为整数 1，再加 `selection_strategy` 为 `teacher_logp_mean_aligned`。
3. 两臂追加 `question_num_total,question_num_pos,question_num_neg,question_pool,question_pass_rate_global,question_avg_pos_teacher_logp`。pool 为 `mixed`，通过率为正例行数除以总行数。正例先按整数 step、uid 升序，再以 Python sum / len 求均值，记录 Python 版本及浮点求和差异。
4. 两文件均 10,378 行。T 的 `dpo_top1_random_order.jsonl` 为 85,812,154 字节，SHA-256 `99c06475b301e4e97710009e37ddded7519b9cc596441ca9c62a35da6a9b2469`。R42 的 `dpo_random.jsonl` 为 73,546,985 字节，SHA-256 `44d5dbc1ab758f4af254b0d7840b5905164d0305322f2a8878d69d35720790fd`。文件大小包含元数据，不能据此推断 token 量、截断率或方向。
