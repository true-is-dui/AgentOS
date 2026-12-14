import asyncio
import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from pydantic import Field

from agentos.config import Settings
from agentos.runtime import RunService
from agentos.store import Store


class ScriptedModel(BaseChatModel):
    responses: list = Field(default_factory=list)
    seen: list = Field(default_factory=list)

    @property
    def _llm_type(self):
        return "scripted-test"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, **kwargs):
        raise NotImplementedError

    async def _agenerate(self, messages, **kwargs):
        self.seen.append(list(messages))
        response = self.responses.pop(0)
        if callable(response):
            response = await response(messages)
        return ChatResult(generations=[ChatGeneration(message=response)])


def call(name, args=None, call_id="call-1"):
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args or {}, "id": call_id, "type": "tool_call"}],
    )


@asynccontextmanager
async def service_at(path, model, tools=None):
    path.mkdir(parents=True, exist_ok=True)
    settings = Settings(data_dir=path, _env_file=None)
    store = Store(path / "tasks.sqlite")
    async with AsyncSqliteSaver.from_conn_string(str(path / "checkpoints.sqlite")) as saver:
        await saver.setup()
        kwargs = {"tool_factory": tools} if tools else {}
        service = RunService(settings, store, saver, lambda: model, **kwargs)
        await service.recover()
        try:
            yield service
        finally:
            await service.close()
            if evidence := os.environ.get("AGENTOS_EVIDENCE_DIR"):
                output = Path(evidence)
                output.mkdir(parents=True, exist_ok=True)
                for task in store.tasks():
                    detail = await service.detail(task["id"])
                    inputs = [
                        [message.model_dump(mode="json") for message in messages]
                        for messages in getattr(model, "seen", [])
                    ]
                    (output / f"{task['id']}-{time.time_ns()}.json").write_text(
                        json.dumps(
                            {
                                "fixture": str(path),
                                "mode": "deterministic-model",
                                "detail": detail,
                                "model_inputs": inputs,
                            },
                            ensure_ascii=False,
                            indent=2,
                        )
                    )
            store.close()


async def settled(service, task_id):
    await asyncio.wait_for(asyncio.shield(service.workers[task_id]), 10)
    return await service.detail(task_id)
