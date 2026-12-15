"""仅供本地浏览器回归使用的确定性模型服务，不调用外部 API。"""

import asyncio
import os
from pathlib import Path

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.outputs import ChatGenerationChunk
from pydantic import SecretStr

from agentos.api import create_app
from agentos.config import Settings


class BrowserModel(BaseChatModel):
    step: int = 0

    @property
    def _llm_type(self):
        return "browser-fixture"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, **kwargs):
        raise NotImplementedError

    async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
        latest = messages[-1]
        if latest.type == "human" and latest.content == "报告依据是什么？":
            assert "确定性浏览器回归完成" in messages[-2].content
            yield ChatGenerationChunk(message=AIMessageChunk(content="依据是项目说明和依赖清单。"))
            return
        if latest.type == "human" and latest.content == "把依据补进报告":
            assert messages[-2].content == "依据是项目说明和依赖清单。"
            message = AIMessageChunk(
                content="",
                tool_calls=[
                    {
                        "name": "write_file",
                        "id": "browser-4",
                        "args": {
                            "path": "reports/report.md",
                            "content": "# 中文报告\n\n依赖分析依据为项目说明和依赖清单。",
                        },
                    }
                ],
            )
            yield ChatGenerationChunk(message=message)
            return
        if latest.type == "tool" and messages[-3].content == "把依据补进报告":
            assert latest.status == "success"
            yield ChatGenerationChunk(message=AIMessageChunk(content="已更新报告。"))
            return
        explicit = "明确读取" in str(messages[1].content)
        steps = [
            (
                "ask_user",
                {
                    "question": "清理哪些文件？",
                    "options": ["仅 tmp", "保留全部"],
                    "recommended": "仅 tmp",
                },
            ),
            ("read_file", {"path": "README.md"}),
            ("move_file", {"source": "tmp/debug.log", "destination": ".trash/debug.log"}),
            ("move_file", {"source": "tmp/notes.tmp", "destination": ".trash/notes.tmp"}),
            (
                "write_file",
                {
                    "path": "reports/report.md",
                    "content": "# 中文报告\n\n## 依赖分析\nFastAPI 与 Vue。\n\n来源：README.md",
                },
            ),
            ("render_pdf", {"source": "reports/report.md", "destination": "reports/report.pdf"}),
        ]
        if explicit:
            steps = [("read_file", {"path": "README.md"})]
        index = self.step
        self.step += 1
        if not explicit and index == 1:
            yield ChatGenerationChunk(message=AIMessageChunk(content="未完成的临时响应"))
            await asyncio.Event().wait()
        if index < len(steps):
            name, args = steps[index]
            message = AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": name,
                        "args": args,
                        "id": f"browser-{index}",
                    }
                ],
            )
            yield ChatGenerationChunk(
                message=AIMessageChunk(content="", tool_calls=message.tool_calls)
            )
        else:
            for text in ["确定性", "浏览器", "回归完成", "。工作区说明见 `README.md`。"]:
                yield ChatGenerationChunk(message=AIMessageChunk(content=text))
                await asyncio.sleep(0.08)


app = create_app(
    Settings(
        data_dir=Path(os.environ["BROWSER_DATA"]),
        api_key=SecretStr("fixture-only"),
        openai_api_key=SecretStr("fixture-only"),
        _env_file=None,
    ),
    BrowserModel,
)


@app.post("/test/disconnect")
async def disconnect_streams(scope: str = "task"):
    service = app.state.service
    groups = list(service.task_subscribers.values())
    if scope == "all":
        groups.append(service.global_subscribers)
    for subscribers in groups:
        for subscriber in list(subscribers):
            subscriber.close()
    return {"disconnected": True}
