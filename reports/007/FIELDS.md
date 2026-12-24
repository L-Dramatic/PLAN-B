# 007 公开数据字典与复核步骤

文件均为 UTF-8。匿名键和精确分数按文本读取，避免电子表格抹去前导零或将分数转换成日期。原始记录、槽序列、候选标识、答案和金标不在仓库。

## 从最细表重建

在仓库根目录用 CPython 3.14 标准库执行以下两条命令。第一条只读合成数据，第二条只需本轮公开表、[006 的池表](../006/pool.csv)和[006 的 BRUMO 分片](../006/repeat/)。正式执行器依赖本地只读证据，不要重复启动。

~~~powershell
python tests/007/test007.py
python src/007/rebuild.py
~~~

[重建入口](../../src/007/rebuild.py)逐张重算并比较派生 CSV，统一换行。它独立组织公开行、聚合及判定，在[逐行重建](../../src/007/public_rows.py)中复用第二套程序的纯整数标记导数函数。原始首见顺序、F 赢家身份、历史截止原槽、判等和跨模型真实题目对应只能在私有证据上核验。公开复算 F 使用派生正确位及变化位。

### 匿名键与直方图

[repeat](repeat/) 共 96 片。每片 5 题 × 500 次，文件名包含模型、规则、块、题组 p1 至 p3 和半片 a 或 b。按 a、b 拼接对应 006 同名题组，使用 dataset、model、regime、qid、trial、block 六列做一对一连接。dataset 为 BRUMO，M14 与 G20 是两模型。qid 为同题共享的 16 位匿名键。trial 从 1 到 2,000，block 为连续 500 次。WR 和 NR 使用同一历史键，禁止相加当独立证据。分片字节、摘要及行数见[清单](inputs.json)。

- n 是付清组数，m 是总同答数，candidates 为两侧候选并集大小。hist 是按数值排序的无序频数直方图。每个单元用冒号分隔 p、r、d、重数，各单元以竖线分隔。p、r 为初答和续答票数，d 为实际配对中该候选同答次数。重数表示有几个不同类别共享该三元组。每个三元组按重数展开，重数与原槽重复次数含义不同。
- 仅在得分和最高集合计算完毕后，按 006 公开字段 P_cg、R_cg、dg 确认正确类别所属频数组。全零表示未覆盖。同一组的候选票数相同，按重数计入最高集合，不标哪个成员正确。公开表不包含类别身份、登记先后或槽身份。Z 的分数函数只取 p、r、m，不读取逐候选 d。
- L、E、Z、C 共享 G 的费用。I 另用 006 的独立初答路径。方法后缀 top、in、num、den、F 依次为最高集合大小、正确入围位、U 约分后分子分母和首见正确位。空路得零。lo、hi 是 E 的 U 保守界，按 006 公开列推得。
- L_tie 为 L 并列，common 为 P 与 R 最高集合相交，same 为两侧同一唯一赢家，small 为候选数不超过二。四个维度分别分层，1 表示是。common 与总同答 m 为不同概念。
- LE、EZ、ZC、LC 从左侧方法转向右侧。set、flip 各指最高集合、F 赢家身份是否变化。kind 互斥分类中，keep 为同一唯一赢家，gain 为严格唯一错转对，loss 为严格唯一对转错，wrong 为严格唯一错转另错。break 为并列转唯一，enter 为唯一转并列，both 为两边并列，empty 为任一为空。并列相关含集合未变，需结合 set 或 flip 识别真实改判。升降按 U 或 F 差的符号，包含平票份额变化。
- 路径 I、G 的 n、unique、parent、child、cost、remain、stop、exact_exhausted 依次为付清单位数、不同槽数、父费、续费、总费、余额、停止原因、等额耗尽。费用单位是历史生成 token，budget 为首超额，exhausted 为用尽池。I 续费恒为零。

### 派生表

|文件|内容|
|---|---|
|[summary.csv](summary.csv)|全体各法准确率和八项配对差|
|[diagnostics.csv](diagnostics.csv)|题级同口径统计|
|[decision.csv](decision.csv)|每项 36 个符号的方向、极值与触发项、零项、首个不符项、敏感性及固定 27 题检查|
|[blocks.csv](blocks.csv) · [leave_one_out.csv](leave_one_out.csv)|四个连续块与逐题删除，含 U/F|
|[sensitivity.csv](sensitivity.csv) · [removed.csv](removed.csv)|Qstar 费用子集、rest27 压力检查、固定三题各自的题内均值及对原全体贡献|
|[bounds.csv](bounds.csv)|逐题、全体和固定 27 题的 C−E 界、实际差及已知交集诊断|
|[strata.csv](strata.csv)|每个单独分层的覆盖题数、行数、条件均值和全体贡献|
|[changes.csv](changes.csv)|逐题、全体及四维分层的改判计数、比例和有符号 U 变化|
|[budget.csv](budget.csv)|题级与全体两路合计，max_n 为最大组数，repeat 为含原槽重复的行数|
|[examples.csv](examples.csv)|Z→C 各类首例的全长匿名键与试次，按键及试次升序，零例写 NA|

rule 为 U 或 F。metric 为单法或左减右，edge 为从左到右的转移，变化取右减左。qid 为 ALL 时表示同模型同规则全体。n 在统计表为行数，up、down 为严格增减次数，零次数为 n 减两者。positive、negative 为正量与带符号负量，total 为净和，squares 为逐次平方和。mean 为精确比例，pp 为 100 倍均值，单法是百分数，差值为百分点。mcse_pp 只衡量固定题池内模拟误差。direction 在统计表为单项符号，在判定表为 36 项共同符号，混合或含零为 0。sensitivity 为联合方向，未通过为 0。rest_positive 仅表示预设余下 27 题的四项是否全正。

分层表中 questions 为该层至少出现一次的题数，share 为占总体比例，pp 是层内均值乘 100，contribution_pp 用全体分母，空层均值 NA。changes 中 sets、flips 为集合与首见赢家改变次数，set_rate、flip_rate 使用该行对应分母。bounds 中 low、high、actual 为 C−E 的上下限与实际差的逐次和，unresolved 为 E 界不唯一行数。common_CL 是两侧最高集合相交行的 C−L 净和，后缀 pp 一律除以所在全格或子集题次数再乘 100。same_unique 要求两侧同一唯一赢家且 C 唯一，gain、loss 只在该条件计数。
