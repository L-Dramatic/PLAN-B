# PLAN-B 039　字段与复算

项目根运行 `python -B src/039/public.py`。仅需本轮 reports、src 和 tests 三个目录以及 Python 标准库。manifest.json 绑定三个目录内自身以外的交付文件，protocol.json 的 frozen 绑定任务、输入摘要、源码和测试。checks.json 与 resources.json 记录原始锁、阶段时间、执行统计及已核验事实。复算从频数重新计算再对账 decision.csv，不打开私有材料。无法仅凭公开表核验原字符串、词集、字段和分数联结、逐题旧头状态或生成机制。

## 口径

每题两向 x、y，各向分差为第一个候选减第二个候选的 Dice 相似度。先 NFKC 再 casefold，取连续字母数字集合。双方减去同一掩码后，以交集大小的两倍除以两集合大小之和，空集得零。主项 A 在情境和原回答两边去题面词，A0 不去。K 的候选为两条标准，两边去题面词。K0 进一步去两答词的并集。x 应选候选 0，y 应选 1。fold 0–3 各 256，all 为 1,024。共同的同题配对只计一次。

- summary.csv、repeat.csv 分别给全量与各折。positive、equal、negative 依次为两向分差之差的正、零、负数，net 为正减负。win、reverse、plus、minus、tie 五态互斥，依次是双对、双反、两向分差皆正、皆负、至少一向平局。x_correct、y_correct 为各向严格正确，平局无信用。pos_not_win 与 neg_not_reverse 为相应方向未形成严格翻转的题数。pct 表示百分率。
- empty_s 与 empty_v 分别为至少一条清理后情境或候选为空。zero4 为四格分数全零，zero_g 为两分差全零，equal_nonzero 为两分差相等且非零。前两类可与其他项重合，zero4 包含在 zero_g 内，后两类合计为 equal。空集和四格全零由构造与打分汇总，公开表可核折间加总，不可从分差符号唯一推断原始重合。
- states.csv 按条件和折列 x、y 分差符号与方向 z 的 27 格含零频数。paired.csv 的 left、right 为 pair 两侧的方向，A−A0、K−K0 和 A−K 每折各 9 格。A−K 表按 A 行 K 列给出，交换轴可读 K 对 A。
- moments.csv 的 z 为方向，w 为双对减双反，z-w 为未产生翻转部分，delta_z 为同题两条件的方向差。n 为题数，total 为和 s，squares 为平方和 q，D 为 100s/n，SE 为 100√[(q−s²/n)/(n(n−1))]，lo、hi 为 D±1.96SE。constant 标记零方差，NA 表示不适用。decision.csv 的 first 为首项，item1–4 和其余标志为 1 真 0 假。只用 A 的 z 全量和逐折决定方向筛查。

## 事后联结

- bridge.csv 为 K 检索五态和 B 标准五态的逐折 25 格，C 为该格贡献。slots.csv 逐折列两向检索分差符号与 B 五态的 45 格。+1、−1、0 分别代表选 0、选 1、无选择。B 没有标准平局，五态可恢复任一已选槽位的回答方向。retrieval.csv 的 x、y 是接入 B 后分别正确的次数，R 为检索双对，C 为最终双对，aligned、reversed 分别为两段均双对、两段均双反的贡献。
- diagnostics.csv 分历史四组或长度两组列 A、K 计数。组内 C 是相同一份桥接计数，不能跨条件相加。1a、1b 为旧 B/M/X 情境均败且标准均过，按 P/J/L 情境全败或至少一个成功分开。2 为其他旧三头情境均败，3 为至少一个旧头情境通过。near 的独立回答长度绝对差乘十不超过较长者，other 为其余。groups.csv 按组给 P/J/L 的情境双对位，pattern 是三位字符串，保留前导零。
- orders.csv 在 A 的三个 z 档内分别给 B、J、L 的情境双对 P、次序正确未双对 O、其余 U。transitions.csv 各档列 L 到 J 的九格。O 只反映相对次序。所有历史分层仅为已见题内描述，无单题标识、词汇、原始分数或事后选样。
