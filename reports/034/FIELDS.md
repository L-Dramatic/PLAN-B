# 034　复算办法与字段

保留本轮 reports、src、tests 的仓库相对路径和原字节，在干净副本根目录执行 `python -B src/034/public.py`。仅需 Python 3.11+ 标准库。脚本核 [文件清单](manifest.json) 及最终 [协议](protocol.json) 摘要，重建 SHA-256 选择集合及互补关系、两头逐重复计数、22 个配对比较、两种区间、旧交叉表边际、警报和首触发项，执行无真实数据的合成测试。清单排除自身及会更新的导航。初版与中间协议记录当时的代码摘要，早期版本的私有证据留在本机。

## 统计重建

- 头 B 为主，T 为敏感性。D 为 512 题各两向，U 为 1,024 题各一向。A 为原标量。DU、DA、UA 分别按字母顺序前减后。模型名用两位重复号、半份、分配和头标识。独立名称 A、B、T 表示旧参照。生成随机位的 b 不补零。
- K 为直接标准，S 为用户情境，x 要 a 胜，y 要 b 胜。单向正确、平、错计 1、1/2、0。双对指两方向均严格正确，H 指四向严格正确。mean 为四向信用均分。IF 为每道旧指令题边信用的题内均值。新题 n=1,024，IF n=160，R=16。
- [moments](moments.csv) 每项 left_total、right_total 是 32 个独立判断头在全部题上相应指标的和，left_mean、right_mean 再除以 32n。相对 A 时各半份使用同一 A。各半份先独立硬判，按两半平均题差 d，再按重复平均为 q，按题平均为 r。Q_sum、Q_sq 为 Σq、Σq²，R_sum、R_sq 为 Σr、Σr²。各精确值用整数或分数字符串。delta 等于 100Σq/n，也等于 100Σr/R，单位为百分点。
- 按各层大小 m 和对应和 s、平方和 v，SE = 100√[(v−s²/m)/(m(m−1))]。Q 和 R 前缀的 se、lo、hi 分别是标准误和描述端点。Q 乘 1.96，R 即 Rng 乘 2.132。后缀 zero 指零方差退化，不证明等效。positive、zero、negative 为重复差的符号计数。minimum、median、maximum 为逐重复差的百分点统计。
- [summary](summary.csv) 便于浏览。[differences](differences.csv) 给每个 b 的精确 r 和百分点 pp。[frequency](frequency.csv) 给 S 的 32q 从 −32 到 32 的全体匿名频数，可重建 Q 两个矩。其余指标的 Q 平方和以公开矩为起点。[decision](decision.csv) 中 T、H、mean、IF_DU、IF_DA 是第 4 条对应差值，alarm 为点判警报。IF_risk 覆盖两头三种对比的所有 IF 下端。trigger 顺序见 [原件](TASK.md)。

## 数据与核验

| 表 | 单位及字段 |
|---|---|
| [allocation](allocation.csv) | 64 个训练子集，B/T 共用。shared 是同半份两种分配的交集行数，coverage 是互补并集行数。tokens 为比较内两候选历史输入长度总和，other_half 为互补总量，half_gap 为本半减另半，DU_gap 为同半 D 减 U |
| [fit](fit.csv) | 128 次有效拟合。norm 是权重二范数，objective 含正则，gradient 是梯度无穷范数，independent 为独立自动微分，gradient_discrepancy 为两梯度差的无穷范数。step 是最后接受的步长，seconds 为优化及曲线记录耗时，weight_sha 是文件摘要 |
| [gradient](gradient.csv) | 每头每半份的初始梯度相对全池的平方距离 squared 和符号和式 check。complement_error 为互补偏差相加的无穷范数。V_D、V_U 为理论期望，ratio 为前者除以后者。smaller、equal、larger 按组比较 D 与 U，理论项按头重复列示 |
| [counts](counts.csv) 与 [repeat](repeat.csv) | 各模型的方向 ok、tie 次数。K/S 的 both、a、b、reverse、tie 互斥，对应双对、两次选 a、两次选 b、双反、至少一平。repeat 中无前缀的 both、D_only、U_only、neither 是 D 与 U 在 S 上的双对交叉，D/U 前缀给两侧完整计数 |
| [guard](guard.csv) | 先边后题的 IF 精确均值。correct、ties 是边数，不能用边总体准确率替代题均值 |
| [blind](blind.csv) 与 [gaps](gaps.csv) | 按头与输入集报告单分、分差的数量和双路最大绝对误差。position 为匿名分矩阵中的模型行。near 为分差绝对值不大于百万分之一的次数，不改变硬判 |
| [old_flow](old_flow.csv) 与 [old_joint](old_joint.csv) | 033 的 A 到历史 P/B/T/Y，both、K、S、none 对应两者都过、仅 K、仅 S、都未过。joint 是历史三头 S 双对布尔值的八格频数 |
| [diagnostics](diagnostics.csv) | 旧 A 四类及总体上半量 B 的 S、H 比率与 D−U 点差，enter、leave 为每半份平均进入和离开仅 K 的题数 |
| [checks](checks.json)、[failures](failures.csv)、[resources](resources.json) | 来源、锁序、误差峰值、中断与修复、进程资源。正常计量的工作集及 CPU 不包含异常退出进程的终止读数。总墙钟与脚本内部计时分列 |

公开表不能单独复原真实缓存、题键、子集和具体样本的关联、拟合过程、逐候选分数或题内配对。小格只给不带样本标识的计数。标准库核验不执行真实训练、盲评分或主干重放。完整逐题逐边资料、异常现场和权重均仅保存在本机。
