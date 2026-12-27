# 026 字段及复核

## 公开核验

在只含本轮公开交付文件的干净副本根目录，用 Python 3.11+、NumPy，执行以下命令。使用 -B 避免字节码写入，数值库设单线程。

```text
python -B src/026/release/verify.py
```

入口核文件摘要、冻结对象、输入清单数量、27 项无原片合成检查、主表算术、两侧贡献、修复、保留开头分解和首个判据。原 src/026/public.py 留作冻结历史，对长窗口隐藏格不兼容。公开入口只检查给定区间如何影响判定，不能重建抽样区间、源文件行选择、原始分词或历史环境。正式核算还在冻结前使用固定分词器完成第 28 项检查。

## 表的解释

- [summary.csv](summary.csv) 每行一个条件，den 为 10,378 题。T 为教师两侧首选，U 为两侧独立均匀，R42 为指定随机文件，S 为两侧各自所在 step 池均匀，TU 和 UT 的字母按正、负顺序，fix 为可行才改选的双 F。后缀 4096 仅改变窗口，默认 2048，均保留结尾。F 完整、P 部分、Z 无题面。两字母第一位为正侧。九格与 event 为题数或期望题数，event 等于 FZ 加 ZF。H 是 event 除以 den 再乘 100，单位 %。
- [diagnostics.csv](diagnostics.csv) 的 group、arm、metric 共同定位 value。unit 为 questions 时是题数或期望数，pct 为百分数，pp 为百分点，tokens 为 token 数，ranks 为排名变差的名次，score 为原教师平均对数概率之差。NA 表示隐藏的细格或不适用，不作零处理。分位数为等题权经验分布累计质量首次达到目标比例的值。池内均匀的臂按每条 1 / 该侧池大小分摊题权。
- contribution 中 pos 为 [H(TU)−H(U)+H(T)−H(UT)]/2，neg 交换正负角色。single、single_pct 分别为单候选题数和比例。ties 为并列首选，prompt 为原题超过 768 的情况。partial 表示至少一侧 P。delta_n 和 delta_contribution 按每题事件概率差的正负零分组，all 为总体，FZ、ZF 为分方向统计，贡献始终除以全部题数。
- keep_start 在 2048 窗口保留开头，pos_only、neg_only、both、neither 按丢失原回答 token 的侧别划分，either 为恰一侧丢失。pos_loss、neg_loss 为各侧边际概率，pos_eos、neg_eos 为该侧只丢新增 EOS。answer_tokens 不含额外 EOS，lost_answer_tokens 以原回答为准，含零损失。rank_drop、score_change、length_change 均为修复后减原始值。fix 分母为全体，changed 分母为该侧实际换行题。repair 的 eligible 指双 F 可行，removed_pct 分母为 T 的主事件数。
- [decision.csv](decision.csv) 的 delta、lower、upper、T_minus_S 为百分点，removed_fraction 为 0–1 比例，stage 是第一个命中的条款。使用未舍入值，物理计数精确核，浮点百分点误差限 1e−8。公开隐藏 P 的交叉细格、修复的双 Z 细格、4096 两方向、并列、仅 EOS 和细分数分位。细格和逐题反例只在本地。
- [inputs.json](inputs.json) 记录版本、公开来源文件名、字节、行数、SHA-256 与外部响应体。observed 为行数，actual 为 SHA-256。分词器核普通 Git blob。原网络记录不含凭据和跳转参数。[protocol.json](protocol.json) 内 frozen 为冻结对象。[checks.json](checks.json) 记录复核证据和交付时修复。[resources.json](resources.json) 的时间、内存与磁盘分别为秒、进程工作集字节和目录文件字节，另记未测范围。[manifest.json](manifest.json) 仅列本轮公开文件的 SHA-256，不含自身及仓库导航。
