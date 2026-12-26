# PLAN-B 020 · 公开字段与复算

在仓库根运行 `python -B src/020/rebuild.py`。只需 Python 3.11 以上标准库，保留断言。程序只读 020 公开目录，核对 [CSV 清单](manifest.json) 的行数、字节和摘要。从逐题充分统计生成派生表，与发布字节逐一比较。另以独立算式重新计算 B、V、改对改错、同题配额、各格与删格最强对照和判据。无需读取旧轮数据或网络。不能用匿名表验证题面、原始概率、槽序、词元级判重或实际奖励，详见本地核验范围。

## 通用定义

CSV 用 UTF-8，qid、cat、cell 作为字符串读取，特别保留 cat 的前导零。数值为整数或既约分数，NA 表示无分母或不适用。B、V、选择率、平局率以百分数记，差、J、改对和改错以百分点记。先题内、再题间等权。对数是计数，不能把各题的对合池代替题均。qid 沿用 019 的随机匿名键，cell 仅为两个半窗类别，E1、E2、L1、L2 分别为步 1–32、33–64、937–968、969–1000。

| 代码 | 选择 |
|---|---|
| L / E / U | 固定后期、固定早期、两边各半 |
| R | 原始逐 token 平均 logp 较大 |
| C | 同半窗单窗参考中位秩百分位较高 |
| M | 减去所在半窗参考分数中位数后较大 |
| S / G | 较短、较长 |

除固定动作外同值各半。所有结果是精确枚举的期望，不抽样。main 是完整主口径，noloop 单独排除评估对中任一末尾循环，tight 单独收紧长度到 5%。两项沿用主参考和动作。original_ 前缀表示限定到该敏感性仍有双方向支持的题后使用原 10% 全对。

## 逐题材料

- [questions.csv](questions.csv) 覆盖 4,978 题，keptE、keptL 是完整去重后的两侧槽数，same 是被剔除的跨侧同答对数。reason 区分 empty_side、same（全同答）、length 和 included。详见[流失表](flow.csv)。
- cross_00.csv 到 cross_09.csv 按 qid 排序，每片至多 500 题。每题固定三种 mode、四个 cat 共 12 行，包括零计数。cat 依次为早期与后期奖励，10 仅早通过、01 仅晚通过，和 019 按整题有无通过的码不同。n 为对数。各规则的后缀 2 表示严格选后期的对数，T 表示半权对数，严格选早期数为 n 减前两项。p=(2×严格选后期数+半权数)/(2n)。better、worse 分别为 C 相对 R 在逐对期望通过率差上的正部和负部绝对值之和，均以半单位计，除以 2 倍该题全部对数后得到该类的题内贡献。
- within_00.csv 到 within_09.csv 用同一分片范围，side 为 E 或 L。all_pairs 为全部该侧近长无序对数，discord 为恰好一条通过的对数。R、C、S 各列 W 是严格选到通过者数，T 是异标平局数，allT 是该侧全部配对的平局数。按 (2W+T)/(2 discord) 求题内选对率。
- [质量表](quality.csv) 分半窗与 ref 单窗参考、eval 交集评估。groups 为题组数，effective 至少一个保留槽，kept 为保留槽数。rows 和 tokens 统计原始记录。nonEOS 末位非 EOS，cap 满 4096，intersection 为两者交集，internal 内部 EOS，only 仅 EOS，loop 为去掉可选末尾 EOS 后最后 32 个 token 连续精确重复四次。[参考表](reference.csv) 中每条保留回答等权。长度含 EOS，分数为 nats/token，p5、p25、p75、p95 用最近秩，median 为通常中位数。

## 派生结果

- [平衡表](balance.csv) 按 scope 和规则列双向共同题数 n、10 选早、01 选晚、两者平均 B。[主比较](summary.csv) 中 control 列出全部并列最强基线，best 为其分数。G 是 B_C 减 best。C_R、M_R、C_M 是平衡分数差。omit_ 表示删除该时间格再重选最强整体对照。common_within 是同时支持跨窗两方向和两侧窗内异标对的题。
- [实际频率](natural.csv) 在相应模式所有有对题上，V 为选中通过者的概率，late 选后期，switch 选早期，fix、harm 相对总选后期 L，net 为两者之差。quota 用题内平均 p 替代所有对的 p，ordering 是 V 减 quota。仅为 C、R、M 报配额。[逐对差](changes.csv) 的 C_R_plus、C_R_minus 是 C 对 R 的改对、改错，不是两个整体 V 做差再取正负部。C_L、C_R 是实际频率净差。beat_both 要求两者严格为正。
- [类别表](classes.csv) 中 all 为各类全部有支持题，common 为先限双方向共同题再要求该类非空。late 是题均选晚率，J 仅在 11 定义为 late 减 50。[窗内异标表](within.csv) 的 win、tie 分母均为题内异标对。[平局表](ties.csv) 的 tie_pct 对各题所有合格对的平局率取均值，tied 为原始平局总数。
- [损失分布](losses.csv) 和 [匿名题差](examples.csv) 固定主范围最强整体对照。delta 是各题的 C 减对照平衡分差。minimum 是最小有符号差，examples 是达到该值的题数，qid 是其中一个匿名例。[判定](decision.csv) 的 G 属于平衡任务，C_L、C_R、beat_both 属于实际配对频率。
- [协议](protocol.json)、[输入证据](inputs.json)、[核验](checks.json) 与 [资源](resources.json) 给出版本、摘要链、字段访问、合成测试、首错、修复和限制。
