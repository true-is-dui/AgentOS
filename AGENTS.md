# AgentOS 工程入口

- 需求依据：[原始选题报告](<docs/course/2026OS实验课大作业 誓死相信软工.pdf>)，具体验收条件见 `docs/srs.md`；架构与边界见 `docs/architecture.md`。
- Python 工具链使用 WSL 中的 uv，前端工具链使用 WSL 中的 Node/npm（源码在 `frontend/`，构建输出至 `src/agentos/static/`），Git 使用 WSL Git。
- 运行：`uv run uvicorn agentos.api:app --host 127.0.0.1 --port 8000`。
- 验证：`uv run ruff check .`、`uv run pytest`；真实 DeepSeek 验证单独执行，不进入默认测试。
- 原型只运行一个服务进程。模型凭据通过环境变量或项目本地 `.env` 配置，不提交 `.env`、数据目录和测试输出。
- 运行控制放在服务和 LangChain middleware 中，复用框架 Agent 循环与检查点。文件写入统一经过受控工具与操作记录。
- 提交采用简短中文单行说明，例如 `feat: 实现任务停止与检查点恢复`。
