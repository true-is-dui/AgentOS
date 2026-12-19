# AgentOS

[技术报告](docs/report/AgentOS-技术报告.pdf) · [汇报 PPT](docs/presentation/AgentOS-期末汇报.pdf) · [实验数据](experiments/README.md) · [演示会话](examples/README.md)

基于 LangGraph 的交互式 Agent 运行管理原型。以[选题报告《2026OS实验课大作业 誓死相信软工》](<docs/course/2026OS实验课大作业 誓死相信软工.pdf>)为需求依据，支持资料检索与整理、Stop/Continue、运行中追加要求（Steer）、主动澄清（AskUser），以及 Markdown/PDF 报告生成。

在本地用浏览器打开[汇报网页](docs/presentation/index.html)。带到教室放映时，可按[打包说明](docs/presentation/presentation.md#课堂放映)生成单个离线 HTML 文件。按 `F` 全屏，按 `N` 查看讲稿。

## 启动

环境：Linux 或 WSL、Python 3.13、[uv](https://docs.astral.sh/uv/)、Node.js（用于构建前端）、ripgrep，以及 WeasyPrint 所需的 Pango、HarfBuzz 和中文字体。Ubuntu 可安装：

```bash
sudo apt-get install ripgrep libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-noto-cjk
uv sync --frozen
cp -n .env.example .env
```

### 选择供应商和模型

编辑本地 `.env` 后重启服务。下例默认使用 OpenAI，按需填写各自的密钥。切换默认供应商只需修改 `AGENTOS_PROVIDER` 为 `openai` 或 `deepseek`。原有三个 DeepSeek 配置项继续有效，省略供应商时默认 DeepSeek。

```dotenv
AGENTOS_PROVIDER=openai
AGENTOS_OPENAI_API_KEY=
AGENTOS_OPENAI_MODEL=gpt-4.1-mini
AGENTOS_OPENAI_BASE_URL=https://api.openai.com/v1
AGENTOS_API_KEY=
AGENTOS_MODEL=deepseek-flash
AGENTOS_BASE_URL=https://api.deepseek.com
AGENTOS_EXTRA_MODELS=[]
```

- 在“新建会话”中选择已配置密钥的供应商和模型。可以自行输入目标，也可以选用示例并编辑。点击输入框右下角的发送箭头或按 Enter 提交任务。可在 `AGENTOS_EXTRA_MODELS` 填写 JSON 数组，例如 `[{"provider":"openai","model":"gpt-5.5"}]`，同一供应商共用地址和密钥。模型须支持 Chat Completions、流式输出及工具调用。
- API 客户端可从 `GET /api/config` 的 `choices` 选择一项，作为 `POST /api/tasks` 请求中的 `selection`，与 `goal` 一起提交。省略时采用服务端默认值。
- 任务详情显示绑定的供应商和请求模型。后续轮次、继续、回答和重试沿用原配置。更换主模型后，可将旧名称放入附加列表。若地址改变或密钥缺失，恢复原地址或配置有效密钥后重启。旧库未记录模型的任务可查看，需新建会话重新执行。
- 可用同名环境变量覆盖配置。`.env`、数据库、任务工作区、前端构建产物和测试输出均被 Git 忽略。

### 导入示例会话（可选）

首次启动服务前运行 `uv run python scripts/import_examples.py`，可在侧栏查看 11 条真实会话。导入和浏览无需密钥。已有会话时请按[独立目录导入说明](examples/README.md#导入)操作。仅需复核实验数字时，运行 `python3 scripts/summarize_archive.py`。

### 构建和运行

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

1. 点击“新建会话”，选择“整理并生成报告”示例，检查输入框右下角的模型，点击发送箭头。系统为任务复制一份固定的演示资料。
2. Agent 询问清理范围时，选择或输入：仅处理 `tmp/` 下的 `.log` 和 `.tmp` 文件，移入 `.trash/`。
3. 运行中追加：保留 `archive/` 归档目录，报告新增依赖分析。
4. 点击输入框右下角的停止键。状态由“正在停止”变为“已停止”后，可刷新页面，再点击“继续运行”。
5. 在会话末尾预览或下载 Markdown 和 PDF。追加要求下方显示接收与生效时间。点击右上角“工作区”，在“文件”中检查归档和清理结果，在“运行记录”中查看文件操作和事件。
6. 完成后在底部直接追问“报告中选用 FastAPI 的依据是什么？”，再发送“把这段依据补进原报告，同步更新 PDF”。每次发送开启下一轮，沿用原对话、模型和工作区。运行记录可以按轮次筛选，文件预览和下载始终读取最新版本。

Stop 取消本地模型等待，已经开始的文件操作允许完成。Continue 从完整检查点恢复，重新请求尚未完成的模型响应。每次模型决策最多执行一项文件修改。Steer 在后续模型决策前生效，已开始的文件操作不会被撤销。清理通过移动至 `.trash/` 实现。

拖动左侧栏右边缘可调节宽度，浏览器会记住设置。双击边缘恢复默认宽度。点击侧栏顶部的放大镜或按 Ctrl / ⌘ + K 可搜索任务目标、模型或状态，按 Esc 退出搜索。在会话输入框中，Enter 发送，Shift + Enter 换行。

鼠标悬停在会话上，点击右侧的删除图标并确认，会永久删除该会话的全部轮次、运行记录、检查点和工作区文件。正在执行的会话需先停止。

每个新会话都有独立的演示目录。运行资料位于 `data/workspaces/<task-id>/`。本原型的输入是固定演示资料副本，可在 `src/agentos/demo.py` 维护该资料集。

## 验证

默认验证不调用外部模型：

```bash
uv run ruff check .
uv run pytest -q
uv run python scripts/fault_injection.py --repeats 3 --output test-results/fault-injection
uv run python scripts/browser_regression.py --output test-results/browser-regression
uv run python scripts/plot_evidence.py
```

故障实验会强制终止独立测试子进程并使用原检查点恢复，保留 SQLite、文件指纹和进程外文件变化记录。浏览器回归自行启动独立服务，使用确定性流式模型，验证 SSE 重连、会话切换、多轮追问与报告改写、控制操作及桌面/窄屏预览。重复执行时使用新的输出目录。

真实模型实验单独执行。先确认所选项目的额度。以下示例使用 GPT-4.1-mini，仅记录返回用量。实验服务只开放默认模型，每个执行轮次最多 24 次已返回调用，关闭隐式重试。先在独立终端启动实验服务。

```bash
AGENTOS_PROVIDER=openai AGENTOS_OPENAI_MODEL=gpt-4.1-mini EXPERIMENT_DATA_DIR=test-results/run/live \
uv run uvicorn scripts.experiment_budget:create_live_app --factory --host 127.0.0.1 --port 8031
```

另开终端执行。每批使用新目录，避免覆盖原始证据。

```bash
uv run playwright install chromium
uv run python scripts/live_demo.py --url http://127.0.0.1:8031 --output test-results/run/live-demo.json
uv run python scripts/browser_smoke.py --url http://127.0.0.1:8031 --output test-results/run/browser
AGENTOS_PROVIDER=openai AGENTOS_OPENAI_MODEL=gpt-4.1-mini AGENTOS_DATA_DIR=test-results/run \
uv run python scripts/compare.py --trials 3 --output test-results/run/comparison.json
uv run python scripts/plot_evidence.py --comparison test-results/run/comparison.json --output test-results/run/figures
```

HTTP 演示在移动文件后停止并继续。浏览器脚本验证澄清、刷新、SSE 增量、报告预览、下载和窄屏布局。对照脚本自行建立独立工作区，每次运行后保存结果。若有未通过项，整批结束后返回非零退出码，仍可从结果文件生成图表。

官方 GPT-5.5 实验需在服务和对照脚本中指定同一美元预算与账本。官方 DeepSeek Flash 的实验预算需另行批准，参数及复核方法见[验证计划](docs/verification-plan.md)。GPT-5.5 实验中两组各通过 9/9，继续组在 7 对中干预后耗时更短，中位差为 −8.558 秒。GPT-4.1-mini 的两批记录单独保留。

验证结果与截图写入 `test-results/`。实际测量结果及覆盖范围见 [验证记录](docs/validation.md)。

## 目录与职责

```text
frontend/         Vue 3 + TypeScript + Element Plus 前端源码
src/agentos/
  api.py          FastAPI 接口与应用生命周期
  runtime.py      LangChain 中间件与运行控制
  store.py        会话、轮次、事件、要求和操作记录
  workspace.py    工作区隔离与文件副作用恢复
  tools.py        文件、检索、报告和澄清工具
  demo.py         固定演示资料
  static/         构建输出的 Web 操作台静态资源
tests/            真实 LangGraph/SQLite 的确定性测试
experiments/      正式配对数据、故障试验与统计图
examples/         可导入会话和报告样例
scripts/          进程故障、浏览器回归、真实模型对照与证据图表
docs/             需求、架构、API、验证计划与记录
  course/         原始选题报告
  report/         技术报告及 HTML 源文件
  presentation/   汇报网页源码与素材、投影备用 PDF 和汇报提纲
```

[需求规格](docs/srs.md)定义验收行为；[架构与调研](docs/architecture.md)解释框架复用、职责边界和恢复语义。完整数据库结构由存储模块和 LangGraph checkpointer 管理，具体 API 由 FastAPI 自动生成。

[验证计划](docs/verification-plan.md)列出控制冲突、文件恢复与真实任务对照的验收方法。[验证记录](docs/validation.md)汇总测试结果和覆盖范围。[汇报提纲](docs/presentation/presentation.md)列出八分钟汇报安排和答疑材料。

运行 `uv run python scripts/export_openapi.py` 可更新 [OpenAPI 文件](docs/openapi.yaml)。
