# PLAN-B 021 · 字段与独立复算

在仓库根目录使用 `python -B src/021/rebuild.py`，保留断言。只需标准库与 NumPy，复算环境为 Python 3.14.0、NumPy 2.3.5。程序独立计算，不导入主汇总模块。核查 [CSV 清单](manifest.json)，从资格和哈希重建样本，从匿名比较差重建一致率、基线、删格、敏感性、损失、分层重采样及首条命中判据。仅凭公开数据不能验证题面、原始槽位、通过标志、原始分数、模型执行或词元级误差。

## 支持与比较

CSV 为 UTF-8，精确值用整数或既约分数，NA 表示未测或不适用。时间格顺序为 E1L1、E1L2、E2L1、E2L2，早窗和晚窗各按 32 步一分为二。qid 是沿用 019 的匿名串。

- [flow.csv](flow.csv) 依次给出母集 parent、不再符合三方近长的 lost、合格 eligible、入选 selected 和合格未取 held。[eligibility.csv](eligibility.csv) 覆盖母集。rank 为格内入选次序，从 1 开始，未入选记 0。按 SHA256(UTF8("PLAN-B-021-v1|"+qid)) 升序，碰撞按 qid。
- [repeat.csv](repeat.csv) 一题一行。W 为同后期组先槽 u 到后槽 v，X1 为早答 e 到 u，X2 为 e 到 v。各边所有符号均以选后者为 +1，前者为 −1，平票为 0。R 是逐 token 量化教师的均值比较，N 是教师去末 EOS，S 选短。d、dn 是学生含末 EOS、去末 EOS 后的均分整数差（后减前，微 nat/token）。W 加 X1 必须等于 X2。ratio 为绝对长度差除以较短回答长度。gap 为教师绝对分差四舍六入五成双至微 nat/token，仅作描述。flip 计未量化与主动作不同，reverse 仅计严格反向。
- [audit.csv](audit.csv) 以每格首题独立复验的两条回答替换相应数值，另一条不变。mode 为 d 或 dn，cut 为死区，delta 为替换后减原边差，changed 标记偏好分类变化。正式结果始终用原封盘值。

## 汇总

[summary.csv](summary.csv) 的 all、四格及 omit_ 各删一格均独立选最强整体基线。题等权，X 两边各半，W 一边。学生差超过死区才记方向。选中同向得 1，反向得 0，任一方平票得 1/2。一致率、明确率、选晚率均为百分数，差量为百分点。

- W_、X_ 后接规则。R 为教师，S、G 选短、选长，U 均匀，E、L 固定早晚。first、last 只在 W 作槽序审查。B_ 为最强简单对照，best_ 列并列者，G_ 为 R 减 B。clear_ 为学生明确率，common_ 是只比较 S、G、U 时的增量。D 为 W_R 减 X_R，delta_G 是 G_W 减 G_X，delta_common 是两侧 common_ 之差。
- [diagnostics.csv](diagnostics.csv) 的 jointij 为教师、学生方向联合边数，i、j 的 0/1/2 分别代表前者、平票、后者。teacher_second、student_second 为半权选择后者率。teacher_ties、student_ties、tie_ 是边数。loss_ 为按整数差且无死区计算的平均损失（nat/token）。X 的 changed、better、worse 分别为相对 L 改动、严格改善、严格下降的边数。plus、minus 是逐边一致分正负差量的题均百分点，net 为净差，bound 为 R 半权选早率。
- [sensitivity.csv](sensitivity.csv) 中 zero、noEOS、wide 分别单独改为零死区、师生都删末 EOS、死区 10000。tight 仅留最长不超过最短 1.05 倍的题。[spreads.csv](spreads.csv) 为长度比差与教师绝对分差的算术均值、最近秩四分位数，W 用 N 个值，X 用 2N 个值。
- [bootstrap.csv](bootstrap.csv) 按升序保留 10,000 个整题分层重采样和 sum4，单题贡献为四倍一致分之差。第 250、9750 个值乘 100/(16K) 给出区间。[decision.csv](decision.csv) 中 stage 为任务书第 7 节首个命中编号，low、high 为区间端点。其余列 1 表示通过相应筛查要求，limited_X 指 G_X≤3，room 指 B_X<80。deleted 检查删格 D，stable 检查三项敏感性 D，stable_W 检查删格 G_W。
- [examples.csv](examples.csv) 按 D 最低与最高各取 5 题，同分按匿名键升序。better、worse 为两条跨期边相对 L 的严格改善与下降次数。
