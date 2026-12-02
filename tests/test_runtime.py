import asyncio

import pytest
from conftest import ScriptedModel, call, service_at, settled
from langchain.tools import tool
from langchain_core.messages import AIMessage

from agentos.domain import Conflict
from agentos.tools import create_tools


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
        service.store.stop(task_id)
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
