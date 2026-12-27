# PLAN-B 027 字段和复核

## 公开复算

在包含本轮 reports、src、tests 三个目录的干净副本根目录执行 `python -B src/027/public.py`。Python 3.11 以上即可。入口核查 [manifest.json](manifest.json) 的 SHA-256、[protocol.json](protocol.json) 冻结对象及 [inputs.json](inputs.json) 的文件数量和总行数，重跑不需要分词器的 45 项合成检查。从 [summary.csv](summary.csv) 重算差值、标准误、区间、上限和剩余比例，核对 [diagnostics.csv](diagnostics.csv) 的主臂及格式得分恒等式，依赖 [checks.json](checks.json) 的执行状态和表中两个方向诊断核 [decision.csv](decision.csv) 的首项。公开复算不验证原片、分词、个案、逐题权重和方向诊断的生成过程。

## 主表和判定

- 每题固定教师首选正例。原负池 A 按物理行计，C 去掉原生长度 3,072 或高度重复的负例。原回答独立编码至少 256 token 且尾部 249 个重叠八元组的不同值不超过 124 个才算高度重复。教师分用任务所列首个非空值，有限性另验。分降序，同分按片号、行号升序。C 为空，两臂均取 A 首选。C 仅一行也计入 N。
- TC 和 UC 分别为这两臂的事件题数与期望题数。Y 要求完整解码回答有框，截后一个完整框也不剩。每题 d 等于 TC 的 Y 减去 UC 的期望 Y。sum_d、sum_d2 为逐题值之和及平方和。delta 为 100 × sum_d / N。se 为 100 × sqrt((sum_d2 − sum_d²/N)/(N × (N−1)))。low、high 为 delta 加减 1.96 倍 se。单位均为百分点。整数和有理数计算后用可往返浮点写表，精确分数留本机。
- M 为 C 同时有两种 Y 的题数，K 为其中首选 Y=1 的题数。sum_limit 为逐题最大 Y 与均匀期望之差的和，空池记零。upper 为其乘 100 再除 N。它是事后空间。L0 为非空 C 的首选事件数，R0 为其中可用完整放得下且有框的回答替换的题数。J0=L0−R0。residual_pct 为 100 × J0/N。
- match 把 C 或回退负例中出现提示前缀不匹配的题差值置零。boxed 只在 C 内完整回答有框的子池中重排，空池差值为零。二者分母均为 N。N1024、delta1024 是短窗排除题面已占满窗口后保留的题数与排序差。
- 判定表列出各条件是否通过。execution_ok 对应执行核验，space 和 effect 分别要求上限和实测至少 2 个百分点。lower_positive、match_positive、boxed_positive 分别要求严格大于零。remaining 要求剩余至少 1%。first 是按顺序触发的第一个条款编号。后列仅供核对。

## 诊断长表

group、arm、metric 联合定位 value。questions 为等权题数或期望题数，除以 N 得比例。rows 为物理行数。pct 和 pp 分别为百分数和百分点。NA 为不适用或限制披露，不可读成零。

- markers 中 TA、UA、TC、UC 的首字母指定教师或池内均匀，末字母指定负池。positive 为固定正例。O、B、V 依次是原文、联合切回完整回答和截后回答至少有一个完整非空框。no_O、no_V 为补事件。loss_OB、gain_OB 是有转无和无转有。last 为完整段最后一个框按位置丢失，only_last 为其中仍有其他框，不要求仅丢一个。Y=B−V。existing 为原文结尾已有 EOS，both_end 表示该回答 R 末尾有 EOS。eos_only 指只少末 EOS。mismatch 为提示前缀不同，changed 是去除一枚末 EOS 后解码文本与原文不同，partial 表示截后解码未构成完整解码的字符前缀。
- parsed_present 为字段存在，parsed 为非空值，match 指非空值转成字符串后与原文最后框内容去两端空白后相同。此处 match 与主表方向诊断含义不同。cap、repeat 为触顶和高重复，cap_with_box 为触顶且 B=1，short_no_O 为独立编码不足 256 且 O=0。cell0 到 cell3 按 2 × cap + repeat 编号，Y0 到 Y3 是相应格内事件对总数的贡献。
- identical 为截后两侧回答 token 序列相同，用长度受窗口限制的 token 序列摘要比较。before 和 after 分别指 B、V 阶段。coverage 为仅一侧有框的题数，right 为其中猜中正例的题数。format 中 conditional 是覆盖题中猜中百分比，guess 把平局按半分计入全体。paired 为同池教师减均匀，format_gain 为两臂的截后减截前之差。
- pools 中 A、C、boxed 是负例行数，empty、single、empty_B 是 C 空、C 单行和有框子池空的题数。zeroed 为 match 置零题数。third 为只看 C 前三即可替换的题数。overflow、overflow_q 为 L0 范围内截后仍有框但整条放不下的备选行数和涉及题数。
- switch 仅在真实换行的 R0 题上汇总。rankA、rankC 为池内从一开始的名次，score 为教师平均对数概率，visible 为实际可见回答 token 数，R 为完整切回长度，native 为原生长度。from、to 和 change 分别指换前、换后和后减前。分位数取经验累计比例首次达到给定比例的值。无换行时不估计分布。受限分位或小格仅本机保留。

[清单](manifest.json) 不含自身、导航及对话。原文、题键、逐题分数、候选序号、行级标记区间与定位记录不公开。
