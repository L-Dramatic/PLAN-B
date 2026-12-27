# PLAN-B 交接

- 北京时间 2026-12-28，[030 原件](reports/030/TASK.md) · [协议](reports/030/protocol.json) · [报告](reports/030/REPORT.md) · [判定](reports/030/decision.csv) · [复算](reports/030/FIELDS.md)。
- 030 按第 3 条停止。IF-RewardBench 单轮开发集 160 题、1,777 条唯一偏好边。C 相对 A 的按题平均准确度提高 2.757263 个百分点，配对区间 [−2.642400, 8.156926] 跨零。
- 保留 001–029 原判。[029](reports/029/REPORT.md) 独立复核维持第 2 条，关闭 P 及旧三列上的变体搜索。
- 新数据 IF-RewardBench，按题等权的偏好对准确度与旧四选一指标不可直接比较。仅本机有逐题、逐边与模型明细。公开复算用 `python -B src/030/public.py`，不重新执行前向。
- 止于 030，等待研究者与 ChatGPT 复核。
- 用 `git log -1 --format=%H -- reports/030/REPORT.md` 定位成果。对话见[索引](对话记录/INDEX.md)。

最新对话（北京时间）2026-12-28 05:49:54 · [b791c57c57a1a · 通用奖励差分与指令遵循偏好排序核验](对话记录/2026-12-28/054954-b791c57c57a1a.md)
