# 002 复算说明

在仓库根目录运行以下命令，无需网络、NumPy 或私有数据。

```powershell
python src/002/rebuild.py
```

该程序读取 001、002 的公开表与冻结配置，使用 001 版本摘要检查历史证据。它重新计算三表指标、分母、六类变化、答案数和平票分层、跨轮题级差值、条件界及各层判定。程序不从 summary.csv 读取结果。原始答案、匿名映射和随机轨迹未公开，相关结论依赖 inputs.json 的本地核验状态。逐项比较见 [checks.json](../../reports/002/checks.json)。

## 已执行过程

实验环境为 Windows AMD64、Python 3.14.0 和已有 NumPy 2.3.5。限制工作进程亲和性为四核，BLAS 单线程。以下记录已完成的操作顺序，不授予新运行权限。所有锁和输出均留在本次工作区，正式重放有防重复标记。

1. 核对 001 锁、映射、公开文件摘要、固定源码、ZIP 字节与目录。按 [protocol.json](../../reports/002/protocol.json) 冻结源文件与测试，复制只读快照至 `.private/002/snapshot/`。初版测试失败记录另存。协议副本名为 protocol.json。
2. `python tests/002/test_pc.py` 使用合成样例。通过后把测试结果、时间、数量分别以 ok、at、count 保存至私有 tests.json。重放入口验证快照、冻结清单、测试与历史输入。
3. `python src/002/replay.py` 读取缓存包中唯一匹配的初答与 x3。仅本地写入匿名映射、筛选证据、轨迹、结果和 main.lock.json。逐试次随机状态加每题消耗量可以复原完整序列。
4. `python src/002/independent.py` 独立读取上述两项，使用整数票、首见顺序、直接生成等权索引和独立统计公式核验。差异保留首例及计数。锁定 independent.lock.json。
5. 本地计时包装器用 runpy 执行同一入口，记录主进程时长、亲和性和 Windows 峰值工作集至私有 resources.json。之后 `python src/002/reconcile.py` 校验锁，仅取 x1 条件的两项指定预算参照并导出匿名表与 inputs.json。此步需要已锁定的本地证据。禁止将原始输入或本地锁定轨迹提交。
6. 核对许可及字段，运行本页首条命令，以输出重建分层表与报告，和两套本地结果比较，未舍入绝对容差为 1e-10。仅允许从报告载明的离线数据范围作解释。
