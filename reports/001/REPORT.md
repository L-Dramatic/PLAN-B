# PLAN-B 001 · Prefix Consistency 单预算点复现

**结论为未完成。** 在 GPT-OSS-20B × AIME 2025、自判、保留 75%、full、K=1、每题 250,000 生成 token 的指定条件下，Standard MV 和初答长度可以从逐条记录重建。表 16、表 17 的两种 PC、表 26 的续答长度缺少任务书唯一允许的续答文件。根据[任务书](TASK.md)第 6 节，必要输入缺失优先于局部吻合。没有得到可用于判断两种 PC 效果的独立复现结果。

[冻结协议](protocol.json) · [输入清单](inputs.json) · [逐项对照](summary.csv) · [逐题诊断](diagnostics.csv) · [逐次统计](repeat.csv) · [核验记录](checks.json) · [代码与复核命令](../../src/001/README.md)

## 输入差异与停止依据

[论文 v2 附录 D.5](https://arxiv.org/html/2605.07654v2#A4.SS5) 给出截点和续写次数，[G.3](https://arxiv.org/html/2605.07654v2#A7.SS3) 定义预算、平票及重放误差。逐项核对了[表 16](https://arxiv.org/html/2605.07654v2#A4.T16)、[表 17](https://arxiv.org/html/2605.07654v2#A4.T17) 和[表 26](https://arxiv.org/html/2605.07654v2#A9.T26)。

[Zenodo 20082164 v1](https://zenodo.org/records/20082164) 的说明与压缩包 README 均描述默认条件的单次续写。记录页访问遇到验证，改由[同一记录的官方元数据](https://zenodo.org/api/records/20082164)核对。首次传输在 140 秒时中断，残包 69,110,360 字节隔离未使用。原链接重取完整包，74,934,915 字节，MD5 为 `2fcde28e57db47790599e73ad890c5df`，与官方及任务书一致。SHA-256 为 `7d1002a6d53cfa236451acddc12f62b55eeb1f7e3cab33c5c2b3e2625844c5f9`。

先检查中央目录 131 项的路径、重复、大小、加密和符号链接，再只读包内说明。目标目录 `data-self-judge/gpt-oss-20b_aime2025_jsonl/` 有 6 个文件。普通初答和对账 JSON 各 1 份，无 semantic 初答。精确匹配 `*_rm25pct_full_x1.jsonl` 为 **0**，同截点的 `_rm25pct_full_x3.jsonl` 有 1 份。另一个 x1 是 marker 文件。未解压或读取任何替代续答、其他条件或其他格的记录。

指定版本的 [jsonl_loader.py 第 68–96 行](https://github.com/naoto-iwase/prefix-consistency/blob/6209e79bd929df491f7e00d579b28eedc86ed539/analysis/wmv/jsonl_loader.py#L68-L96) 允许同截点取更大 K 的文件，[第 207 行](https://github.com/naoto-iwase/prefix-consistency/blob/6209e79bd929df491f7e00d579b28eedc86ed539/analysis/wmv/jsonl_loader.py#L207) 限定每槽取前 K 个。论文脚本的 [_utils.py 第 106–128 行](https://github.com/naoto-iwase/prefix-consistency/blob/6209e79bd929df491f7e00d579b28eedc86ed539/analysis/paper/_utils.py#L106-L128) 也允许选择更大 K。[转移表脚本](https://github.com/naoto-iwase/prefix-consistency/blob/6209e79bd929df491f7e00d579b28eedc86ed539/analysis/paper/table_transition.py#L798-L831) 向统计函数传 K，[长度表脚本](https://github.com/naoto-iwase/prefix-consistency/blob/6209e79bd929df491f7e00d579b28eedc86ed539/analysis/paper/table_token_stats.py#L183-L186) 将选中文件交给遍历全部续写的函数。二者在回退时可能采用不同分母。这是源码层的差异，不能据此确定论文实际使用了哪份记录。**任务书禁止回退**，不验证 x3 内容，也不推断其与缺失 x1 等价。

## 目标逐项对照

下表的作者汇总列仅为锁定后读取的参照。破折号表示本轮无相应观测或无对应汇总。全部原始精度和差值见 [summary.csv](summary.csv)。

| 表与指标 | 论文 | 逐条自算 | 独立复算 | 作者汇总 | 判定 |
| --- | ---: | ---: | ---: | ---: | --- |
| 17 · Standard MV | 0.881 | 0.8809333333333333 | 0.8809333333333333 | 0.880933 | 吻合 |
| 17 · PC-linear | 0.887 | — | — | 0.887133 | 缺 x1 |
| 17 · PC-cubic | 0.888 | — | — | 0.887800 | 缺 x1 |
| 16 · rC / rW / D | 87.8% / 42.6% / 45.2 个百分点 | — | — | — | 缺 x1 |
| 26 · 最大初答槽位 N | 128 | 128 | 128 | — | 吻合 |
| 26 · 初答 token 均值 | 11,159 | 11159.194791666667 | 11159.194791666667 | — | 吻合 |
| 26 · 续答新 token 均值 | 3,598 | — | — | — | 缺 x1 |
| 16 · 附加 AUROC | 0.726 | — | — | — | 未核 |
| 17 · 附加 MV ci | 0.002 | 0.0023267946478650265 | 0.002326794647865027 | 0.002327 | 吻合 |
| 17 · 附加 linear / cubic ci | 各 0.002 | — | — | 0.002335 / 0.002439 | 未核 |
| 17 · MV 已付 token 均值 | — | 242587.52186666665 | 242587.52186666668 | 242587.5 | 吻合 |
| 17 · MV 单位数均值 | — | 48.10246666666667 | 48.102466666666665 | 48.1 | 吻合 |

作者两种 PC 条目的平均 token 均为 240373.4，平均单位数均为 37.0。两项都没有独立核验。缺失的双侧题集、金标、父项逐槽答案和长度、有效配对数、五类转移、Q*、两种 PC 的票与预算轨迹均不可判定。没有将缺失记成零、错答或通过。

## 从初答到核验

1. **冻结。** 北京时间 2026-12-22 08:09:59，记录任务、配置、代码、测试和输入版本的摘要并保留只读快照。任务原件 SHA-256 为 `2e417ac4fa04cfc5bbfd2d0ebad8a231d7858c14a259713fd1eced8703a045ff`，协议 SHA-256 为 `7fa85bd62947ca6a2860eab9180c9629febf1105da951661e63e3902baebe7d4`。冻结后 10 项合成测试全部通过，随后才打开初答。合成测试中的 PC 情形不构成真实 PC 观测。
2. **输入与分母。** 30 个唯一题键，重复 0，30 个金标均为字符串，题题 128 槽。表 26 初答分母 3,840，长度和 42,851,308。MV 入池 3,839，唯一排除项为 PARSE_FAILED，已知费用 14,846，仍计入表 26。其余入池长度和 42,836,462。缺字段、空答案、未知成本、零长和空题池均为 0。保留原答案字符串比较语义，无额外清洗。
3. **重放。** 按题键排序，外层 500 试次，内层 30 题，单一 Random(42) 连续有放回抽样。逐题按最小正成本消耗完整索引流，合计 78,787,000 次抽取。10,000,000 只决定随机流位置。每次只累计不超过 250,000 的最长完整前缀，等额接受，首个超额即停止。计票按首次出现顺序破平票，赢家锁定后才对照金标。PC 流 45 未启动。
4. **原始计数。** 正确 13,214 / 15,000，最高票平局 727 次，无答案 0 次。合计接受 721,537 单位，已付模拟长度 3,638,812,828。每次均保存首个超额槽位和费用。先求每题 500 次正确率再等题权平均。ci 按冻结式计算，仅表示固定题池和答案池下的蒙特卡洛误差。没有生成新 token，也未测真实延迟或部署成本。
5. **独立核验。** 08:10:19 锁定自算表、轨迹、版本和命令。第二套实现重读同一初答，独立核对 30 个池、长度分子分母、成本守恒，按随机数和槽位重建接受前缀与首个超额项，检查 500 次试次起始状态及最终状态。15,000 次逐条比较赢家、票表、正确性、费用、单位数和平票，离散差异 0。6 个未舍入汇总与独立计算的最大绝对差为 2.911 × 10⁻¹¹，低于 10⁻¹⁰。公开表脚本另从逐题、逐次表复算同六项，并恢复整轮判定。
6. **对账。** 08:10:38 才读取目标汇总。meta 为 30 题、128 初答、500 试次。只取三方法指定预算的四个字段。按作者路径对准确率与 ci 用六位、费用与样本数用一位 round，MV 四项完全一致。论文比例用三位定点，长度取 int(round(mean))。采用 Python 浮点就近舍入，正中间取偶。MV 准确率处于 0.8805 与 0.8815 之间，ci 处于 0.0015 与 0.0025 之间，初答均值处于 11158.5 与 11159.5 之间，无临界等号。原始值与显示值的差不等于格式化后不符。

## 字段字典

- **共同约定。** UTF-8 CSV，题键 qid 为本项目随机匿名串，按匿名串排序，不编码原编号。trial 从 1 至 500。布尔用 0/1，NA 或 JSON null 表示缺失、未核或无对应值。核验中的 false 结合 reason 区分输入阻断和数值不符。
- **diagnostics.csv。** 每题一行。slots 为初答原槽数，init_sum / init_n 为全池长度和与条数。mv_pool / mv_drop 为有效与排除数。mv_excluded_known 为排除项已知费用之和，mv_excluded_unknown 为费用不明条数。mv_missing、mv_null、mv_parse、mv_unknown、mv_nonpositive 依次标记空槽、空答案、解析失败、无法提取数值、转换后非正，互斥。mv_zero、mv_unknown_cost、mv_missing_field、mv_parse_flag 是可重叠的原始审计计数。CC、CW、WC、WS、WO 为任务书五类，regen_sum / regen_n 为续答长度和与条数，pc_pool / pc_drop / no_regen 为组池、排除与无续答计数，本轮均缺测。
- **repeat.csv。** 每个 qid × trial 一行。mv / linear / cubic 后缀 ok、tie 为正确、最高分并列标记。mv / pc 后缀 cost、n 为纳入的生成 token 数及完整单位数。same_win 是两种 PC 均有赢家且一致，both_none 是双方均无答案。对应列在 diagnostics 中为题内合计。两种 PC 列均为 NA，无法构造跨方法配对。
- **summary.csv。** table、metric、role 表示表号、指标和必测、附加或对账角色。paper、computed、independent、public、author 依次为论文目标、主实现、独立实现、公开表复算、预存汇总。paper_display 是按论文精度格式化的自算值。delta 为自算减去对应参照，raw 表示未将自算值提前舍入。match 按相应显示规则判断，denominator 指分母范围，status 为逐项状态。表 16 两率用百分数，D 用百分点，准确率和 ci 用比例。

## 资源、许可与边界

Python 3.14.0、已有 NumPy 2.3.5，Windows AMD64。实验进程限制 4 个逻辑核，BLAS 单线程。主重放、独立核验和对账依次耗时 7.05、3.82、0.18 秒，三步单进程最大工作集 103.1 MiB。自 08:00 至统计打包约 12 分钟。已计下载载荷约 140.0 MiB，含残包，少量网页核读、错误响应和协议开销未精确计量。打包时本轮私有材料约 160.2 MiB。无 GPU、推理、判分服务或支付。资源明细与版本见 inputs.json。

数据来源为 Naoto Iwase、Yuki Ichihara、Mohammad Atif Quamar、Junpei Komiyama 的 [Reliable Chain-of-Thought via Prefix Consistency](https://doi.org/10.5281/zenodo.20082164)，数据按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 标注。作者另提示模型输出受各自条款约束。这里仅提供自算匿名统计与注明来源的少量对账值，未分发原始模型输出、题面、答案、金标、原编号、映射或第三方源码。修改包括重放、统计汇总、随机匿名化和缺测标记。

研究者授权并派发由 ChatGPT 主持设计与复核的任务。Codex 实现与执行两套程序、检查证据并整理报告。两套程序由同一执行者编写，尚待 ChatGPT 独立研究复核。范围仅为固定离线池，不支持对方法优劣、在线换支或新题泛化作结论。已停止，002 未获授权。
