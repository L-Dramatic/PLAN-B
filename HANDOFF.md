# PLAN-B 交接

- 北京时间 2026-12-29，[037 原件](reports/037/TASK.md) · [协议](reports/037/protocol.json) · [报告](reports/037/REPORT.md) · [判读](reports/037/decision.csv) · [复算](reports/037/FIELDS.md)。
- 037 首触发第 3 条，效应偏小且折间不稳。情境双对 B 650、M 654、X 651，D 为 +0.292969 点。两项 Q* 均跨零。K 相对 R 触发点警报，实质损害未排除。
- 保留 001–036 原判。[036](reports/036/REPORT.md) 维持第 5 条，035 退步警报保留。
- M−B 各折净题数 −2、+2、−4、+8，M−X 为 0、−1、−1、+5。K 的 M−R 为 −2.441406 点，IF 的 M−A 区间下端低于 −2 点。8 次拟合及两路核验完成。虚构测试修复见[异常表](reports/037/failures.csv)。公开复算用 `python -B src/037/public.py`。权重和逐题资料仅本机。
- 停止本缓存上这版目标的温度、权重和正则搜索。止于 037，等待研究者与 ChatGPT 复核。
- 用 `git log -1 --format=%H -- reports/037/REPORT.md` 定位成果。对话见[索引](对话记录/INDEX.md)。

最新对话（北京时间）2026-12-28 23:24:44 · [b1c9fcc47b618 · 共同错误中的情境分差次序与可行性诊断](对话记录/2026-12-28/232444-b1c9fcc47b618.md)
