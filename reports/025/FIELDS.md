# 025 阻断回执与复核

在只含本轮交付的干净副本根目录用 Python 3.11 以上运行下列命令。只需标准库。

```text
python -B src/025/verify_stop.py
```

此程序在停止后为交付编写，独立于冻结实验实现，仅校验文件摘要、冻结时序、访问台账、预算和第 1 条停止。无法从台账证明远端响应内容、原始身份或所有系统访问。完整科学复算入口 `src/025/rebuild.py` 需要完整匿名表。本轮无此输入，不可用来宣称已复算真实效果。

| 文件 | 口径 |
|---|---|
| protocol.json | 冻结时点、原件与实现 SHA-256、前序 Git 核对、合成测试、四生顺序、白名单、随机源、公式与停止线 |
| inputs.json | files 顺序为说明、登记表、配置和指定矩阵。expected 为原件要求，observed 为已验 Git blob ID、字节、SHA-256。null 表示未取得。events 为按北京时间排列的受控读取摘要，start 为尝试，response 或 failure 计实际读取响应体字节，verified 核摘要，cache-open 与 cache-ok 核本轮重复读取，reject 是冻结前的合成拒绝探针 |
| configs.csv | 依据阻断前已记录的配置核查结果逐生 T、R 列示。数据文件名相对上游 data/math/t1，数据摘要取配置声明，未下载训练文件。prompt_design 取任务定义。lr 为学习率，micro 和 accum 为微批和梯度累积。same_within_pair 表示核过同生相等、未在中断前留存具体字段值。仅 Gemma 保留完整展示的这些数值 |
| decision.csv | 单行。stage 按任务第 5 节首条分流，NA 为未计算。D、区间端点和 D_pair 单位为百分点 |
| checks.json、resources.json | 预期、实得、失败与未测项，秒、字节、人民币。未取得的数据留 null。初版和复测摘要均保留 |
| manifest.json | 本轮原件、协议、代码、测试与报告文件的原始字节 SHA-256，不含清单自身，导航和对话另由 Git 核验 |

计划分母为每名学生 1,319 道题与每组 10,552 次作答。计数和抽样索引须精确，频率和每题配平误差限 1e−10，D 及重采样差限 1e−8 个百分点。按题整体重抽，四人等权，固定 10,000 次，区间取升序第 250 和 9,750 项。真实分析未到此阶段。未生成 summary、repeat、joint、diagnostics、strata、paired_counts、bootstrap 等科学结果表，也没有删题补值或用作者汇总代填。
