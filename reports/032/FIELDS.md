# 032｜字段与复算

在干净仓库根目录用 Python 3.11 以上标准库运行 `python -B src/032/public.py`。只需 [清单](manifest.json) 和其中列出的文件，保留原相对目录。该命令复核文件 SHA-256 与冻结子集，另跑 `python -B tests/032/synthetic.py`，从同题转移核对边际，按交换组频数复算五项差值和区间，再重建全部门槛。无需网络、设备、本机起始时钟或其他轮次。执行和输入合规状态取自 [checks.json](checks.json)。

公开表是 UTF-8 CSV。整数、分数用 `fractions.Fraction` 可精确读入。除 delta、robust_delta、se、low、high 为百分点外，率为 0 至 1。NA 表示无定义或按披露规则抑制。标准误、区间和计时为浮点。金额为人民币元，存储与下载按字节计，GiB 与 MiB 按二进制换算。

## 定义与分母

R 用接收题的原上下文，P 用同组另一题的上下文，对应槽位成套交换。每题保留该题的 prompt、回答 a 和回答 b。K 为直接标准，S 为情境。Kx、Ky、Sx、Sy 各算 a 减 b，y 槽同样不取反。x 期望为正，y 期望为负。P 的方向沿用接收题槽位，只检查数值结构，不赋予新金标。

对四个分差取 L 为两个 y 的最大值，U 为两个 x 的最小值。共同平移可行当且仅当 L<U。H 表示 L<0<U，W 为其余 L<U，X 为 L≥U 但 K、S 内部都满足 x 分差严格大于 y 分差，F 为其余情况。J=H+W 仅作知晓目标后的逐回答对上限。模型实际四向全对用 R 的 H 衡量。

## 公开表

- [states.csv](states.csv) 的 condition 为 R 或 P，N=1,024。H、W、X、F、J 为题数。robust_W 为 W 中四个分差各自独立乘 [1/2,2] 内任意正系数后仍保证 L<U 的题数。within_W 除以该条件 W，robust_all 除以 N。near 为四个分差、U−L、两个表达内部 x 与 y 的分差之差这七项中任一绝对值不超过 1e−5 的题数，未用于改判。
- [transition.csv](transition.csv) 行为 R，四个数据列为 P。每格给同一接收题在两条件下的状态联合计数。
- [summary.csv](summary.csv) 每行 metric 对应 W、J、H、X 或 F。每题用 R 指示量减 P 指示量，交换组内两题平均为 v。groups 是交换组数 n=512。m2、m1、z、p1、p2 分别计 2v 等于 −2、−1、0、1、2 的组数。sum_v、sum_v2 分别为 s=Σv 和 t=Σv²。delta=100s/n，se=100√((t−s²/n)/(n(n−1)))，low、high 为 delta ±1.96se。W 是唯一主比较。
- [direction.csv](direction.csv) 只用 R，view 为 K 或 S。x、y 是单向平局半分的题均信用，equal 为两向等权平均。strict 为两向严格全对题数，reverse 为两向严格全错，both_a、both_b 为两向都严格选同一侧，tie_x、tie_y、either_tie 为各槽及至少一槽并列题数。
- [lengths.csv](lengths.csv) 的 shorter、same、longer 依据 a 相对 b 的原回答独立分词长度，close 为 10 倍绝对长度差不超过较长者。N 是接收题数，RH 至 PF 为各条件四状态计数，delta 为本层 W 的 R 减 P 百分点差。close 与前三层有重合，层间也可共享交换组。仅作描述。少于 5 题的层只保留覆盖数。
- [decision.csv](decision.csv) 的 execution_ok 为执行通过。W10、low_positive、J_positive、robust_positive 依次表示主差至少 10 点、主区间下端严格正、J 差严格正、稳健 W 全题比例差严格正。robust_delta 为最后一项的百分点量。reverse_both、reverse_any 给 R 下 K 与 S 都完全反选和至少一类完全反选的题数。first 按任务第 6 节依次锁定。1 为执行受阻，2 为停止主张，3 为方向或尺度支撑不足，4 仅供进一步复核。

## 私有证据

协议中的 wrapper 是展示字段。JSON 解码后，前缀末尾为实际 LF，context 后的分隔符用字面量 `\n` 表示 LF。核对时先在展示模板上将该记号转为换行，再与 [views.py](../../src/032/views.py) 的 wrap 对照。不要在样本正文中作此替换。冻结源码和独立构造均直接使用任务要求的实际 LF，运行时不读取此展示字段生成输入。该记法差异不影响评分，原冻结文件保持不变。

[输入清单](inputs.json) 仅列固定来源和校验信息。[冻结协议](protocol.json) 列任务、代码、测试、环境、设计和预算。[资源](resources.json) 记录前向及各阶段开销。阶段 wall 为受计量函数秒数，cpu 为该进程至记录时 CPU 秒，peak 为该进程工作集峰值，elapsed 自任务开始累计。失败阶段仍保留。

本地组键由配组位置与题面摘要产生，题键由组键与题内位置产生。每题保留打乱序号到规范槽位的映射和逆映射、原字段与输入摘要、回答和上下文长度、R/P 完整输入 token 总数及差。逐序列保留匿名 ID、末位置、无损 logit、状态与耗时。逐题保留两路分差、极值、状态、近界与反选证据。逐组保留五个 2v。以上私有记录、原始文件与可联结键均不入仓。公开复算不能验证上游原文、参考偏好、选样过程、具体输入或模型输出。
