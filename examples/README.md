# 真实会话与报告

11 条会话来自本地操作台和真实模型实验，共 13 轮。可以直接打开 [Markdown 与 PDF 报告](reports/README.md)，也可以把会话导入本地操作台，查看原始指令、澄清回答、停止和继续时间、追加要求、文件操作及工作区。

## 导入

按[启动说明](../README.md#启动)安装依赖并构建前端。首次启动服务前，在仓库根目录运行以下命令。默认写入 `AGENTOS_DATA_DIR` 指定的目录，未配置时使用 `data/`。

```bash
uv run python scripts/import_examples.py
uv run uvicorn agentos.api:app --host 127.0.0.1 --port 8000
```

已有本地历史时，使用独立目录。脚本仅接受空目录或尚未创建的目录，重复执行会拒绝写入。切换数据目录前先停止正在运行的服务。

```bash
uv run python scripts/import_examples.py --data-dir data/examples
AGENTOS_DATA_DIR=data/examples uv run uvicorn agentos.api:app --host 127.0.0.1 --port 8000
```

打开[运行操作台](http://127.0.0.1:8000/)，在侧栏按 `Ctrl K` 搜索“版本核对”。导入、查看、搜索与下载均无需模型密钥。

## 会话索引

| 会话 | 模型 | 适合核对的内容 |
| --- | --- | --- |
| [设备借用报告 · 三轮修订](conversations/deepseek-three-turns.json) | DeepSeek Flash | 先澄清清理范围，再追加依赖分析。第二轮追问，第三轮修改同名报告 |
| [清理时保留草稿](conversations/deepseek-preserve-draft.json) | DeepSeek Flash | 日志已经移动，草稿仍在 `tmp/` |
| [追加前后端依赖分析](conversations/deepseek-dependencies.json) | DeepSeek Flash | 追加要求进入模型上下文后的报告内容 |
| [用预约流程替换依赖分析](conversations/deepseek-replace-section.json) | DeepSeek Flash | 后续要求替换原章节 |
| [只读检索](conversations/deepseek-read-only.json) | DeepSeek Flash | 明确请求下的检索与读取 |
| [资料整理](conversations/gpt-5.5-project-report.json) | GPT-5.5 | 停止、继续与双格式报告 |
| [只读检索](conversations/gpt-5.5-read-only.json) | GPT-5.5 | 只读任务的运行记录 |
| [资料整理](conversations/gpt-4.1-mini-project-report.json) | GPT-4.1 mini | 清理文件与报告生成 |
| [只读检索](conversations/gpt-4.1-mini-read-only.json) | GPT-4.1 mini | 只读任务的运行记录 |
| [追问单校区限制](conversations/gpt-4.1-mini-single-campus.json) | GPT-4.1 mini | 停止后补充要求，恢复时沿用原模型 |
| [预约检索与资料整理](conversations/gpt-4.1-mini-stopped.json) | GPT-4.1 mini | 唯一处于已停止状态的会话，可检查恢复入口 |

## 恢复范围

- 每份 JSON 包含原会话 ID、各轮目标、事件、操作、用量、最新 LangGraph 检查点与待处理写入。导入脚本据此重建 SQLite 库。历史中间检查点未归档，不能回退到任意一步。
- `files` 以工作区相对路径记录 SHA-256，空目录标为 `null`。文件内容来自[固定资料](../src/agentos/demo.py)和[报告样例](reports/README.md)。导入时按指纹匹配，缺失时中止。工作区保留最后一版文件，首轮原报告可在样例目录查看。
- 导入后可在已完成会话追问，或继续已停止会话。这些操作会发起真实模型请求，需配置原供应商、接口地址和模型。多个 OpenAI 模型可以通过 `AGENTOS_EXTRA_MODELS` 一起配置，见[模型配置](../README.md#选择供应商和模型)。
