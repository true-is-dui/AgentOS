# AgentOS

基于 LangGraph 的交互式 Agent 运行管理原型。以[选题报告《2026OS实验课大作业 誓死相信软工》](<docs/2026OS实验课大作业 誓死相信软工.pdf>)为需求依据，支持资料检索与整理、Stop/Continue、运行中追加要求（Steer）、主动澄清（AskUser），以及 Markdown/PDF 报告生成。

## 启动

环境：Linux 或 WSL、Python 3.13、[uv](https://docs.astral.sh/uv/)、Node.js（用于构建前端）、ripgrep，以及 WeasyPrint 所需的 Pango、HarfBuzz 和中文字体。Ubuntu 可安装：

```bash
sudo apt-get install ripgrep libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-noto-cjk
uv sync --frozen
cp .env.example .env
```

在项目本地 `.env` 填写本项目使用的密钥：

```dotenv
AGENTOS_API_KEY=your-deepseek-api-key
AGENTOS_MODEL=deepseek-flash
```

也可以通过 `AGENTOS_API_KEY` 环境变量提供密钥。`.env`、数据库、任务工作区、前端构建产物和测试输出均被 Git 忽略。

首次启动或修改前端界面后，先在 `frontend/` 构建静态资源至 `src/agentos/static/`，再启动后端服务（开发调试也可运行 `npm run dev` 并代理 `/api` 至 8000 端口）：

```bash
cd frontend
npm install
npm run build
cd ..
uv run uvicorn agentos.api:app --host 127.0.0.1 --port 8000
```

打开 [运行操作台](http://127.0.0.1:8000)，接口定义见 [FastAPI 文档](http://127.0.0.1:8000/docs)。应用面向本机单用户使用，使用一个服务进程；同一数据目录的第二个进程会被独占锁拒绝。

## 完整演示

1. 点击“新建任务”，使用默认资料整理任务。系统为任务复制一份固定的演示资料。
2. Agent 询问清理范围时，选择或输入：仅处理 `tmp/` 下的 `.log` 和 `.tmp` 文件，移入 `.trash/`。
3. 运行中追加：保留 `archive/` 归档目录，报告新增依赖分析。
4. 点击“停止运行”。状态由“正在停止”变为“已停止”后，可刷新页面，再点击“继续运行”。
5. 在“工作区文件”中预览 Markdown，打开 PDF，检查归档目录与清理结果；在事件记录中查看工具操作与要求生效时间。

Stop 在安全边界生效，当前模型请求或文件操作可能先完成。Continue 复用保存的状态。Steer 在后续模型决策前生效，已开始的文件操作不会被撤销。清理通过移动至 `.trash/` 实现。

新建任务即获得全新的演示目录，不影响旧任务。运行资料位于 `data/workspaces/<task-id>/`。本原型的输入是固定演示资料副本，可在 `src/agentos/demo.py` 维护该资料集。

## 验证

默认验证不调用外部模型：

```bash
uv run ruff check .
uv run pytest -q
uv run python scripts/fault_injection.py --repeats 3 --output test-results/fault-injection
uv run python scripts/browser_regression.py --output test-results/browser-regression
uv run python scripts/plot_evidence.py
```

故障实验会强制终止独立测试子进程并使用原检查点恢复，保留 SQLite、文件指纹和进程外文件变化记录。浏览器回归自行启动独立服务，使用确定性流式模型，验证 SSE 重连、任务切换、控制操作及桌面/窄屏预览。重复执行时使用新的输出目录。

以下脚本实际调用配置的 DeepSeek API，会消耗 Token，执行前确认调用规模与预算。前两个要求服务已经启动；对照脚本自行建立独立的数据目录。

```bash
uv run python scripts/live_demo.py
uv run playwright install chromium
uv run python scripts/browser_smoke.py
uv run python scripts/compare.py --trials 3 --budget-usd 2 --output test-results/comparison-current.json
```

- `live_demo.py`：通过 HTTP 执行澄清、Steer、文件操作后停止、继续和报告检查。
- `browser_smoke.py`：通过真实浏览器操作上述控件，验证刷新恢复、文本预览、PDF、明确需求与窄屏布局。
- `compare.py`：三类任务各三对，交替两组执行顺序，在指定日志移动完成后干预；基础组取消执行并用新线程重新提交目标和新增要求，增强组保留检查点继续。每次保存成功、失败、用量缺失、产物检查和重复操作指标。

计费演示可使用共享预算服务，与对照脚本共用同一个账本：

```bash
EXPERIMENT_BUDGET_FILE=test-results/live-budget.sqlite EXPERIMENT_BUDGET_USD=2 \
EXPERIMENT_DATA_DIR=test-results/live-data \
uv run uvicorn scripts.experiment_budget:create_live_app --factory --host 127.0.0.1 --port 8000
```

预算按峰时、未命中缓存价格保守预留，默认关闭隐式重试；它是本地实验限额，实际费用以提供方账单为准。实验协议、指标口径与复现命令见[验证计划](docs/verification-plan.md)。

验证结果与截图写入 `test-results/`。实际测量结果及覆盖范围见 [验证记录](docs/validation.md)。

## 目录与职责

```text
frontend/         Vue 3 + TypeScript + Element Plus 前端源码
src/agentos/
  api.py          FastAPI 接口与应用生命周期
  runtime.py      LangChain 中间件与运行控制
  store.py        任务、事件、要求和操作记录
  workspace.py    工作区隔离与文件副作用恢复
  tools.py        文件、检索、报告和澄清工具
  demo.py         固定演示资料
  static/         构建输出的 Web 操作台静态资源
tests/            真实 LangGraph/SQLite 的确定性测试
scripts/          进程故障、浏览器回归、真实模型对照与证据图表
docs/             选题报告、需求、架构、验证计划与记录、汇报方案
```

[需求规格](docs/srs.md)定义验收行为；[架构与调研](docs/architecture.md)解释框架复用、职责边界和恢复语义。完整数据库结构由存储模块和 LangGraph checkpointer 管理，具体 API 由 FastAPI 自动生成。

[验证计划](docs/verification-plan.md)列出控制冲突、文件恢复与真实任务对照的验收方法。[汇报方案](docs/presentation.md)提供八分钟演示安排和问答提纲。

运行 `uv run python scripts/export_openapi.py` 可更新 [OpenAPI 文件](docs/openapi.yaml)。
