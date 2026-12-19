# 报告样例

以下文件保留模型生成的 Markdown 和同次运行的 PDF。归档文件名用于区分模型与任务，导入后恢复工作区原名。

## DeepSeek 三轮会话

会话 `79860912` 整理校园设备借用系统的项目资料。第二轮只追问版本依据，第三轮在原报告末尾追加“版本核对”。

| 轮次 | 正文 | 下载 | 核对内容 |
| --- | --- | --- | --- |
| 第 1 轮 | [Markdown](deepseek/turn-1.md) | [PDF · 6 页](deepseek/turn-1.pdf) | 依赖清单、归档和清理范围 |
| 第 3 轮 | [Markdown](deepseek/turn-3.md) | [PDF · 7 页](deepseek/turn-3.pdf) | 第 6 节引用前后端清单并说明版本范围 |

## 其他任务

| 任务 | 正文 | 下载 | 来源 |
| --- | --- | --- | --- |
| 增加依赖分析 | [Markdown](deepseek/dependencies.md) | [PDF](deepseek/dependencies.pdf) | DeepSeek · `93e65b` |
| 保留草稿 | [Markdown](deepseek/preserve-draft.md) | [PDF](deepseek/preserve-draft.pdf) | DeepSeek · `e5192b` |
| 用预约流程和风险替换依赖分析 | [Markdown](deepseek/replace-section.md) | [PDF](deepseek/replace-section.pdf) | DeepSeek · `68fe27` |
| 整理项目资料 | [Markdown](gpt-5.5/project-report.md) | [PDF](gpt-5.5/project-report.pdf) | GPT-5.5 · `fd80ce` |
| 整理项目资料 | [Markdown](gpt-4.1-mini/project-report.md) | [PDF](gpt-4.1-mini/project-report.pdf) | GPT-4.1 mini · `9cab57` |
| 保留草稿失败 | [Markdown](gpt-4.1-mini/draft-failure.md) | [PDF](gpt-4.1-mini/draft-failure.pdf) | GPT-4.1 mini · `87dab307` |

前三项对应 [DeepSeek 同步检查点实验](../../experiments/deepseek/sync.json)各场景的第 1 对继续组。两份 GPT 资料整理报告来自浏览器会话。

### 报告生成了，为什么任务仍然失败？

[GPT-4.1 mini 第二批](../../experiments/gpt-4.1-mini/ordered.json)的 `preserve_draft` 第 2 对重新提交组收到了“保留草稿”的新要求。[指令、操作记录和文件清单](gpt-4.1-mini/draft-failure.json)显示 `tmp/notes.tmp` 仍被移至 `.trash/notes.tmp`。两份报告均可读，草稿原位保留检查失败。此例单独归档，不计入可导入的 11 条会话。
