# 036　公开字段和复算

在仓库根运行 `python -B src/036/public.py`。只需 Python 标准库及 036 的 reports、src、tests 三个目录。manifest.json 绑定本轮三个目录中除自身以外的文件字节，protocol.json 的 frozen 绑定任务、输入、实现和测试。inputs.json 给出两个获准数据文件的整体摘要、字节数和来源锁。公开复算从汇总数字重建判读，不需要私有文件，也无法校验私有逐题关系。

## 计数与分母

CSV 为 UTF-8。path 为原 g 或 direct，后者检查同源浮点差异。scale 为 shared 或 native。arm 为 K 训练或 S 训练，material 为 K 或 S 评估。fold 的 0–3 表示原折外评估折，all 为全体，other 为除折 2 以外的三折。所有单项得失用题数，比例为百分数，差与区间为百分点。NA 表示无定义。

- baseline.csv 给出 035 的四格、H 计数、获救、丢失与净变。KK、KS、SK、SS 首字母表示训练，次字母表示评估。HK、HS 表示各训练臂的四向全对。K、S 及带 x、y 后缀的列单独出现时为 B_S 减 B_K 的净题数。
- sets.csv 的 U 表示两头 S 都败，J 为四位 1010，V 为两头同为恒 a 或同为恒 b，T 为 J 与 V 的交。wide 是 J 中至少有一个相同 S 方向两头都严格错误的题数。Va、Vb、Ta、Tb 按恒选方向拆分。common、union、exclusive 为两种 T 的交、并、本侧独有。
- summary.csv、repeat.csv 分别为全体和逐折。raw 检查原分差，stress 用四个独立缩放的最不利边界，far 将任一近界题贡献置零，common 仅保留 native 的 B_S 在两尺度共同题上的原始贡献。T 列为当前支持题数，common 模式仅计交集。固定分母 n 为 1,024 或 256。coverage=100T/n。
- plus、minus 分别为真实与反向可行数。inside_zero 是支持集内零贡献数（far 含近界置零），outside 是组外题数。zero_n 为二者之和。net=plus−minus，squares=plus+minus，conditional=100net/T。E=100net/n。moments.csv 保留配对一二阶矩和区间。se=100√[(squares−net²/n)/(n(n−1))]，lo、hi 为 E±1.96se。constant 表示零方差。空层比率为 NA，n≤1 不给区间。
- sensitivity.csv 在各自 T 上列 S 顺序正确、相等、相反及顺序虽对或虽反但分离失败数量。true_edge、reverse_edge、cd、any_slot 分别统计真实和反向的分离边界差、两 S 分差之差、任一原分差绝对值不超过 1e−5 的题数，near 计并集。changed 后缀比较两来源的次序、普通可行分支、压力分支与近界标记。
- heads.csv 以两训练头的真实可行位为双键。outside.csv 为 J 去掉 T 后 B_K、B_S 的情境错误类型交叉。a、b 为恒选，reverse 为双反，tie 为含平局。common_wrong 与 opposite 分别计共同严格错误与相反固定选择。

## 解释性分解

- transitions.csv 为 B_K 行到 B_S 列的 3×3 配对频数，P 为双对、O 为有正确次序但失败、U 为无正确次序。P_O 等列按行后列读。equal_K、equal_S 单列两头 x=y 数量。ordered=O_P−P_O，unordered=U_P−P_U，O 单列为所有正确次序题净变，drift 为 O 状态题净变。gain=ordered+unordered=O−drift。
- cost.csv 以 S_K 和 S_S 两位给出两头各自 S 双对结果，组内 up、down、both、neither、net 均指 K。directions.csv 单列每一方向、双对和 H 的获救、丢失及净变。
- strata.csv 的 length 为近长或其余，relative 为 a 相对 b 的长度，criterion 为标准摘要是否与另三折有重合，side 为 T 内恒选方向，A 为原头双对状态，fold 为折号。仅 side 用 T 内分层，其他先分整池。E 在层内除以该层全部 n，conditional 除以该层 T，contribution 始终除以 1,024。不同分层维度不可累加。layer_changes.csv 列长度层及标准层两臂题数与逐项得失。
- decision.csv 的 e、lo、wins 对应主量、区间下端和正向折数。native 指 common 模式，a、b、close 是各组净数。nonpositive 至 weak_close 依次记录各项不足标志。own 为各来源单独判定，direct_fail 只在 g 行检查 direct 能否独立满足第 5 项全部条件，trigger 的 g 行为最终首项。任一强制检查失败应先阻断。不能以辅助格替代主量。

## 证据

[核验记录](checks.json)列出阶段锁、预期与观察值。[资源](resources.json)的时间用秒，内存与文件大小为字节。[异常](failures.csv)区分失败与范围外未测。私有逐题文件和反例未发布。余下解释见[报告](REPORT.md)。
