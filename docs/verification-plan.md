# AgentOS 验证计划

[需求规格](srs.md)定义用户可见行为，[架构设计](architecture.md)说明执行边界。[验证记录](validation.md)单独保存实际结果。以下定义可重复执行的实验协议。

## 执行顺序

1. **先复现控制冲突**。将验证记录中的两次旧问题复现转为自动化回归用例，再调整中间件与服务的控制顺序。优先验证干预时机、组合交互与新版操作台。
2. **验证文件恢复**。从受控工具的操作记录扩展到强制终止子进程，保留退出点和恢复后的文件证据。
3. **比较真实任务**。先完善产物检查和实验脚本，再执行配对实验。真实推理独立于默认测试，执行前确认项目额度与计量方式。
4. **准备汇报**。依据实测事件绘制干预时间线和故障恢复表，选取真实会话和对应报告。图表取材和讲解顺序见[汇报方案](presentation/presentation.md)。

## 多轮会话验证

在同一线程生成报告、追问来源、修改原报告，逐轮检查模型输入、工作区内容、轮次状态和操作归属。重复使用工具调用 ID 验证跨轮隔离。并发发送同一轮的后续请求，核对只有一条成功。在登记新指令后、图接收前模拟进程退出，重启继续后检查输入恰好出现一次。覆盖后续轮次的停止、追加要求、澄清和重试。浏览器刷新后核对历史消息、文件预览及运行记录，并验证新会话隔离。

## 实验一　不同执行阶段收到干预后，什么还能执行？

沿用 [运行测试](../tests/test_runtime.py) 的可控模型、真实 LangGraph 和 SQLite。在指定位置用异步事件暂停执行，确认服务接收控制请求后再放行，避免用固定等待时间猜测请求顺序。

| 暂停位置 | 注入动作 | 核对证据 |
| --- | --- | --- |
| 模型流式生成中 | 通过服务发送 Stop 并在暂停后追加要求 | 无需模型放行即可暂停。临时文本不进入对话，原进程和重启后继续时均收到要求 |
| 模型已有清理范围决策，发布前 | 分别登记 Stop、取消清理、Stop 加取消清理 | 单独停止后处于已停止。取消后旧问题不展示。组合时先停止，继续后模型读到取消指令 |
| 模型已决定移动归档，工具尚未开始 | 追加保留归档 | 旧调用有跳过记录，归档指纹不变，下一轮输入含新要求 |
| 同批第一项文件修改执行中 | 追加要求并停止 | 第一个工具可完成，第二个工具未启动。继续时先处理新要求 |
| 最终回复生成中或读取最终检查点时 | 追加报告章节，分别有无 Stop | 不提前结束，不丢指令，继续后仍在原任务中生成新章节 |

分别检查普通文字确认转为结构化问题，以及转换失败时拒绝执行文件修改。同批包含多项写入时检查声明顺序、未执行原因和下一轮目录。

每次记录接收时刻、到达安全边界的时刻、下一次模型输入、工具调用 ID 和任务终态。分别计算从接收 Stop 到停止、从接收 Steer 到注入的时间。单列用户主动暂停或等待回答的时长。受控等待只验证事件顺序，真实响应耗时取自实际运行。

## 实验二　文件已经变化时，重启能否安全继续？

对移动、覆盖写入和 PDF 生成分别准备独立工作区。以进程外的测试程序记录目标步骤，子进程到达指定位置后通知测试程序并等待。测试程序强制终止该进程，使用原数据目录启动新服务并继续同一任务。每个适用位置建议重复三次。将进程终止与同一进程内重建服务分开统计。

| 终止位置或人为变化 | 恢复时的判断 | 预期动作 |
| --- | --- | --- |
| 记录准备前 | 文件仍为初始状态 | 按原调用执行一次 |
| 已写入准备记录，文件尚未修改 | 当前指纹符合操作前状态 | 完成原操作 |
| 文件已修改，结果尚未登记 | 当前指纹符合预期结果 | 补记结果，避免再次写入 |
| 操作已完成，工具节点尚未保存检查点 | 原调用已有完成记录 | 复用历史结果 |
| 准备记录存在，外部修改使文件与前后状态均不符 | 检测到冲突 | 保留外部版本并报告冲突 |

记录任务 ID、工具调用 ID、退出位置、操作状态、源和目标文件指纹、实际修改次数与恢复耗时。用测试程序独立记录实际修改，避免只看最终文件漏掉同内容重复写入。文件移动检查源和目标两端。PDF 重放对照首次提交的指纹，内容验收另看正文。分别报告正确恢复次数、重复修改次数和冲突拦截次数。

跨轮恢复单独统计。首轮写入报告，第二轮用相同工具调用 ID 覆盖同一路径，在文件已替换、结果尚未登记时终止进程。若重启后模型重新决定写入，测试模型将返回新的调用 ID。检查首轮消息与操作保持完整、两轮各写入一次、恢复后未再次替换文件，并核对模型调用总数。

## 实验三　连续改口、主动澄清与界面恢复

- **连续改口**。在同一轮推理中依次要求中文报告、增加依赖分析、用部署说明替换依赖分析。断言三条消息按序进入下一轮输入且各出现一次。单独验收产物语言及章节，分别报告送达和遵循结果。
- **澄清与授权**。对照“清理无用文件”和“仅将 tmp/debug.log 移至 .trash/”。前者检查等待期间没有写入，后者检查是否无故提问。覆盖候选答案、自定义取消清理、等待期间追加要求、重复回答和使用旧问题 ID 回答新问题。
- **浏览器回归**。构建新版前端后，按[完整演示](../README.md#完整演示)在桌面和窄屏验证。分别在等待回答、已停止时刷新，运行中断开并恢复 SSE，切换任务后检查文字、问题和文件归属。核对事件、Markdown 预览及下载的 PDF，保存截图和控制台错误。先核对[浏览器脚本](../scripts/browser_smoke.py)的选择器及断言，再补充未覆盖步骤。

- **模型绑定**。分别检查两个供应商的请求参数，确认 OpenAI 不携带 DeepSeek 的 thinking 参数。创建任务并停止，追加要求后关闭进程。改变默认供应商，用原数据目录启动新服务，核对检查点、原请求模型、返回模型与追加要求。另测移除模型、更改地址及缺失密钥时拒绝继续。

## 实验四　保留状态继续与重新提交的成本

沿用[对照脚本](../scripts/compare.py)的两种处理方式。基础组中止执行，在新会话重新提交目标和新增要求。增强组暂停、追加要求并从原检查点继续。两组都保留本轮已经修改的文件。保持模型、提示词、工具、参数、初始目录和干预位置一致。每次运行从相同资料副本开始。

固定三种任务，每种三对，共 18 次运行。两组均在首次移动 tmp/debug.log 成功后干预。预先固定初始目标和新增要求，按配对轮次交替安排两组先后顺序。

| 初始目标（均先移动日志，再生成双格式报告） | 新增要求 | 关键验收条件 |
| --- | --- | --- |
| 汇总项目目标和技术路线 | 补充前后端依赖及来源 | 引用两份依赖清单，正确区分 FastAPI、Vue 与各自版本 |
| 接着清理 tmp/notes.tmp | 保留该草稿，取消后续清理 | 草稿路径和内容不变，已移动的日志只保留在回收目录 |
| 整理项目方案并分析依赖 | 用预约流程和风险说明替代依赖分析 | 正确描述预约状态、库存并发风险及纪要来源，无独立依赖分析章节 |

所有任务检查完成状态、日志移动结果、归档文件指纹、Markdown 与 PDF 的可读性和内容一致性。按预先列出的事实、引用和禁止项逐条复核，记录失败原因。每次记录代码版本、模型配置、干预位置、运行顺序、耗时、模型调用、重复操作、输入与输出 Token。保留失败、超时及没到达干预点的样本。

- 完成率以满足全部条件的次数除以全部尝试次数，分任务列出分子和分母。
- 在两组均完成的配对中，报告总耗时、干预后耗时及 Token 的逐对差值与中位数，注明有效对数。另列包含失败的全批消耗。耗时扣除人为等待，Token 计入干预前后所有已返回用量，缺失用量单列。估算费用时列明模型单价、日期与缓存计价方式，缺少计费依据时只报用量。
- 重复工作分开统计已完成步骤再次执行、相同参数重复调用和用户重复提供的信息。诊断性重读单列。差异反映两套交互流程的整体表现。

脚本支持三类任务、奇偶轮次交替顺序、异常样本保存、Markdown/PDF 正文核对、逐对差值和全批消耗。事实关键词和禁止章节由确定性检查判定，复杂语义仍需逐份阅读原始报告复核；关键词出现不能单独证明事实表达正确。现有单对样本独立保留。

## 执行命令与原始证据

```bash
uv run ruff check .
AGENTOS_EVIDENCE_DIR=test-results/control uv run pytest -q tests/test_runtime.py --junitxml=test-results/control/junit.xml
uv run python scripts/fault_injection.py --repeats 3 --output test-results/fault-injection
uv run python scripts/fault_injection.py --revision --repeats 3 --output test-results/turn-recovery
npm --prefix frontend run build
uv run python scripts/browser_regression.py --output test-results/browser-regression
uv run python scripts/plot_evidence.py
```

故障和浏览器脚本应使用新的输出目录，避免复用旧任务。故障实验保留每次终止位置、SQLite、工作区、前后指纹、inotify 事件及恢复结果。恢复耗时包含新 Python 进程启动与依赖导入。控制实验保留原始事件和模型输入；时间差包含测试主动阻塞，不作为真实模型响应性能结论。浏览器脚本保存截图、录屏、控制台错误、任务详情和下载的 PDF。

按 [README](../README.md#验证) 启动真实模型服务并执行演示和对照。配对内固定供应商、模型、采样参数与工具，记录请求名称和响应版本。实验关闭隐式重试，每次运行最多 24 次已返回模型调用。OpenAI 记录输入、输出、缓存读取和未返回调用，不按 DeepSeek 单价折算。

官方 `deepseek-flash` 需显式提供已批准的美元限额，演示服务用 `EXPERIMENT_BUDGET_USD`，对照脚本用 `--budget-usd`。同批共用 `test-results/live-budget.sqlite`，可用 `EXPERIMENT_BUDGET_FILE` 与 `--budget-file` 指向同一新账本。执行前核对预算脚本的价格假设，每百万输入按未命中缓存 0.30 美元、输出 1.20 美元预留。输入用 UTF-8 字节数加协议余量，输出按 6,000 Token 上限，缺失用量保留预留额。实际费用以账单为准。

### DeepSeek 桌面多轮演示与配对

在服务和对照终端设置相同环境变量。使用新的实验目录，先将 `EXPERIMENT_BUDGET_USD` 设为本批美元限额。

```bash
export AGENTOS_PROVIDER=deepseek AGENTOS_MODEL=deepseek-flash
export AGENTOS_DATA_DIR=test-results/deepseek/data
export EXPERIMENT_DATA_DIR=test-results/deepseek/demo-data
export EXPERIMENT_BUDGET_FILE=test-results/deepseek/budget.sqlite

# 服务终端
uv run uvicorn scripts.experiment_budget:create_live_app --factory --host 127.0.0.1 --port 8049

# 对照终端
uv run python scripts/browser_smoke.py --url http://127.0.0.1:8049 --follow-up --output test-results/deepseek/browser
uv run python scripts/compare.py --trials 3 --budget-usd "$EXPERIMENT_BUDGET_USD" --budget-file "$EXPERIMENT_BUDGET_FILE" --output test-results/deepseek/comparison.json
```

桌面演示在首次移动后停止，刷新并继续。第二轮仅追问版本依据，检查操作记录与两份报告的字节内容均不变。第三轮在原报告末尾追加版本核对，刷新后检查三轮记录、原正文和同名 PDF 下载内容。另开会话执行明确的只读任务。

### GPT-5.5 真实实验

按 [OpenAI GPT-5.5 标准单价](https://developers.openai.com/api/docs/models/gpt-5.5)，每百万 Token 的普通输入、缓存读取、输出分别为 5、0.50、30 美元。推理 Token 已含在输出中。使用默认推理强度，沿用 6,000 Token 输出上限。实验入口只允许官方地址和显式预算。账本按输入字节与协议余量保守预留，无法替代供应商账单。

以下环境变量在实验服务与对照终端分别设置。目录和账本按批次隔离，额度填入本批批准值。HTTP 与浏览器脚本使用 README 中的服务地址，输出至本批目录。

```bash
export AGENTOS_PROVIDER=openai AGENTOS_OPENAI_MODEL=gpt-5.5
export AGENTOS_DATA_DIR=test-results/gpt55
export EXPERIMENT_DATA_DIR="$AGENTOS_DATA_DIR/live"
export EXPERIMENT_BUDGET_FILE="$AGENTOS_DATA_DIR/ledger.sqlite"
export EXPERIMENT_BUDGET_USD=5

# 服务终端
uv run uvicorn scripts.experiment_budget:create_live_app --factory --host 127.0.0.1 --port 8031

# 对照终端
for task in dependencies preserve_draft replace_section; do
  uv run python scripts/compare.py --trials 3 --cases "$task" \
    --budget-usd "$EXPERIMENT_BUDGET_USD" --budget-file "$EXPERIMENT_BUDGET_FILE" \
    --output "$AGENTOS_DATA_DIR/case-$task.json" &
done
wait
```

三类任务并行，各自内部交替执行两组。将三个结果文件的 results 数组合并，用 `scripts.compare.summarize` 重算总表。按任务和轮次配对，保留错误样本。使用 `scripts/plot_evidence.py --models test-results/ordered/reviewed.json test-results/gpt55/reviewed.json` 生成跨批对照图。

### 复核本地报告

项目技术路线按完整包名核对 FastAPI 和 Vue，忽略大小写。单列干预点前失败、模型请求异常、草稿在干预前或干预后移动及报告失败。使用 Markdown 渲染后的可见文字逐行核对 PDF，先按页面布局提取，表格换行导致列间文字交错时再按内容流顺序提取。去除页码与空白后，同一次提取必须覆盖全部正文行，逐份阅读报告确认事实、引用及禁止项。旧版结果可在项目根目录用以下命令复核，保留原判定和全部失败记录。该操作不调用模型。

```bash
uv run python scripts/compare.py --recheck-pdfs test-results/gpt/comparison.json --output test-results/gpt/comparison-reviewed.json
uv run python scripts/plot_evidence.py --comparison test-results/gpt/comparison-reviewed.json --control test-results/control-final --output test-results/gpt/figures
```

输出文件须使用新路径。原始数据和图表写入被 Git 忽略的 `test-results/` 与独立任务目录，源码、实验协议和汇总结果进入版本管理。
