# 031｜复算说明和字段

## 公开入口

在本轮仓库根目录运行 `python -B src/031/public.py`，保留断言。仅需 Python 3.11 以上标准库，复算入口不依赖私有目录、设备、上轮文件或机器时钟。可仅保留本轮清单中的文件和清单，维持相对目录。单跑虚构测试用 `python -B tests/031/synthetic.py`。

先核 [manifest.json](manifest.json) 内仓库相对路径的文件 SHA-256 和冻结子集，再跑合成测试。公开表支持自六格重建净差和选短变化，自三个方向的矩重建任意方向和的题均值、SE 与区间，核对各策略汇总、比较、同题算术和判读。无法从中恢复题内配对、原长度、留一斜率、重新分配结果或独立确认缓存来源。缓存通过状态由 [checks.json](checks.json) 给出。

任务及版本在 [TASK.md](TASK.md)、[protocol.json](protocol.json)。031 读入的 030 私有文件只限于协议列出的三份资料及其锁和协议锁。旧轮 public_inputs 是对公开文件的摘要记录，未启动旧代码。私有运行使用原始任务计时起点和独占写入，顺序为 `python -B src/031/run.py freeze`、`python -B src/031/run.py blind`、`python -B src/031/run.py score`。需本轮私有工作目录、起点和受限进程，运行完毕不可覆盖。

## 共同约定

UTF-8 CSV 首行为字段名。有理数为整数或分子/分母，可用 Python 的 fractions.Fraction 解析。信用取 0、1/2、1，对应官方偏好侧得分低、相同、高。原始准确度取 0 到 1，百分点量等于信用差乘 100。只有 SE、区间和显示舍入使用浮点。每题先平均该题的唯一有向偏好边，再等权平均题。原顺序 i、打乱位置 j 由 order[j]=i 连接。长度取原回答单独编码数。视图 A、G 使用原始奖励和通用奖励，C=A−G。D、B 定义见[报告](REPORT.md)。

### [moves.csv](moves.csv)

- direction 的 S、L、T 分别表示 C 相对 A 改选更短、更长、同长。correct、damage 是改对和改错边数，correct_pp、damage_pp 是各自的正量，net_pp 为前者减后者。
- 题 q 有 m 条边，每条对所在格贡献 100/(160m) 个百分点。三个净量相加还原主差。S 的两项正量之和减 L 两项正量之和还原选短率变化。同长按半选短，改判时该比率不变。未改判总数见 decision.csv。

### [moments.csv](moments.csv)

每个方向 j 的题列为 Xⱼ=100×(该方向改对数−改错数)/m，没有该方向记零。x、y 为方向，N=160，sum_x、sum_y 是列和，sum_xy 为乘积和。对角即平方和。合并方向时，每一列和只取一次，平方和为所选对角之和加两倍非对角之和。设合并列和为 s、平方和为 t，则均值 s/N、SE=√((t−s²/N)/(N(N−1))) 均已是百分点。区间取均值 ±1.96SE。

### [summary.csv](summary.csv)

- left 减 right，N=160。left_sum、right_sum 是题均信用之和。sum_d、sum_d2 为题内信用差及平方的和，up、down、flat 是净升、净降、持平题数。
- delta 为 100×sum_d/N。se 取上式 s=100×sum_d、t=10000×sum_d2，low、high 为区间端点。含 B 的行三项均 NA，因各题使用重叠的留一校准样本。
- nXY 是从右侧策略状态 X 到左侧状态 Y 的原始边数，0、1、2 依次代表错、平、对。九格之和为 1,777。各策略题均准确度与边并列数另见 checks.json 的 arms。G 仅用于复原核查。

### [matched.csv](matched.csv)

N 为同时有偏好侧较短、偏好侧较长两类边的题数。同长边不计。arm 为单规则或两字母之差，第一项减第二项，所有列都用比例单位。shorter、longer 分别为短优、长优边的题内均值再跨题平均。equal_accuracy 为两列半和。choose_long 对单规则为 (1−shorter+longer)/2，对差值行为 (longer−shorter)/2。只从这一批题形成描述量。

### [decision.csv](decision.csv) 与核验

previous_first 为 030 首触发项。unchanged 为未改判边数。short_shift_pp 是选短变化，LT_pp 是转长和同长净贡献之和。LT_positive、CD_positive、CB_positive 各自表示是否严格大于零。CD_contains_zero 含区间端点为零，matched_CD_same_sign、matched_CB_same_sign 比较同题两层等权差与全体题差的符号。真为 1，假为 0。stop 为本次最后轮号。没有新增通过门槛。

checks.json 的 times 为北京时间，stages 为阶段内计量快照。elapsed_s 为从任务开始的累计秒，CPU_s 为相应进程至快照的 CPU 秒，peak_WS、peak_commit 和 bytes 分别为进程工作集峰值、提交内存峰值与当时本轮目录文件字节。预算见 protocol.json。私有原始资料及逐次证据不列入公开清单。
