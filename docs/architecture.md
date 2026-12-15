# AgentOS 架构与技术调研

版本：1.5，2026-12-15。

## 技术选择

采用单进程 FastAPI 应用，静态 Web 界面与 API 同源部署。前端源码在 `frontend/` 中基于 Vue 3、TypeScript、Vite 与 Element Plus 构建，产物输出至后端静态目录。Python 3.13，依赖由 uv.lock 锁定。LangChain `create_agent` 提供模型与工具循环，其底层 LangGraph 使用 SQLite checkpointer。模型适配采用 LangChain ChatOpenAI，通过 Chat Completions 接入 OpenAI 和 DeepSeek。

| 能力 | 复用组件 | 项目负责的边界 |
| --- | --- | --- |
| Agent 决策与工具循环 | LangChain create_agent | 系统提示词、工具集合 |
| 检查点与人工暂停 | LangGraph AsyncSqliteSaver、interrupt、Command | 任务状态与中断映射 |
| HTTP 与输入验证 | FastAPI、Pydantic | 创建、查询、停止、继续、追加要求、回答 |
| 文件与检索 | Python pathlib、shutil、ripgrep | 工作区限制、操作记录与恢复核对 |
| 报告生成 | Python Markdown、nh3、WeasyPrint | HTML 清理、受控输出路径、排版与文件记录 |
| 界面 | Vue 3、TypeScript、Vite、Element Plus | 任务操作、对话与问题、事件、文件预览 |

查询官方文档确认：[LangChain middleware](https://docs.langchain.com/oss/python/langchain/middleware/custom) 可在模型和工具调用前后扩展行为；[LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) 使用检查点与恢复值暂停并重放节点；[checkpointers](https://docs.langchain.com/oss/python/langgraph/persistence) 保存线程执行状态；[DeepSeek 工具调用](https://api-docs.deepseek.com/guides/tool_calls/) 要求工具响应与调用 ID 一一对应。因此追加要求通过模型前置中间件注入，跳过的旧工具仍返回对应 ToolMessage。

## 职责与依赖

```mermaid
flowchart LR
  Web[Web 操作台] --> API[FastAPI 接口]
  API --> Runs[运行服务]
  Runs --> Agent[LangChain Agent 与控制中间件]
  Agent --> Model[OpenAI 或 DeepSeek]
  Agent --> Tools[受控文件与报告工具]
  Runs --> Store[任务与事件存储]
  Agent --> Checkpoint[LangGraph SQLite 检查点]
  Tools --> Store
  Tools --> Workspace[任务隔离工作区]
```

运行服务唯一管理任务状态、执行者及控制请求；存储模块统一写入应用表；LangGraph 独立管理检查点表。文件工具唯一修改任务工作区。HTTP 层执行输入校验并调用服务，不承担运行调度或文件整理逻辑。

## 模型绑定与恢复

服务端为两个供应商分别维护地址、密钥和主模型，附加模型共用所属供应商的连接配置。配置接口只返回默认选择、可选组合、配置状态和演示目标。创建请求从这些组合中选择，运行服务校验后将供应商、请求模型和规范化地址的 SHA-256 指纹一同写入任务表。密钥不进入任务和检查点。

运行服务按任务构建 Agent。首次构建及重启后恢复时，核对该任务的选择、地址指纹与当前可用配置。冲突时在接收答案或改变运行状态前返回 HTTP 409。旧表增加可空字段，原值未知的任务不能继续执行。更换密钥后可继续使用相同接口。供应商可能更新模型别名指向，调用结束事件另存响应模型名，要求固定版本时应配置带版本的模型名。

两种接口都启用流式用量返回，单次输出上限 6,000 Token。DeepSeek 请求指定温度 0 并关闭 thinking，OpenAI 使用模型默认采样参数。模型调用共享同一套工具和中间件。

## 状态与执行边界

```mermaid
stateDiagram-v2
  [*] --> running
  running --> stopping: Stop
  stopping --> stopped: 安全边界
  stopped --> running: Continue
  stopped --> waiting: Continue 后发布保留的问题
  running --> waiting: AskUser
  waiting --> running: 回答
  running --> completed: 完成
  running --> failed: 错误
  failed --> running: 重试
```

### 同一任务的控制顺序

运行服务为每个任务维护一个执行者。Stop、Steer、回答和继续请求串行更新控制状态。工具包装器按任务加锁，同批文件修改只允许模型声明的第一项执行。其余修改按调用 ID 返回未执行的 ToolMessage，记录 write_order，交给后续模型决策。框架调度和取锁先后不改变这一选择。模型推理和异步工具执行期间仍可接收控制请求。服务在[需求规格](srs.md)规定的安全边界重新读取状态，依次处理以下情况。

1. **停止请求**。保存当前执行位置，暂停后保留待处理要求。Continue 恢复原线程，重新检查待处理要求后再推进旧决策。
2. **未注入的要求**。按接收顺序将新增要求放入下一次模型输入。对于已经生成但尚未执行的旧调用，按调用 ID 返回带有跳过原因的工具结果，包含未发布的 AskUser。运行中的工具可完成，随后同批工具逐个检查。
3. **需要澄清的决策**。同一批次包含提问时，跳过其他工具。问题随检查点持久化，服务发布当前问题并进入等待。用户可用自定义回答改变目标。服务校验中断 ID，恢复后将回答和等待期间的追加要求交给模型重新决策。
4. **正常执行或完成**。结束时在读取最终检查点后再次检查控制状态。确认无停止请求和遗漏的指令后才能提交完成状态。

每次模型决策前，运行时提供当前工作区路径列表。路径是资料数据。读取不存在的文件时返回可选路径。模型以普通文字请求确认时，中间件按常见中文确认措辞识别，重新进入模型前置检查。若没有新指令覆盖问题，本轮只提供 ask_user 工具。转换响应缺少唯一的提问调用时记录失败，允许补充要求后继续。此判断可能遗漏其他表达，也可能误判引用的问句。

等待模型响应期间，服务收到 Stop 后取消当前图执行协程。框架结束本地流式请求，运行服务清除临时文字并记录 model_cancelled。继续时从原线程重新推理，若模型节点仍有未注入的要求则先重新经过前置中间件。已返回的决策、工具调用和发布问题仍按安全边界处理。取消本地等待无法确认供应商停止推理，未返回用量单列。

Stop 的暂停位置与 AskUser 的回答位置分开管理。发布问题前由服务和中间件协调控制请求，避免在同一工具节点内按条件插入不同的中断，导致重放时回答错配。问题发布与任务转入等待按同一个状态变更处理。已发布问题使用其原中断 ID 恢复。

停止中断携带对应请求的事件标识，恢复值只能确认该请求；出现新的停止请求时继续暂停。AskUser 固定使用自己的中断位置：服务读取检查点后先判断 Stop，再判断尚未注入的要求，最后发布问题。跳过旧问题时使用内部恢复值生成对应工具结果，并记录跳过原因；该值不作为用户答案。一个决策包含多个提问时只保留首个问题，其余调用均返回跳过结果。

用户答案与转入运行状态由同一应用数据库事务保存。服务在答案已接收、图恢复尚未保存检查点的窗口退出时，Continue 按原中断 ID 恢复已存答案。已完成的中断不再匹配后续问题。

### 恢复与去重

Steer 使用独立消息 ID。检查点保存已注入的 ID，应用数据库保存接收和首次注入时间。若服务在登记注入后、保存检查点前退出，恢复时依据检查点重新构造缺失的输入，用消息 ID 去重。事件时间用于展示，不能单独证明模型已经收到要求。

服务启动将遗留 running/stopping 标为 stopped；Continue 从同一 thread_id 恢复。等待用户的问题由检查点重建。进程内执行锁只适用于单个服务进程，启动时使用独占文件锁阻止同一数据目录被多个进程同时运行。

## 文件副作用恢复

副作用以 `(任务 ID, 工具调用 ID)` 唯一标识。执行前写入 prepared 记录与预期文件指纹，执行后保存结果。重放时先检查目标是否已满足预期；已满足则复用结果，未完成则核对初始指纹后执行。已完成记录再次执行时返回历史结果，防止旧步骤覆盖后续合法修改。工作区只允许本服务管理；对于 prepared 状态且文件与前后指纹均不匹配的情形报告冲突。

写入采用同目录临时文件与原子替换；移动调用 shutil.move；PDF 由 Markdown 转换、nh3 清理 HTML 后交给 WeasyPrint。PDF 渲染在线程中执行，应用事件循环可继续接收控制请求；文件提交与操作记录在安全边界完成。PDF 禁止外部资源获取，资料文本作为不可信内容处理，不作为执行指令。报告和资料可通过受限下载接口读取。

异步 PDF 渲染开始前记录正文和目标指纹，提交前重新核对，防止渲染期间的外部改动被覆盖。prepared 恢复核对将“不存在”与“目录占用”分开。受控工作区的外部冲突检测覆盖已记录的指纹检查边界，不提供任意外部写入者与本服务之间的文件系统锁定协议。

## 观测与测试

SQLite 保存状态迁移、模型调用耗时与原始 Token 用量、工具开始/结束、Steer 接收/生效、问题与答案、错误。缺失用量与零用量分别记录。操作台通过 SSE 订阅任务列表和当前任务，分别接收状态快照与模型输出片段，两条连接分别跟踪健康状态。刷新或重连后以服务端快照恢复界面；旧连接事件不能更新新任务，预览在切换任务时关闭。追加要求草稿按任务存入 sessionStorage。

确定性测试使用模拟聊天模型与可控慢速工具，运行真实 LangGraph 与 SQLite。进程故障实验由父进程 SIGKILL 子进程、重启同一任务，并用 Linux inotify 独立观察文件替换。浏览器回归使用真实 HTTP/SSE 与确定性流式模型；真实模型实验单独执行，限定默认模型并关闭隐式重试。OpenAI 按响应汇总 Token。官方 DeepSeek Flash 实验共享 SQLite 预算记录，以峰时未命中缓存价格预留下一调用，缺失用量保留预留额。
