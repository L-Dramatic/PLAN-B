# PLAN-B 037　公开复算与字段

从仓库根目录运行 `python -B src/037/public.py`，只需标准库和本轮 reports、src、tests 三个目录。核对 manifest.json 的文件清单和 protocol.json 中 frozen 对象，运行无私有输入的合成测试，再从汇总频数重建判读。manifest.json 不包含自身和滚动更新的根导航。公开复算不读取真实缓存，无法重验上游逐候选值、隔离、拟合过程或单题反例。

## 统一口径

- B 为旧 native-S 普通残差头，M 为同题两向加权，X 为全体跨题加权，R 为旧 native-K，A 为未调整的原始标量。arm 表示头，pair 左字母减右字母。K、S 分别表示明示标准和用户情境，H 表示四向全对，IF 表示旧指令。path 的 g 为逐候选比分，direct 为特征差复核，两者不可重复计样本。
- fold 为 0–3 或 all。other 仅合计除折 2 外三折。开发题每折 256、全体 1,024。IF 各折重复检查同一批 160 组，先在组内平均边信用，再在每组取四折均值，最后等权平均 160 组。A 每组只取一次。IF 折间不独立。
- CSV 为 UTF-8，精确量用整数或分数字符串。率和信用在 0 到 1，差与区间按百分点，components.csv 为分差本身的单位。NA 为不适用。无单题标识、逐项哈希、精确单题长度、偏好边或参数。小格只保留预定匿名计数，不给可联结到原样本的编号。

## 结果与复算顺序

1. s8.csv 以 B_S、M_S、X_S 的严格通过位列出各折 8 格，joint.csv 以 B_K、B_S、M_K、M_S、X_K、X_S 列 64 格，rk.csv 以 R_K、M_K 列 4 格，均含零频。按 n 加权。H 等于同一头 K 与 S 位的乘积。cross.csv 为各对照下 K 与 S 的题级差 −1、0、1 交叉。
2. summary.csv 和 repeat.csv 分别为合并与逐折结果。K、S、H 为通过数，x、y 后缀为单方向正确数，credit 为平局计半的信用和，mean 为逐题四项平均信用之和，rate 后缀为对应总量除以 n。both、a、b、reverse、tie 是双对、恒 a、恒 b、双反、至少一平局的互斥频数，优先记平局。IF 给精确题均。
3. paired.csv 包含双方和 left、right，题级上升 up、下降 down、持平 same，二元指标另列双方同过 both、同败 neither。moments.csv 保留同一对照的矩和区间。total=s=Σz，squares=q=Σz²，pp=100s/n，se=100√[(q−s²/n)/(n(n−1))]，lo、hi 为 pp±1.96se。仅全体 S 的 MB、MX 给 lo_star、hi_star 即 pp±2.2414se。constant 标出零方差，不能据此认定等效。
4. guard.csv 给每头和折的组数 n、边数 edges、严格正确边数 correct、平局数 ties 与题均 mean。四折平均行不合并边。IF 差区间从 paired 的精确题级矩复算，不能从边总数推得。
5. decision.csv 取 dB、dX 的较小值 D。wins 为严格正折数。nonpos、small、lower、few 分别标出差非正、幅度不足、Q* 下端非正、正折不足。alarm 表示有点估计低于 −2，risk 表示有 Q 下端低于 −2。分项以前缀 pair_metric 区分。trigger 取任务第 7 节首项。程序用有理数平方比较复核临界条件。
6. transitions.csv 的两字母按参照到 M 排列，P 为严格双对，O 为未双对但 x 分差大于 y 分差，U 为其余。up、down、net 指双对获救、丢失、净变化。x_up 等为单方向严格正确的变化。按参照的有符号间隔分弱侧和强侧，tied 单列并列题，weak_up、strong_down 分别数弱侧改对和强侧受损，together 为两者交集。
7. components.csv 在情境 S 上以 t=(gx−gy)/2、absC=|gx+gy|/2、weak=min(gx,−gy) 为单位，给双方均值及题差均值、和、平方和。diagnostics.csv 给旧 shared 交集 T、rest 及长度 near、other 的 B/M/X 通过数和两主比较的配对统计，两套分组各自加总回 1,024。

## 过程证据

folds.csv 按旧路由同时核验 K 和 S 的候选规模、方向、历史 token、跨折交集和拆分摘要。只有 S 用于训练。fit.csv 每头一行，rows 为监督行数，pairs 为损失项数，r、k 为尺度，reg 为正则系数。保留初末目标、梯度无穷范数、范数、更新数、线性残差、独立复算及摘要。blind.csv 为匿名候选数、最大绝对误差和耗时。gaps.csv 为新分差数、误差和百万分之一内数量。资源时间用秒，空间用字节。详见[报告](REPORT.md)。
