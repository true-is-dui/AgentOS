import asyncio
import sqlite3

import pytest
from conftest import ScriptedModel, call, service_at, settled
from langchain_core.messages import AIMessage

from agentos.domain import Conflict
from agentos.store import Store


async def test_follow_up_and_revision_share_context_and_workspace(tmp_path):
    path = "reports/report.md"
    model = ScriptedModel(
        responses=[
            call("write_file", {"path": path, "content": "原版"}),
            AIMessage(content="报告已写入"),
            AIMessage(content="使用的是项目说明"),
            call("write_file", {"path": path, "content": "修订版"}),
            AIMessage(content="已修改"),
        ]
    )
    async with service_at(tmp_path, model) as s:
        s.settings.max_model_calls = 2
        task_id = (await s.create("写报告"))["id"]
        first = await settled(s, task_id)
        assert first["status"] == "completed"
    async with service_at(tmp_path, model) as s:
        s.settings.max_model_calls = 2
        await s.start_turn(task_id, 1, "依据是什么")
        second = await settled(s, task_id)
        assert second["status"] == "completed", second["error"]
        assert s.workspace(task_id).read(path) == "原版"
        assert [m.content for m in model.seen[2][-2:]] == ["报告已写入", "依据是什么"]
        await s.start_turn(task_id, 2, "修改原报告")
        result = await settled(s, task_id)
        assert result["status"] == "completed", result["error"]
        assert s.workspace(task_id).read(path) == "修订版"
        assert result["turns"][:2] == second["turns"]
        assert [t["goal"] for t in result["turns"]] == ["写报告", "依据是什么", "修改原报告"]
        assert all(t["completed_at"] for t in result["turns"])
        assert [(op["turn_no"], op["call_id"]) for op in result["operations"]] == [
            (1, "call-1"),
            (3, "call-1"),
        ]
        assert [op["change"] for op in result["operations"]] == ["created", "modified"]
        assert all(op["target_path"] == path and "plan" not in op for op in result["operations"])
        assert [m["turn_no"] for m in result["messages"]] == [1, 1, 1, 1, 2, 2, 3, 3, 3, 3]
        assert result["metrics"]["model_calls"] == 5
        assert [s.store.metrics(task_id, n)["model_calls"] for n in (1, 2, 3)] == [2, 1, 2]
        assert len(s.list_tasks()) == 1
        assert result["model"] == first["model"]


async def test_duplicate_turn_and_recovery_before_first_checkpoint(tmp_path):
    model = ScriptedModel(responses=[AIMessage(content="第一轮"), AIMessage(content="第二轮")])
    async with service_at(tmp_path, model) as s:
        task_id = (await s.create("初始"))["id"]
        await settled(s, task_id)
        s._launch = lambda *_: None
        results = await asyncio.gather(
            s.start_turn(task_id, 1, "追问"),
            s.start_turn(task_id, 1, "重复"),
            return_exceptions=True,
        )
        assert isinstance(results[1], Conflict)
        assert s.store.task(task_id)["turn_no"] == 2
    async with service_at(tmp_path, model) as s:
        assert s.store.task(task_id)["status"] == "stopped"
        await s.continue_task(task_id)
        detail = await settled(s, task_id)
        assert [m["content"] for m in detail["messages"]] == ["初始", "第一轮", "追问", "第二轮"]
        with pytest.raises(Conflict):
            await s.start_turn(task_id, 1, "过期请求")


async def test_follow_up_stop_steer_retry_and_question(tmp_path):
    entered = asyncio.Event()

    async def slow(messages):
        entered.set()
        await asyncio.Event().wait()

    async def fail(messages):
        raise ValueError("模拟失败")

    model = ScriptedModel(
        responses=[
            AIMessage(content="第一轮完成"),
            slow,
            fail,
            call(
                "ask_user",
                {"question": "范围？", "options": ["全部", "部分"], "recommended": "部分"},
            ),
            AIMessage(content="确认完成"),
        ]
    )
    async with service_at(tmp_path, model) as s:
        task_id = (await s.create("列出资料"))["id"]
        first = await settled(s, task_id)
        await s.start_turn(task_id, 1, "整理")
        await asyncio.wait_for(entered.wait(), 5)
        s.stop(task_id)
        assert (await settled(s, task_id))["status"] == "stopped"
        s.store.add_steer(task_id, "保留历史")
    async with service_at(tmp_path, model) as s:
        await s.continue_task(task_id)
        assert (await settled(s, task_id))["status"] == "failed"
        await s.continue_task(task_id)
        waiting = await settled(s, task_id)
        assert waiting["status"] == "waiting", waiting["error"]
        await s.continue_task(task_id, "部分", waiting["question"]["interrupt_id"])
        detail = await settled(s, task_id)
        assert detail["turns"][0] == first["turns"][0]
        assert detail["turns"][1]["status"] == "completed"
        assert detail["steers"][0]["turn_no"] == 2
        assert [m.content for m in model.seen[-1] if m.type == "human"] == [
            "列出资料",
            "整理",
            "追加要求：保留历史",
        ]
        assert all(e["turn_no"] == 2 for e in detail["events"][len(first["events"]) :])


def test_single_turn_migration_is_repeatable(tmp_path):
    path = tmp_path / "old.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE tasks(id TEXT PRIMARY KEY,goal TEXT,status TEXT,created_at TEXT,
                updated_at TEXT,stop_requested INTEGER,error TEXT);
            INSERT INTO tasks VALUES('old','原目标','completed','a','b',0,NULL);
            CREATE TABLE operations(task_id TEXT,call_id TEXT,name TEXT,args TEXT,status TEXT,
                plan TEXT,result TEXT,PRIMARY KEY(task_id,call_id));
            INSERT INTO operations VALUES('old','id','write_file','{}','completed','{}','ok');
            CREATE TABLE model_usage(task_id TEXT,message_id TEXT,input_tokens INTEGER,
                output_tokens INTEGER,seconds REAL,PRIMARY KEY(task_id,message_id));
            INSERT INTO model_usage VALUES('old','msg',1,2,3);
        """)
    db.close()
    for _ in range(2):
        store = Store(path)
        try:
            assert store.turns("old") == [
                dict(turn_no=1, goal="原目标", started_at="a", completed_at="b", status="completed")
            ]
            assert store.operation("old", "id")["result"] == "ok"
            assert "change" not in store.operations("old")[0]
            assert store.metrics("old", 1)["input_tokens"] == 1
        finally:
            store.close()


async def test_delete_session_excludes_active_and_recovers_cleanup(tmp_path, monkeypatch):
    entered = asyncio.Event()
    release = asyncio.Event()

    async def slow(messages):
        entered.set()
        await release.wait()
        return AIMessage(content="完成")

    model = ScriptedModel(responses=[slow, AIMessage(content="保留")])
    async with service_at(tmp_path, model) as service:
        task_id = (await service.create("待删除"))["id"]
        await asyncio.wait_for(entered.wait(), 5)
        with pytest.raises(Conflict):
            await service.delete_task(task_id)
        release.set()
        await settled(service, task_id)
        keep = (await service.create("保留"))["id"]
        original = await settled(service, keep)
        stream = service.stream_task(task_id)
        await anext(stream)

        async def unavailable(thread_id):
            raise OSError("模拟中断")

        monkeypatch.setattr(service.checkpointer, "adelete_thread", unavailable)
        assert not await service.delete_task(task_id)
        assert await anext(stream, None) is None
        assert service.store.pending_deletions() == [task_id]
        with pytest.raises(KeyError):
            await service.detail(task_id)
    async with service_at(tmp_path, model) as service:
        assert not service.store.pending_deletions()
        assert not (tmp_path / "workspaces" / task_id).exists()
        assert await service.checkpointer.aget_tuple(service.config(task_id)) is None
        assert await service.detail(keep) == original
