# AgentOS 架构与技术调研

版本：1.1，2026-12-02。

## 技术选择

采用单进程 FastAPI 应用，静态 Web 界面与 API 同源部署。前端源码在 `frontend/` 中基于 Vue 3、TypeScript、Vite 与 Element Plus 构建，产物输出至后端静态目录。Python 3.13，依赖由 uv.lock 锁定。LangChain `create_agent` 提供模型与工具循环，其底层 LangGraph 使用 SQLite checkpointer。DeepSeek 通过兼容 OpenAI 的 Chat Completions 接口接入；模型名称由配置指定，关闭 thinking 简化工具消息兼容。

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
  Agent --> Model[DeepSeek]
  Agent --> Tools[受控文件与报告工具]
  Runs --> Store[任务与事件存储]
  Agent --> Checkpoint[LangGraph SQLite 检查点]
  Tools --> Store
  Tools --> Workspace[任务隔离工作区]
```

运行服务唯一管理任务状态、执行者及控制请求；存储模块统一写入应用表；LangGraph 独立管理检查点表。文件工具唯一修改任务工作区。HTTP 层执行输入校验并调用服务，不承担运行调度或文件整理逻辑。

## 状态与执行边界

```mermaid
stateDiagram-v2
  [*] --> running
  running --> stopping: Stop
  stopping --> stopped: 安全边界
  stopped --> running: Continue
  running --> waiting: AskUser
  waiting --> running: 回答
  running --> completed: 完成
  running --> failed: 错误
  failed --> running: 重试
```

每个任务只有一个异步执行者，控制接口在同一事件循环中串行修改状态。模型前置节点检查 Stop 并注入 Steer；工具包装器在取得任务级锁后检查 Stop 和待生效要求。工具串行执行，避免文件写入冲突。Stop 使用 LangGraph interrupt 保存执行位置；AskUser 使用结构化 interrupt 负载并按中断 ID 回答。同一决策批次包含 AskUser 时，其余工具返回未执行结果，等待答案后重新决策。

Steer 使用独立消息 ID；检查点保存已注入 ID，数据库保存接收和生效时间。恢复时使用消息 ID 去重，不能因数据库先记录了生效而漏掉检查点尚未保存的要求。模型调用期间收到的 Steer 会使旧决策中尚未开始的工具返回跳过结果，随后重新决策。

运行服务在图执行结束后再次检查未注入要求，只有没有待处理要求时才标记完成。最终检查点读取期间收到的 Steer 会在原线程启动新一轮决策；同时收到 Stop 时先暂停，继续后处理新增要求。

服务启动将遗留 running/stopping 标为 stopped；Continue 从同一 thread_id 恢复。等待用户的问题由检查点重建。进程内执行锁只适用于单个服务进程，启动时使用独占文件锁阻止同一数据目录被多个进程同时运行。

## 文件副作用恢复

副作用以 `(任务 ID, 工具调用 ID)` 唯一标识。执行前写入 prepared 记录与预期文件指纹，执行后保存结果。重放时先检查目标是否已满足预期；已满足则复用结果，未完成则核对初始指纹后执行。已完成记录再次执行时返回历史结果，防止旧步骤覆盖后续合法修改。工作区只允许本服务管理；对于 prepared 状态且文件与前后指纹均不匹配的情形报告冲突。

写入采用同目录临时文件与原子替换；移动调用 shutil.move；PDF 由 Markdown 转换、nh3 清理 HTML 后交给 WeasyPrint。PDF 渲染在线程中执行，应用事件循环可继续接收控制请求；文件提交与操作记录在安全边界完成。PDF 禁止外部资源获取，资料文本作为不可信内容处理，不作为执行指令。报告和资料可通过受限下载接口读取。

## 观测与测试

SQLite 保存状态迁移、模型调用耗时与 Token、工具开始/结束、Steer 接收/生效、问题与答案、错误。界面轮询增量事件，刷新页面后可恢复查看。测试使用模拟聊天模型与可控慢速工具，仍运行真实 LangGraph 与 SQLite；端到端测试使用真实 HTTP 服务和 DeepSeek。
