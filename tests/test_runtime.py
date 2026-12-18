import asyncio

import pytest
from conftest import ScriptedModel, call, service_at, settled
from langchain.tools import tool
from langchain_core.messages import AIMessage

from agentos.domain import Conflict
from agentos.tools import create_tools


@pytest.mark.parametrize("stop,steer", [(True, False), (False, True), (True, True)])
async def test_control_before_question_publication(tmp_path, stop, steer):
    entered, release = asyncio.Event(), asyncio.Event()

    async def delayed_question(messages):
        entered.set()
        await release.wait()
        return call(
            "ask_user",
            {
                "question": "清理范围？",
                "options": ["仅 tmp", "保留全部"],
                "recommended": "仅 tmp",
            },
        )

    model = ScriptedModel(responses=[delayed_question, AIMessage(content="保留全部")])
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("清理资料"))["id"]
        await asyncio.wait_for(entered.wait(), 5)
        if stop:
            service.store.stop(task_id)
        if steer:
            service.store.add_steer(task_id, "取消清理，仅读取资料")
        release.set()
        detail = await settled(service, task_id)
        if stop:
            assert detail["status"] == "stopped"
            assert detail["question"] is None
            await service.continue_task(task_id)
            detail = await settled(service, task_id)
        if steer:
            assert detail["status"] == "completed", detail["error"]
            assert detail["question"] is None
            assert "取消清理" in str(model.seen[-1])
            assert not detail["operations"]
        else:
            assert detail["status"] == "waiting", detail["error"]
            await service.continue_task(task_id, "保留全部", detail["question"]["interrupt_id"])
            assert (await settled(service, task_id))["status"] == "completed"


@pytest.mark.parametrize("stop", [False, True])
async def test_control_during_question_checkpoint_read(tmp_path, stop):
    model = ScriptedModel(
        responses=[
            call(
                "ask_user",
                {
                    "question": "清理范围？",
                    "options": ["仅 tmp", "保留全部"],
                    "recommended": "仅 tmp",
                },
            ),
            AIMessage(content="取消清理"),
        ]
    )
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("清理"))["id"]
        graph = service.graph(task_id)
        original = graph.aget_state
        injected = False

        async def inject(config, **kwargs):
            nonlocal injected
            state = await original(config, **kwargs)
            if state.interrupts and not injected:
                injected = True
                service.store.add_steer(task_id, "取消清理")
                if stop:
                    service.store.stop(task_id)
            return state

        graph.aget_state = inject
        detail = await settled(service, task_id)
        if stop:
            assert detail["status"] == "stopped"
            assert detail["question"] is None
            await service.continue_task(task_id)
            detail = await settled(service, task_id)
        assert detail["status"] == "completed", detail["error"]
        assert "取消清理" in str(model.seen[-1])


async def test_consecutive_steers_arrive_once_in_order(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()
    instructions = ["使用中文报告", "增加依赖分析", "用部署说明替换依赖分析"]

    async def delayed(messages):
        entered.set()
        await release.wait()
        return AIMessage(content="原决策完成")

    async def revised(messages):
        delivered = [m.content for m in messages if m.type == "human"][1:]
        assert delivered == ["追加要求：" + text for text in instructions]
        return call(
            "write_file",
            {
                "path": "reports/report.md",
                "content": "# 中文报告\n## 部署说明\n运行本地服务。",
            },
        )

    model = ScriptedModel(responses=[delayed, revised, AIMessage(content="完成")])
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("生成报告"))["id"]
        await entered.wait()
        for text in instructions:
            service.store.add_steer(task_id, text)
        release.set()
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert len([e for e in done["events"] if e["kind"] == "steer_applied"]) == 3
        report = service.workspace(task_id).read("reports/report.md")
        assert "部署说明" in report and "依赖分析" not in report


async def test_old_answer_cannot_resume_second_question(tmp_path):
    question = {"question": "范围？", "options": ["全部", "仅 tmp"], "recommended": "仅 tmp"}
    model = ScriptedModel(
        responses=[
            call("ask_user", question, "q1"),
            call("ask_user", question, "q2"),
            AIMessage(content="完成"),
        ]
    )
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("整理"))["id"]
        first = (await settled(service, task_id))["question"]["interrupt_id"]
        await service.continue_task(task_id, "仅 tmp", first)
        second = (await settled(service, task_id))["question"]["interrupt_id"]
        assert first != second
        with pytest.raises(Conflict):
            await service.continue_task(task_id, "全部", first)
        await service.continue_task(task_id, "全部", second)
        assert (await settled(service, task_id))["status"] == "completed"


async def test_accepted_answer_survives_restart_before_graph_resume(tmp_path):
    question = {"question": "范围？", "options": ["全部", "仅 tmp"], "recommended": "仅 tmp"}
    async with service_at(tmp_path, ScriptedModel(responses=[call("ask_user", question)])) as s:
        task_id = (await s.create("整理"))["id"]
        waiting = await settled(s, task_id)
        s._launch = lambda *_: None
        await s.continue_task(task_id, "取消清理", waiting["question"]["interrupt_id"])
        s.store.add_steer(task_id, "使用中文")
    model = ScriptedModel(responses=[AIMessage(content="完成")])
    async with service_at(tmp_path, model) as s:
        await s.continue_task(task_id)
        assert (await settled(s, task_id))["status"] == "completed"
        assert any(m.type == "tool" and m.content == "取消清理" for m in model.seen[0])
        assert "使用中文" in str(model.seen[0])


async def test_new_stop_after_continue_is_not_cleared_by_old_resume(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()

    async def delayed(messages):
        entered.set()
        await release.wait()
        return call("write_file", {"path": "report.md", "content": "完成"})

    model = ScriptedModel(responses=[delayed, AIMessage(content="完成")])
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("写报告"))["id"]
        await entered.wait()
        service.store.stop(task_id)
        release.set()
        assert (await settled(service, task_id))["status"] == "stopped"
        await service.continue_task(task_id)
        service.store.stop(task_id)
        again = await settled(service, task_id)
        assert again["status"] == "stopped", again["error"]
        assert not again["operations"]
        await service.continue_task(task_id)
        assert (await settled(service, task_id))["status"] == "completed"


async def test_stop_and_steer_between_two_tools_preserve_only_started_change(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()
    started_sources = []

    def tools(workspace):
        result = create_tools(workspace)
        move = next(t for t in result if t.name == "move_file")
        original = move.coroutine

        async def gated_move(**kwargs):
            value = await original(**kwargs)
            started_sources.append(kwargs["source"])
            entered.set()
            await release.wait()
            return value

        move.coroutine = gated_move
        return result

    batch = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "move_file",
                "args": {"source": "tmp/debug.log", "destination": ".trash/debug.log"},
                "id": "started",
            },
            {
                "name": "move_file",
                "args": {"source": "tmp/notes.tmp", "destination": ".trash/notes.tmp"},
                "id": "unstarted",
            },
        ],
    )
    model = ScriptedModel(responses=[batch, AIMessage(content="保留草稿")])
    async with service_at(tmp_path, model, tools) as service:
        task_id = (await service.create("依次清理日志与草稿"))["id"]
        await asyncio.wait_for(entered.wait(), 5)
        assert started_sources == ["tmp/debug.log"]
        remaining = "tmp/notes.tmp"
        service.store.add_steer(task_id, "保留文件 " + remaining)
        service.stop(task_id)
        release.set()
        stopped = await settled(service, task_id)
        assert stopped["status"] == "stopped"
        assert len(stopped["operations"]) == 1
        await service.continue_task(task_id)
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert service.workspace(task_id).path(remaining).exists()
        assert "保留文件 " + remaining in str(model.seen[-1])
        assert not any(
            e["kind"] == "tool_started" and e["data"]["args"].get("source") == remaining
            for e in done["events"]
        )


async def test_steer_receipt_survives_missing_checkpoint_and_clock_changes(tmp_path, monkeypatch):
    import agentos.store as store_module

    async with service_at(tmp_path, ScriptedModel()) as service:
        service._launch = lambda *_: None
        task_id = (await service.create("生成报告"))["id"]
        for stamp, text in [
            ("2026-12-15T10:00:00+00:00", "使用中文"),
            ("2026-12-15T09:00:00+00:00", "增加部署说明"),
        ]:
            monkeypatch.setattr(store_module, "now", lambda value=stamp: value)
            service.store.add_steer(task_id, text)
        ids = [s["id"] for s in service.store.steers(task_id)]
        service.store.apply_steers(task_id, ids)
    model = ScriptedModel(responses=[AIMessage(content="完成")])
    async with service_at(tmp_path, model) as service:
        await service.continue_task(task_id)
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert [m.content for m in model.seen[0] if m.type == "human"] == [
            "生成报告",
            "追加要求：使用中文",
            "追加要求：增加部署说明",
        ]


async def test_stop_continue_preserves_completed_move(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()

    async def slow_model(messages):
        entered.set()
        await release.wait()
        return call("write_file", {"path": "reports/report.md", "content": "报告"}, "report")

    model = ScriptedModel(
        responses=[
            call(
                "move_file", {"source": "inbox/project.md", "destination": "organized/project.md"}
            ),
            slow_model,
            AIMessage(content="完成"),
        ]
    )
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("整理资料并写报告"))["id"]
        await asyncio.wait_for(entered.wait(), 5)
        service.store.stop(task_id)
        release.set()
        stopped = await settled(service, task_id)
        assert stopped["status"] == "stopped"
        assert not service.workspace(task_id).path("reports/report.md").exists()
        assert len(stopped["operations"]) == 1
        checkpoint = stopped["checkpoint_id"]
        await service.continue_task(task_id)
        with pytest.raises(Conflict):
            await service.continue_task(task_id)
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert len(done["operations"]) == 2
        assert done["checkpoint_id"] != checkpoint
        assert service.workspace(task_id).read("organized/project.md").startswith("# 校园")


async def test_steer_during_model_skips_old_tool_and_changes_next_decision(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()

    async def slow_model(messages):
        entered.set()
        await release.wait()
        return call("move_file", {"source": "archive/decision-2025.md", "destination": "old.md"})

    async def revised_model(messages):
        assert any("保留归档" in str(m.content) for m in messages)
        return call(
            "write_file", {"path": "reports/report.md", "content": "依赖分析：FastAPI"}, "new"
        )

    model = ScriptedModel(responses=[slow_model, revised_model, AIMessage(content="完成")])
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("整理文件"))["id"]
        await asyncio.wait_for(entered.wait(), 5)
        service.store.add_steer(task_id, "保留归档目录，报告新增依赖分析")
        release.set()
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        steer = done["steers"][0]
        assert steer["received_at"] <= steer["applied_at"]
        assert service.workspace(task_id).path("archive/decision-2025.md").exists()
        assert any(e["kind"] == "tool_skipped" for e in done["events"])
        assert "依赖分析" in service.workspace(task_id).read("reports/report.md")


async def test_steer_during_final_response_gets_another_model_turn(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()

    async def delayed_final(messages):
        entered.set()
        await release.wait()
        return AIMessage(content="原任务完成")

    model = ScriptedModel(responses=[delayed_final, AIMessage(content="已按新增要求完成")])
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("分析"))["id"]
        await entered.wait()
        service.store.add_steer(task_id, "增加依赖分析")
        release.set()
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert len(model.seen) == 2
        assert "增加依赖分析" in str(model.seen[-1])


@pytest.mark.parametrize("answer", ["仅 tmp", "只清理 tmp/debug.log，保留其他文件"])
async def test_ask_user_restores_after_service_restart(tmp_path, answer):
    question = {
        "question": "清理哪些文件？",
        "options": ["仅 tmp", "保留全部"],
        "recommended": "仅 tmp",
    }
    model = ScriptedModel(responses=[call("ask_user", question)])
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("清理无用文件"))["id"]
        waiting = await settled(service, task_id)
        assert waiting["status"] == "waiting", waiting["error"]
        interrupt_id = waiting["question"]["interrupt_id"]
    resumed = ScriptedModel(responses=[AIMessage(content="已收到选择")])
    async with service_at(tmp_path, resumed) as service:
        restored = await service.detail(task_id)
        assert restored["question"]["interrupt_id"] == interrupt_id
        with pytest.raises(Conflict):
            await service.continue_task(task_id)
        with pytest.raises(Conflict):
            await service.continue_task(task_id, answer, "outdated")
        await service.continue_task(task_id, answer, interrupt_id)
        with pytest.raises(Conflict):
            await service.continue_task(task_id, answer, interrupt_id)
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert any(m.type == "tool" and m.content == answer for m in resumed.seen[0])


async def test_stop_during_slow_tool_is_safe_and_steer_applies_after_resume(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()

    def tools(workspace):
        @tool
        async def slow_read() -> str:
            """可控慢速读取。"""
            entered.set()
            await release.wait()
            return workspace.read("inbox/project.md")

        return [*create_tools(workspace), slow_read]

    model = ScriptedModel(responses=[call("slow_read"), AIMessage(content="完成")])
    async with service_at(tmp_path, model, tools) as service:
        task_id = (await service.create("明确需求：仅阅读，不清理"))["id"]
        await entered.wait()
        service.stop(task_id)
        service.store.add_steer(task_id, "保留归档")
        assert service.store.task(task_id)["status"] == "stopping"
        release.set()
        assert (await settled(service, task_id))["status"] == "stopped"
        await service.continue_task(task_id)
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert "保留归档" in str(model.seen[-1])
        assert done["question"] is None


async def test_stopped_task_survives_restart(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()

    async def delayed(messages):
        entered.set()
        await release.wait()
        return call("list_files")

    async with service_at(tmp_path, ScriptedModel(responses=[delayed])) as service:
        task_id = (await service.create("列出文件"))["id"]
        await entered.wait()
        service.store.stop(task_id)
        release.set()
        assert (await settled(service, task_id))["status"] == "stopped"
    async with service_at(
        tmp_path, ScriptedModel(responses=[AIMessage(content="完成")])
    ) as service:
        await service.continue_task(task_id)
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]


async def test_question_blocks_other_tools_in_same_batch_and_preserves_answer_with_steer(tmp_path):
    question = {
        "question": "清理哪些文件？",
        "options": ["仅 tmp", "保留全部"],
        "recommended": "仅 tmp",
    }
    batch = AIMessage(
        content="",
        tool_calls=[
            {"name": "ask_user", "args": question, "id": "question"},
            {
                "name": "move_file",
                "args": {"source": "tmp/debug.log", "destination": ".trash/debug.log"},
                "id": "premature",
            },
        ],
    )
    model = ScriptedModel(responses=[batch, AIMessage(content="已保留文件")])
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("清理文件"))["id"]
        waiting = await settled(service, task_id)
        assert waiting["status"] == "waiting", waiting["error"]
        assert service.workspace(task_id).path("tmp/debug.log").exists()
        service.store.add_steer(task_id, "保留归档目录")
        await service.continue_task(task_id, "保留全部", waiting["question"]["interrupt_id"])
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert any(m.type == "tool" and m.content == "保留全部" for m in model.seen[-1])
        assert "保留归档目录" in str(model.seen[-1])
        assert not done["operations"]
        assert any(
            e["kind"] == "tool_skipped"
            and e["data"]["call_id"] == "premature"
            and e["data"]["reason"] == "ask_user"
            for e in done["events"]
        )


@pytest.mark.parametrize("stop", [False, True])
async def test_steer_arriving_during_final_checkpoint_read_is_not_lost(tmp_path, stop):
    model = ScriptedModel(responses=[AIMessage(content="完成"), AIMessage(content="已补充")])
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("整理"))["id"]
        graph = service.graph(task_id)
        original = graph.aget_state
        injected = False

        async def inject_at_completion(config, **kwargs):
            nonlocal injected
            snapshot = await original(config, **kwargs)
            if not injected:
                injected = True
                service.store.add_steer(task_id, "新增依赖分析")
                if stop:
                    service.store.stop(task_id)
            return snapshot

        graph.aget_state = inject_at_completion
        done = await settled(service, task_id)
        if stop:
            assert done["status"] == "stopped"
            await service.continue_task(task_id)
            done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert "新增依赖分析" in str(model.seen[-1])
        assert done["steers"][0]["applied_at"]


async def test_restart_after_move_before_tool_checkpoint_reuses_operation(tmp_path):
    moved = asyncio.Event()

    def delayed_tools(workspace):
        tools = create_tools(workspace)
        move = next(t for t in tools if t.name == "move_file")
        original = move.coroutine

        async def delay_after_commit(**kwargs):
            result = await original(**kwargs)
            moved.set()
            await asyncio.Event().wait()
            return result

        move.coroutine = delay_after_commit
        return tools

    first = ScriptedModel(
        responses=[
            call(
                "move_file",
                {
                    "source": "tmp/debug.log",
                    "destination": ".trash/debug.log",
                },
            )
        ]
    )
    async with service_at(tmp_path, first, delayed_tools) as service:
        task_id = (await service.create("清理指定临时文件"))["id"]
        await asyncio.wait_for(moved.wait(), 5)
        assert service.store.operations(task_id)[0]["status"] == "completed"
    async with service_at(
        tmp_path, ScriptedModel(responses=[AIMessage(content="完成")])
    ) as service:
        await service.continue_task(task_id)
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert len(done["operations"]) == 1
        assert any(e["kind"] == "operation_reused" for e in done["events"])


async def test_failed_model_call_can_retry_from_checkpoint(tmp_path):
    async def fail(messages):
        raise ConnectionError("模型连接失败")

    model = ScriptedModel(responses=[fail, AIMessage(content="恢复完成")])
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("整理"))["id"]
        failed = await settled(service, task_id)
        assert failed["status"] == "failed"
        assert "模型连接失败" in failed["error"]
        await service.continue_task(task_id)
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]


async def test_stop_before_first_checkpoint_resumes_on_first_continue(tmp_path):
    from agentos.demo import seed

    model = ScriptedModel(responses=[AIMessage(content="重启后完成")])
    async with service_at(tmp_path, model) as service:
        task_id = "pre-checkpoint-stop"
        seed(service.settings.data_dir / "workspaces" / task_id)
        service.store.create(task_id, "整理资料")
        service.store.stop(task_id)
        await service.recover()
        await service.continue_task(task_id)
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert done["stop_requested"] == 0


async def test_detail_reads_history_without_api_key(tmp_path):
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    from agentos.config import Settings
    from agentos.runtime import RunService
    from agentos.store import Store

    question = {
        "question": "清理哪些文件？",
        "options": ["仅 tmp", "保留全部"],
        "recommended": "仅 tmp",
    }
    async with service_at(tmp_path, ScriptedModel(responses=[AIMessage(content="已完成")])) as s:
        done_id = (await s.create("明确任务"))["id"]
        assert (await settled(s, done_id))["status"] == "completed"
    async with service_at(tmp_path, ScriptedModel(responses=[call("ask_user", question)])) as s:
        wait_id = (await s.create("清理文件"))["id"]
        waiting = await settled(s, wait_id)
        assert waiting["status"] == "waiting"
        interrupt_id = waiting["question"]["interrupt_id"]

    settings = Settings(data_dir=tmp_path, _env_file=None)
    store = Store(tmp_path / "tasks.sqlite")
    async with AsyncSqliteSaver.from_conn_string(str(tmp_path / "checkpoints.sqlite")) as saver:
        await saver.setup()
        service = RunService(settings, store, saver)
        try:
            done_detail = await service.detail(done_id)
            assert done_detail["status"] == "completed"
            assert done_detail["checkpoint_id"]
            assert any(m["content"] == "已完成" for m in done_detail["messages"])

            wait_detail = await service.detail(wait_id)
            assert wait_detail["status"] == "waiting"
            assert wait_detail["question"]["interrupt_id"] == interrupt_id
            assert not service.graphs
        finally:
            await service.close()
            store.close()


async def test_stream_task_emits_tokens_and_structured_tool_messages(tmp_path):
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.messages import AIMessageChunk
    from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

    release = asyncio.Event()

    class ChunkedModel(BaseChatModel):
        step: int = 0

        @property
        def _llm_type(self) -> str:
            return "chunked-fake"

        def bind_tools(self, tools, **kwargs):
            return self

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content="ok"))])

        async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
            self.step += 1
            if self.step == 1:
                await release.wait()
                for part in ("先检查", "目录"):
                    chunk = ChatGenerationChunk(message=AIMessageChunk(content=part))
                    if run_manager:
                        await run_manager.on_llm_new_token(part, chunk=chunk)
                    yield chunk
                final = ChatGenerationChunk(
                    message=AIMessageChunk(
                        content="",
                        tool_call_chunks=[
                            {"id": "c1", "name": "list_files", "args": "{}", "index": 0}
                        ],
                        usage_metadata={"input_tokens": 8, "output_tokens": 4, "total_tokens": 12},
                    )
                )
                if run_manager:
                    await run_manager.on_llm_new_token("", chunk=final)
                yield final
            else:
                for part in ("整理", "完毕"):
                    chunk = ChatGenerationChunk(message=AIMessageChunk(content=part))
                    if run_manager:
                        await run_manager.on_llm_new_token(part, chunk=chunk)
                    yield chunk
                final = ChatGenerationChunk(
                    message=AIMessageChunk(
                        content="",
                        usage_metadata={"input_tokens": 12, "output_tokens": 4, "total_tokens": 16},
                    )
                )
                if run_manager:
                    await run_manager.on_llm_new_token("", chunk=final)
                yield final

    async with service_at(tmp_path, ChunkedModel()) as service:
        task_id = (await service.create("列出文件"))["id"]
        received: list[tuple[str, dict]] = []

        async def consume():
            async for event, payload in service.stream_task(task_id):
                received.append((event, payload))
                if event == "snapshot" and payload["status"] == "completed":
                    break

        consumer = asyncio.create_task(consume())
        await asyncio.sleep(0.05)
        release.set()
        await asyncio.wait_for(consumer, 5)

        tokens = "".join(p["text"] for e, p in received if e == "token")
        assert "先检查目录" in tokens
        assert "整理完毕" in tokens
        final_snapshot = [p for e, p in received if e == "snapshot"][-1]
        assert final_snapshot["streaming_text"] == ""
        assert any(
            m["role"] == "ai" and m.get("tool_calls") and m["tool_calls"][0]["name"] == "list_files"
            for m in final_snapshot["messages"]
        )
        assert any(
            m["role"] == "tool" and m.get("name") == "list_files"
            for m in final_snapshot["messages"]
        )


async def test_only_first_mutation_runs_and_next_decision_sees_current_paths(tmp_path):
    batch = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "write_file",
                "args": {"path": "reports/first.md", "content": "初稿"},
                "id": "a",
            },
            {
                "name": "move_file",
                "args": {"source": "tmp/notes.tmp", "destination": ".trash/notes.tmp"},
                "id": "b",
            },
        ],
    )
    model = ScriptedModel(responses=[batch, AIMessage(content="完成")])
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("先写初稿，再考虑清理"))["id"]
        detail = await settled(service, task_id)
        assert detail["status"] == "completed", detail["error"]
        assert [op["call_id"] for op in detail["operations"]] == ["a"]
        assert service.workspace(task_id).path("tmp/notes.tmp").exists()
        assert "reports/first.md" not in model.seen[0][0].content
        assert "reports/first.md" in model.seen[1][0].content
        assert {m.tool_call_id for m in model.seen[1] if m.type == "tool"} == {"a", "b"}
        assert any(e["data"].get("reason") == "write_order" for e in detail["events"])


@pytest.mark.parametrize("restart", [True, False])
@pytest.mark.parametrize("combined", [True, False])
async def test_cancel_model_then_resume_with_new_requirements(tmp_path, restart, combined):
    entered = asyncio.Event()
    cancelled = asyncio.Event()

    async def slow(messages):
        entered.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    model = ScriptedModel(
        responses=[
            call("move_file", {"source": "tmp/debug.log", "destination": ".trash/debug.log"}, "m"),
            slow,
            AIMessage(content="已保留草稿"),
        ]
    )

    async def resume(service):
        await service.continue_task(task_id, steer="保留草稿" if combined else None)
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert len(done["operations"]) == 1
        assert len(done["steers"]) == 1 and done["steers"][0]["applied_at"]
        assert [m.content for m in model.seen[2] if m.type == "human"] == [
            "整理",
            "追加要求：保留草稿",
        ]
        assert len(model.seen) == 3

    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("整理"))["id"]
        await asyncio.wait_for(entered.wait(), 5)
        service.stop(task_id)
        service.stop(task_id)
        detail = await settled(service, task_id)
        assert cancelled.is_set() and detail["status"] == "stopped"
        assert sum(e["kind"] == "model_cancelled" for e in detail["events"]) == 1
        if not combined:
            service.store.add_steer(task_id, "保留草稿")
        if not restart:
            await resume(service)
    if restart:
        async with service_at(tmp_path, model) as service:
            await resume(service)


@pytest.mark.parametrize("valid", [True, False])
async def test_plain_confirmation_cannot_finish_or_write(tmp_path, valid):
    question = call(
        "ask_user",
        {"question": "清理范围？", "options": ["仅日志", "保留全部"], "recommended": "仅日志"},
        "ask",
    )
    write = call("move_file", {"source": "tmp/debug.log", "destination": ".trash/debug.log"})
    model = ScriptedModel(
        responses=[
            AIMessage(content="请确认是否清理这两个文件。"),
            question if valid else write,
            AIMessage(content="已保留全部文件"),
        ]
    )
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("清理无用文件"))["id"]
        detail = await settled(service, task_id)
        assert not detail["operations"]
        assert detail["status"] == ("waiting" if valid else "failed"), detail["error"]
        if valid:
            await service.continue_task(task_id, "保留全部", detail["question"]["interrupt_id"])
        else:
            service.store.add_steer(task_id, "保留全部")
            await service.continue_task(task_id)
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]
        assert not done["operations"]
