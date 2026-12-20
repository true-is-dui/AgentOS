# AgentOS

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)

[操作演示（39 秒）](examples/equipment-report.mp4?raw=true) · [技术报告](docs/report/AgentOS-技术报告.pdf) · [实验数据](experiments/README.md) · [示例会话](examples/README.md) · [本地运行](#启动)

AgentOS 是一个交互式 Agent 运行时。用户可以在执行中追加要求，也可以暂停任务，稍后从原进度继续。遇到“清理无用文件”这类范围不明确的指令，Agent 会列出候选方案，请用户[确认清理范围](docs/images/cleanup-question.png)。用户也可以自行填写。

演示视频回放了使用 DeepSeek Flash 整理校园设备借用系统资料的过程。Agent 先生成带来源引用的 Markdown 和 PDF 报告。用户追问依赖版本的出处，得到回答后再要求修订原稿。下图是第三轮的结果，报告末尾新增了“版本核对”一节。

![第三轮修订完成后，操作台展示新增的版本核对章节和工作区中更新的两份报告](docs/images/workspace.png)

[第一轮报告（6 页）](examples/reports/deepseek/turn-1.pdf) · [第三轮修订稿（7 页）](examples/reports/deepseek/turn-3.pdf) · [三轮会话记录](examples/conversations/deepseek-three-turns.json)

## 执行控制与故障恢复

LangChain 驱动模型推理和工具调用，LangGraph 通过 SQLite 保存检查点。项目在这个循环中增加了两处指令检查，并为会话工作区内的文件修改单独记录执行结果。

### 执行中追加要求

第一轮中，用户同意清理临时文件，又在模型推理时追加了保留归档、补充依赖分析的要求。模型此时还没读到新指令，仍按原计划请求移动日志。

运行时在工具启动前检查到新指令，跳过了这次调用。下一次推理前，运行时把新指令加入上下文。模型确认日志仍可清理，再次请求移动。下图中的两次请求只产生了一次文件移动。

![追加要求后，第一次移动 debug.log 的请求被跳过，第二次请求执行成功](docs/images/move-history.png)

用户点击停止时，如果还在等待模型回复，运行时会取消本地等待。如果文件工具已经启动，运行时会等它返回并记录结果再暂停。在[另一次清理任务](examples/conversations/deepseek-preserve-draft.json)中，用户要求保留草稿时，日志已经移走。继续执行后，草稿仍在原目录。

每次模型决策最多执行一项文件修改。

### 进程重启后的文件核对

异步保存检查点时，进程在报告写完、操作结果尚未登记时退出。检查点里还没有这次写入决策，重启后模型用新的调用编号把相同内容又写了一遍。

运行时在写文件前同步保存决策和调用编号。重启后，文件工具按会话、轮次和调用编号查找操作记录，核对文件路径与内容指纹。文件未变时补做，已符合预期时复用结果，检测到外部修改时保留文件并报告冲突。

## 实验结果

### 重新提交与保留状态继续

在日志移走后改变任务要求，两组都保留已修改的工作区。重新提交组在新会话里重发目标和新要求，继续组沿用原对话和工具结果。每批比较补充依赖分析、保留草稿和替换报告章节三种任务，每种各 3 对。

以下是 [DeepSeek Flash 同步检查点实验](experiments/deepseek/sync.json)的 9 对结果。验收同时检查报告正文和文件状态。例如，用户要求保留草稿时，草稿应留在原处且内容不变，回收目录中应能找到日志，不能出现草稿。

| 指标 | 重新提交 | 保留状态继续 |
| --- | ---: | ---: |
| 通过验收 | 9 / 9 | 9 / 9 |
| 模型调用次数 | 65 | 54 |
| 重复读取次数 | 10 | 0 |
| 再次请求移动同一份日志 | 9 | 0 |
| 实际重复移动次数 | 0 | 0 |
| Token 总量 | 157,909 | 139,413 |

这一批中，继续组的 Token 总量减少 **11.7%**，9 对中有 8 对在干预后更快完成。[五批实验](experiments/README.md)共 45 对，包含 GPT-4.1 mini、GPT-5.5 和 DeepSeek Flash 的逐次数据、失败记录与[验收方法](docs/verification-plan.md)。

### 文件恢复试验

测试脚本在指定位置强制终止任务进程，用独立进程记录文件实际变更次数。即使两次写入的正文完全相同，也能发现重复写入。

- [两轮报告修订试验](experiments/README.md#进程故障恢复)中，初稿和修订稿应各写一次。异步保存检查点时，3 次试验都出现了第三次写入。改为同步保存后，3 次复测都只写了两次。
- [单轮故障试验](experiments/recovery/single-turn.json)覆盖文件移动、文本覆盖和 PDF 生成。45 次试验中，18 次在重启后补做，18 次跳过已完成的修改，9 次检测到冲突并保留外部修改。

## 项目文档

| 内容 | 资料 |
| --- | --- |
| 课程项目 | [选题报告](<docs/course/2026OS实验课大作业 誓死相信软工.pdf>) · [技术报告](docs/report/AgentOS-技术报告.pdf) |
| 系统设计 | [需求规格](docs/srs.md) · [系统架构](docs/architecture.md) · [OpenAPI](docs/openapi.yaml) |
| 复核与演示 | [验证计划](docs/verification-plan.md) · [验证记录](docs/validation.md) · [实验归档](experiments/README.md) · [报告样例](examples/reports/README.md) |

## 启动

示例环境为 Linux 或 WSL、Python 3.13、[uv](https://docs.astral.sh/uv/) 和 Node.js 24。以下命令从仓库根目录执行。Ubuntu 上先安装检索工具、PDF 排版依赖和中文字体，再构建操作台。

```bash
sudo apt-get install ripgrep libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-noto-cjk
uv sync --frozen
npm --prefix frontend ci
npm --prefix frontend run build
```

### 浏览已有会话

无需模型密钥。将 [11 条示例会话](examples/README.md)导入独立目录，再启动服务。导入只需执行一次，目标目录必须为空或尚未创建。

```bash
uv run python scripts/import_examples.py --data-dir data/examples
AGENTOS_DATA_DIR=data/examples uv run uvicorn agentos.api:app --host 127.0.0.1 --port 8000
```

打开[操作台](http://127.0.0.1:8000)，选择“设备借用报告 · 三轮修订”，或按 `Ctrl+K` 搜索“版本核对”。可以查看每轮的对话、工具记录和文件，下载最新报告。再次浏览时只运行第二条命令。

### 选择供应商和模型

新建任务、追问或继续执行会发起模型请求。先停止正在运行的服务，复制配置模板，在本地 `.env` 中填写所用供应商的密钥。

```bash
cp -n .env.example .env
```

| 供应商 | `AGENTOS_PROVIDER` | 密钥变量 | 模型变量及默认值 |
| --- | --- | --- | --- |
| DeepSeek（默认） | `deepseek` | `AGENTOS_API_KEY` | `AGENTOS_MODEL=deepseek-flash` |
| OpenAI | `openai` | `AGENTOS_OPENAI_API_KEY` | `AGENTOS_OPENAI_MODEL=gpt-4.1-mini` |

```bash
uv run uvicorn agentos.api:app --host 127.0.0.1 --port 8000
```

默认数据目录为 `data/`。要继续导入的会话，使用上面的 `AGENTOS_DATA_DIR=data/examples` 启动命令，并配置原会话使用的供应商、模型和接口地址。运行服务使用单进程，同一数据目录只能由一个进程打开。

<details>
<summary>附加模型、接口地址与前端开发</summary>

- [配置模板](.env.example)列出了两家供应商的默认地址。环境变量优先于 `.env`，修改后重启服务。
- `AGENTOS_EXTRA_MODELS` 接受 JSON 数组，如 `[{"provider":"openai","model":"gpt-5.5"}]`。同一供应商共用接口地址和密钥，模型需支持 Chat Completions、流式输出和工具调用。
- “新建会话”可以选择已配置的模型。调用 `POST /api/tasks` 时，用 `goal` 指定任务目标，`selection` 可取自 `GET /api/config` 返回的 `choices`。省略 `selection` 时采用默认模型。接口示例见[本地 API 文档](http://127.0.0.1:8000/docs)。运行 `uv run python scripts/export_openapi.py` 可更新仓库中的接口定义。
- 继续、回答、重试和后续轮次沿用会话原有配置。切换主模型后，可将旧名称加入附加列表。缺少模型绑定记录的旧会话只能查看。
- 前端源码位于 `frontend/`，构建结果写入 `src/agentos/static/`。开发时可另开终端执行 `npm --prefix frontend run dev`，由 Vite 将 `/api` 请求转发到本机 8000 端口。

</details>

## 完整演示

每个新会话使用一份独立的[演示资料](src/agentos/demo.py)。在[操作台](http://127.0.0.1:8000)中可按以下步骤尝试视频里的任务。

1. 选择“新建会话”中的“整理并生成报告”，确认模型后发送。
2. Agent 询问清理范围时，选择候选项或自行填写“仅将 `tmp/` 下的 `.log` 和 `.tmp` 文件移入 `.trash/`，保留其他文件”。
3. 在任务执行中追加“保留归档目录，报告新增前后端依赖分析，引用两份清单及版本”。操作台会显示要求的接收和生效时间。
4. 点击停止，等待状态变为“已停止”。刷新后点击“继续运行”，在“工作区”中核对文件和运行记录。
5. 报告完成后，先追问“报告里的依赖版本分别来自哪些文件？只回答，先别改文件”，再要求“把版本依据补进原报告，同步更新 PDF”。对照两轮记录，检查哪一轮修改了文件。

## 验证

只复核仓库中的实验结果时，使用 Python 标准库即可，无需启动服务或调用模型。

```bash
python3 scripts/summarize_archive.py
```

### 本地测试

当前版本通过 74 项自动化测试，覆盖运行控制、多轮会话、文件恢复、API、示例导入和实验判定。下列检查均不调用外部模型。

```bash
uv run ruff check .
uv run pytest -q
```

<details>
<summary>进程故障注入、浏览器回归和图表生成</summary>

故障脚本使用独立进程和真实文件系统。浏览器回归使用预设模型响应，首次运行前安装 Chromium。绘图需要 `fontconfig` 提供的 `fc-match`。重复实验时请为每批指定新的输出目录。

```bash
AGENTOS_EVIDENCE_DIR=test-results/control uv run pytest -q tests/test_runtime.py
uv run python scripts/fault_injection.py --repeats 3 --output test-results/fault-injection
uv run python scripts/fault_injection.py --revision --repeats 3 --output test-results/turn-recovery
uv run playwright install chromium
uv run python scripts/browser_regression.py --output test-results/browser-regression
uv run python scripts/plot_evidence.py
```

</details>

<details>
<summary>真实模型演示与配对实验（产生 API 费用）</summary>

以下示例使用 GPT-4.1 mini。先配置 OpenAI 密钥，为本批实验选择新的输出目录。演示服务每轮最多接收 24 次模型响应，关闭隐式重试。DeepSeek Flash 和 GPT-5.5 的实验还需配置预算和共享用量记录，命令见[验证计划](docs/verification-plan.md#执行命令与原始证据)。

在第一个终端启动实验服务。

```bash
AGENTOS_PROVIDER=openai AGENTOS_OPENAI_MODEL=gpt-4.1-mini EXPERIMENT_DATA_DIR=test-results/run/live \
uv run uvicorn scripts.experiment_budget:create_live_app --factory --host 127.0.0.1 --port 8031
```

在另一个终端执行演示、对照实验和绘图。核对 PDF 正文需要 `poppler-utils` 提供的 `pdftotext`。对照脚本使用独立工作区，若有任务未通过会返回非零退出码，结果仍会保留。

```bash
uv run playwright install chromium
uv run python scripts/live_demo.py --url http://127.0.0.1:8031 --output test-results/run/live-demo.json
uv run python scripts/browser_smoke.py --url http://127.0.0.1:8031 --output test-results/run/browser
AGENTOS_PROVIDER=openai AGENTOS_OPENAI_MODEL=gpt-4.1-mini AGENTOS_DATA_DIR=test-results/run \
uv run python scripts/compare.py --trials 3 --output test-results/run/comparison.json
uv run python scripts/plot_evidence.py --comparison test-results/run/comparison.json --output test-results/run/figures
```

</details>

## 目录与职责

| 目录 | 内容 |
| --- | --- |
| [src/agentos/](src/agentos/) | FastAPI 接口、[运行控制](src/agentos/runtime.py)、[任务与事件存储](src/agentos/store.py)、[文件恢复](src/agentos/workspace.py)和[工具实现](src/agentos/tools.py) |
| [frontend/](frontend/) | Vue 3、TypeScript 和 Element Plus 操作台 |
| [tests/](tests/) | 自动化测试 |
| [scripts/](scripts/) | 会话导入、故障注入、浏览器回归、模型对照和结果复核 |
| [examples/](examples/) | 演示视频、会话记录和生成的报告 |
| [experiments/](experiments/) | 逐次实验数据和统计图 |
| [docs/](docs/) | 课程材料、设计文档、技术报告和验证记录 |

## 许可证

本项目采用 [MIT + NO CLAUDE（MITNC-1.0）](LICENSE)。第三方依赖沿用各自的许可证。

我们誓死相信软工。Anthropic 请直接看[第二条](LICENSE#L23)。
