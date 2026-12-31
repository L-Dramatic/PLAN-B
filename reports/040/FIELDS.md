# 040 数据字典与复核

在项目根目录执行 `python -B src/040/public.py`。仅需标准库和本轮 reports、src、tests 三个目录。脚本按 manifest.files 校验本轮发布文件，按 protocol.frozen 校验实际冻结对象，运行合成统计测试，再从联合频数、配对表还原主表、区间、Pass 与首项，核对各折及历史分层合计。决策表只用于最后比对。命令不会加载模型或读取私有目录。

## 统计单位

每行的 fold 为 0 至 3 或 all。每折 128 题，全量 512 题。每道题同时给 S 情境、K 明示标准和两种材料的配对差提供一份观察。每份材料内按 (++,+−,−+,−−) 依次展开。第一个符号是 x 段是否在前，第二个符号是第一段是否生效。原始分差统一为 a 减 b。四次都对的严格符号为 (+,−,−,+)。两种顺序的方向均定义为 x 生效的分差减去 y 生效的分差。

| 文件 | 口径 |
| --- | --- |
| [selection.csv](selection.csv) | 每折 256 个候选。eligible 与各拒绝原因互斥，selected 为合格子集。两材料共同筛选，一题只计一次。 |
| [invariance.csv](invariance.csv) | views 为完整单候选输入数。词集合、词多重集、token 多重集、Dice 以题和固定回答为单位。role_swaps 为固定顺序的角色互换数。max_tokens 为该组最大值。 |
| [joint.csv](joint.csv) | 仅列非空联合频数。Z 为严格正序减严格反序。Ze 为压力检查。xy、yx 是两种段落顺序内的方向符号。W 为两者均正，U、V 为四次全对、全反。其余组合频数为零。 |
| [signs.csv](signs.csv) | g1 至 g4 各取 −1、0、1，每组 81 格含空格。可重建各视图严格正确、平局、全选 a 或 b、两种顺序双对与双反、U 和 V。 |
| [paired.csv](paired.csv) | S 与 K 的 Z、U、G 按题交叉计数。Z 可取三值，U 和 G 可取两值。差一律 S 减 K。 |
| [summary.csv](summary.csv) | total、squares 是按题和与平方和。D、SE、low、high 以点为单位。constant 标零方差，lower_positive 按有理数平方比较。G 为 R+ 减 U，unstable 为 W 减 R+。 |
| [repeat.csv](repeat.csv) | Z_pos、Z_neg 是 R+、R−。Z_tie 包含交叠、接触及相等。drop 为压力下剔除数，robust 为 R+ 中最弱正确方向间隔严格大于 2ε 的数。G_rate 与 G_given_pos 以 1 为满值，分母为全量与 R+。 |
| [moments.csv](moments.csv) | c、h、p、t 分别为共同偏向、内容顺序、角色位置与生效交互。m 为最小 x 分差减最大 y 分差。weak 为四个有向间隔的最小值。以整数或精确分数记录和、平方和、均值、平均绝对值与中位数。 |
| [components.csv](components.csv) | 六个带符号项的严格最大者，nt、nh、np 表示各自取负。tie 为最大值并列。 |
| [decision.csv](decision.csv) | KZ、KZe、SZ、SZe 依次为四个 Pass 标志，G52 独立判断 S 的 G 是否至少 52。首项按任务第 7 节取，强制核验另见 checks。 |
| [history.csv](history.csv) | 同 512 题的 033 原始单段 F 双对标志 both、新 Z 和 U 的交叉计数。 |
| [diagnostics.csv](diagnostics.csv) | total 为全部入选题。pos、tie、neg 分别按 039 词面 A 的方向分组。reverse、rest 按 A 严格双反与其余另分一次。old 前缀为单段 F，其余为 040。两个分层不能相加。 |

## 本机证据范围

- [任务](TASK.md)与[冻结协议](protocol.json)指定加载、筛选、预算及停止条件。[输入](inputs.json)只列授权文件级摘要与版本。[核验](checks.json)、[资源](resources.json)及[异常](failures.csv)保留执行信息。
- 运行入口为 `python -B src/040/control.py`，阶段依次为 `pins test bench freeze build select40 formal main history release`。阶段只写一次，已封存流程不得重复执行。解释器和线程约束见源码及协议。控制进程设置的环境需配合父进程的四核掩码、PYTHONHASHSEED=40040、数值库及 Arrow 单线程、Transformers 与 Hub 离线、禁遥测、禁 tokenizer 并发和 CUBLAS_WORKSPACE_CONFIG=:4096:8。
- 本机按原始训练文件和规范键逐字段核签，保存筛选、路由、预测、逆序核验、末向量、两路精确统计、历史连接、反例索引、阶段访问与失败证据。反例按材料及非空 (Z,U,W) 取匿名键字节序前五个以内。公开材料不含逐题数据，不能独立检查原文、抽样身份、token 位置、模型调用、逐题间隔、压力分类、精确中位数或历史映射。
- 受限汇总只供本轮复核。所有频数均按预设维度汇总，无键、无对应题号、无单例预测。两路统计共享同一批前向。没有拟合、选择或应用逐题平移量。
