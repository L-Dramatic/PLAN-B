# 035 公开字段与复算

在干净仓库根目录执行 `python -B src/035/public.py`。只需要标准库以及 035 的 reports、src、tests 三个目录。manifest.json 列出自身与根导航以外的本轮交付文件 SHA-256。protocol.json 的 frozen 绑定任务、输入说明、实现与测试。inputs.json 标识来源、白名单和历史版本，checks.json 记录时间、阶段封存及核验结果。清单匹配只保证字节一致，真实缓存、训练、配对、权重和逐项预测的复核需用本机证据。

## 键和单位

CSV 为 UTF-8。scale 为 shared（共享训练折两种材料的无方向尺度）、native（本臂尺度），original 为原 A。arm 表示训练材料，K 为明示标准，S 为用户情境。fold 从 0 至 3 标识折外评估折，all 合并各折。model 为头或原 A。每折 256 题，合并 1,024 题。严格双向通过取 1，含平局即失败。方向 x、y 下分别以正、负分差为正确。单项信用按对、错、平给 1、0、1/2。H 要求 K 与 S 均通过。mean 为四项信用均值或指定 IF 题均，保留精确分数。M 字段为百分数，差值和区间用百分点。

## 从频数到判定

- frequency.csv 列出各尺度各折的 16 种 (KK, KS, SK, SS) 通过位及题数 n，含零格。首字母为训练，次字母为评估。按 n 加权，合并时直接累加各折。对每格取 Δ=SS−KS，C=KK−SK，I=Δ+C，G=KK−KS，R=KK−SS，H 差=SK×SS−KK×KS。用同一格内的组合计算平方，保留协方差。
- repeat.csv 与 summary.csv 分别给逐折和合并的通过题数及 M 通过率。only_S、only_K、both、neither 按 SS 与 KS 的配对结果计数。ratio 为 G 正时的 Δ/G。se、lo、hi 对应 Δ。
- moments.csv 与其余含矩表中 total、squares 为逐题值 z 的和 s 与平方和 v。pp=100s/n，se=100√[(v−s²/n)/(n(n−1))]。lo、hi 为 pp±1.96se，zero 标出零方差。Q 为描述区间，未纳入训练重叠等不确定性。
- paired.csv 的 pair 表示相减的两个训练臂，SK 指 S 训练减 K 训练，勿与四格表的 SK 混用。SA、KA 各减原 A。metric 为 K、S、H、mean 或 IF。left、right 为各自信用总和，带 _mean 为均值，up、down、same 为前者更好、更差、相同的题数。IF 仅做题均合并配对。
- guard.csv 给 A（fold 为 −1）、逐头和逐题平均四头（mean）结果。每题先平均该题有向边信用，再平均同题四个头，最后等权平均 160 题。edges、correct、ties 记录边数及严格正确和平局数，四头均值行后两项留空。IF 差的区间由 paired.csv 精确矩复算，无法从边总数推出。
- decision.csv 依任务第 7 节用未舍入结果取首触发项 trigger。wins 为严格正差折数。各条件 1 表示命中。alarm 按有利方向点估计低于 −2 判定，risk 按区间下端低于 −2 判定，K 的有利方向为 −C。IF 与 IF_A 分别参照 K 训练和 A。native 单列。

## 诊断与执行

- counts.csv 按材料列双对、恒 a、恒 b、全反、含平局五类，平局优先。另列各方向的错、平、对。patterns.csv 以 K 训练为行、S 训练为列交叉这五类，kind 为评估材料。
- transitions.csv 为原 A 状态行到 kind 指定训练臂状态列，both、K、S、none 表示都过、仅 K、仅 S、均败。diagnostics.csv 按同一 base 状态比较 S 训练与 K 训练的 S 或 H。both、neither 为两臂同过、同败，up、down 对应仅左、仅右。
- cross.csv 的 K_by_S 以 S 训练减 K 训练后的 K 变化为行、S 变化为列。shared_by_native 交叉两种尺度下的 S 变化，行 shared，列 native。取值 −1、0、1。
- folds.csv 记录训练题、比较行、方向、候选、折外题、该材料折外候选、历史 token、训练与折外摘要交集及整体拆分摘要。fit.csv 给每头耗时秒、正则、行数、代码与权重摘要、更新次数、目标、梯度无穷范数、权重范数、最大线性求解残差、两项尺度和独立终态复核。
- blind.csv、gaps.csv 按模型和数据源给数量及两路最大绝对误差。前者含评分与单分核验秒数，后者含绝对分差不超过百万分之一的数量。failures.csv 记录异常、处置与涉及真实行数。resources.json 的时间用秒，内存和磁盘用字节。私有映射及反例仅留本机。
