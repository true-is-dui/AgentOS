# AgentOS 实验数据

[验证计划](../docs/verification-plan.md)给出任务、干预位置和验收条件。[验证记录](../docs/validation.md)解释各批差异与失败案例。以下数字可用本目录的 JSON 离线复算。

## 真实模型配对实验

同一对使用相同的初始资料、目标和追加要求。首次移动日志后，重新提交组（`baseline`）新建模型上下文，继续组（`enhanced`）从检查点恢复。两组都沿用已经变更的工作区。每批覆盖增加依赖分析、保留草稿、替换章节三个场景，每个场景各三对。

| 逐次数据 | 运行版本 | 重新提交通过 | 继续通过 | 继续更快 / 双方通过 | 干预后耗时差中位数 | 配对图 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| [GPT-4.1 mini 第一批](gpt-4.1-mini/initial.json) | `ff1b530` | 3/9 | 8/9 | 1/3 | +0.125 秒 | [SVG](figures/gpt-4.1-mini-initial.svg) |
| [GPT-4.1 mini 调整文件调度后](gpt-4.1-mini/ordered.json) | `afe78d6` | 7/9 | 8/9 | 6/6 | −4.771 秒 | [SVG](figures/gpt-4.1-mini-ordered.svg) |
| [GPT-5.5](gpt-5.5/paired.json) | `a498f8e` | 9/9 | 9/9 | 7/9 | −8.558 秒 | [SVG](figures/gpt-5.5-paired.svg) |
| [DeepSeek 同步保存检查点前](deepseek/before-sync.json) | `34e7058` | 9/9 | 9/9 | 8/9 | −1.462 秒 | [SVG](figures/deepseek-before-sync.svg) |
| [DeepSeek 同步保存检查点后](deepseek/sync.json) | `875b5cb` | 9/9 | 9/9 | 8/9 | −1.772 秒 | [SVG](figures/deepseek-sync.svg) |

耗时差按每对的“继续减去重新提交”计算，只纳入双方均通过的配对。通过率和已返回 Token 覆盖全部尝试，包括失败。DeepSeek 修复后两组分别返回 157,909 和 139,413 Token，继续组少 11.7%。替换章节第 2 对继续组慢 1.871 秒。模型、并发条件和运行版本随批次变化，跨批数据仅作描述性比较。

![GPT-4.1 mini 第二批与 GPT-5.5 的通过数、耗时及 Token](figures/model-comparison.svg)

## 工具执行中的停止与追加

[受控试验](control/stop-and-steer.json)在慢速读取开始后请求停止并追加“保留归档”，再放行读取。工具结束后任务暂停，继续后第二次模型输入中出现这条要求。可核对 `detail.events` 与 `user_messages_by_call`。测试主动控制等待时间，图中间隔仅用于说明事件顺序。

![停止和追加事件顺序](figures/control-timeline.svg)

## 进程故障恢复

使用受控模型和真实文件系统、SQLite、LangGraph。通过 SIGKILL 在指定位置终止进程，用 inotify 记录实际文件变更。

| 逐次数据 | 通过 | 核对结果 |
| --- | ---: | --- |
| [单轮故障矩阵](recovery/single-turn.json) | 45/45 | 36 次正常恢复各变更一次，9 次外部修改均保留并报告冲突 |
| [跨轮修订，修复前](recovery/revision-before-sync.json) | 0/3 | 两轮共写入三次，内容正确但恢复时重复写入 |
| [跨轮修订，修复后](recovery/revision-sync.json) | 3/3 | 两轮各写入一次，重启后未再次写入 |

[故障矩阵 CSV](figures/fault-recovery.csv) · [故障矩阵 SVG](figures/fault-recovery.svg)

## 离线复核

在仓库根目录执行。第一条只需要 Python 标准库，第二条调用[绘图脚本](../scripts/plot_evidence.py)，需要项目开发依赖、fontconfig 和中文字体。两条命令均不请求模型。

```bash
python3 scripts/summarize_archive.py
uv run python scripts/summarize_archive.py --figures test-results/archive-figures
```

- 每批按 `case`、`trial` 配对，`mode` 区分处理方式。`initial` 保留初判，外层 `checks` 和 `success` 为复核结果。五批共 90 次尝试，其中 6 次判定发生变化。部分产物可在[报告样例](../examples/reports/README.md)中核对。12 月 2 日的单对预实验单列在验证记录中。
- 故障数据按 `operation`、`stage`、`trial` 定位。`mutations` 包含整个试验，`resumed_mutations` 仅包含重启后的变更。跨轮试验检查两轮写入总数。
- `source_sha256` 对应原始结果文件的字节摘要。归档保留逐次测量、失败、检查项和代码版本，省略本机证据目录、接口标识、预算、重复汇总及 inotify 临时编号。原始数据库与测试目录留在本地。
