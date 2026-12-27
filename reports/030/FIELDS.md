# 030｜数据字典与复算

## 公开复算

在含清单对应文件的干净仓库根目录，用 Python 3.11 以上标准库执行 `python -B src/030/public.py`，保留断言。核对清单 SHA-256 和冻结快照，运行虚构测试，读取三个汇总表和执行核验状态。无需网络、模型或上游数据。清单以仓库相对路径为键，不包含清单本身，导航和对话另由 Git 核验。

复算覆盖五项整题配对的题均差、正负分解、标准误和区间，复核主门槛、最强简单对照、措辞方向、首项及 C 和 M 的调用与 token 加法。执行状态取自 checks.json。只有本地封存材料能核实样本、真实模板与 logit、逐题差、偏好方向、细分层来源、设备及耗时。公开程序不启动私有流水线。

## 表格约定

UTF-8 CSV，首行列名。精确整数和有理数以整数或分子/分母保存，可用 `fractions.Fraction` 读入。开方、计时和数值误差为浮点。NA 表示无定义或因隐私不披露。除列明的百分点外，信用与比率取 0 到 1。计时以秒为单位，存储以字节为单位。

- A、G、V、E 分别为原请求、通用请求、另一通用措辞、追加遵守要求的标量分。C=A−G，Cp 即 C′=A−V，M=(A+E)/2。每条有向边以偏好端减另一端，正、零、负分别得 1、1/2、0。只在同题内比较。
- **summary.csv** 每行以 left 减 right。N 为题数，left_sum、right_sum 为左右题信用总和。每题对其唯一边取均值，差为 d。sum_d、sum_d2 为 Σd、Σd²，up、down、flat 为正、负、零题数。gain、loss 是正部、负部绝对量之和，U、H 是各自乘 100/N。delta 为 U−H。se 为 100√((Σd²−(Σd)²/N)/(N(N−1)))，low、high 为 delta ± 1.96se。check_error 为两路题均差和配对标准误偏差绝对值之最大值，以上缩放量均为百分点。
- **decision.csv** execution_ok 为执行通过，U_pass、delta_pass 为各自至少 2 个百分点，low_pass 为下端严格为正。best 是 G、E、M 中最高臂（并列以竖线连接），best_sum 为其题信用和。lead 要求 C 严格超过它。Cp_delta 为 C′ 对 A 的百分点差，wording_pass 要求其为正。first 按任务第 7 节顺序取首项，后置检查只作同批记录。
- **diagnostics.csv** 以 group、arm、metric 定位 value。all 给唯一边数。arm 下的 mean 为题均信用，ties、tie_rate、near 为全体边上精确并列数、并列率和绝对边际不大于 1e−5 的边数。near_as_tie 把近零边计半后重新按题平均。strict 为严格胜率的题均值，normalized 为每题 (胜−负)/max(1,√((胜+负)×边数)) 再取均值，可为负。
- transition 以 arm 为 A 原状态，metric 为 C 新状态，loss、tie、win 分别为负、平、胜，值为边数。边数不可代替主分母。concentration 中 loss_HHI 是各失分题损害占总损害比例的平方和。
- labels 按 chosen 和 rejected 的逐约束向量不同位置数分 one、multiple。length 按偏好侧回答独立分词长度分 longer、same、shorter，不加特殊符号。questions 和 edges 为层内题、边数，策略列为仅取层内边求每题均值再对有边题求均值。同题可进入多个层。
- cost 给 calls、tokens、seconds，按策略需要的视图相加。每次从构造设备张量到取出单个 logit 并同步，计时不含加载、分词、日志和逆序复核。派生策略共享原视图，不可将各策略费用相加作为实际总量。

## 版本与证据

[TASK.md](TASK.md) 是原始任务字节。[protocol.json](protocol.json) 给冻结时刻、实现摘要、种子、四视图、设备及预算。[inputs.json](inputs.json) 中 requests 的 bytes 含跳转响应体，size 是最终文件大小，http 为状态码序列。模型配置和代码采用本地固定版本。[checks.json](checks.json) 给隔离顺序和数值核验，[resources.json](resources.json) 给消耗和计量边界。私有执行入口含本次单调时钟起点、Windows 资源检查和独占写入保护，不能当作自动重跑命令。
