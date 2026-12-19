import json
from hashlib import sha256

import pytest
from conftest import ScriptedModel, service_at, settled
from langchain_core.messages import AIMessage

from scripts import import_examples as examples


async def test_import_and_continue_examples(tmp_path):
    target = tmp_path / "examples"
    target.mkdir()
    assert examples.import_examples(target) == 11
    with pytest.raises(ValueError, match="目标目录已占用"):
        examples.import_examples(target)

    model = ScriptedModel(responses=[AIMessage(content="第四轮"), AIMessage(content="已继续")])
    async with service_at(target, model) as service:
        tasks = service.list_tasks()
        assert len(tasks) == 11
        assert not model.seen
        for task in tasks:
            detail = await service.detail(task["id"])
            assert detail["checkpoint_id"] and detail["messages"]
            assert len(detail["turns"]) == task["turn_no"]
            assert detail["title"] and detail["files"]

        revised = next(t["id"] for t in tasks if t["turn_no"] == 3)
        before = await service.detail(revised)
        assert len(before["operations"]) > 0
        assert "版本核对" in before["turns"][-1]["goal"]
        assert service.store.search_tasks("版本核对") == [revised]
        await service.start_turn(revised, 3, "概括刚才的修改")
        result = await settled(service, revised)
        assert result["status"] == "completed" and result["turn_no"] == 4
        assert result["messages"][:-2] == before["messages"]
        assert result["operations"] == before["operations"]
        assert model.seen[0][-1].content == "概括刚才的修改"

        stopped = next(t["id"] for t in tasks if t["status"] == "stopped")
        await service.continue_task(stopped, steer="接着检索")
        result = await settled(service, stopped)
        assert result["status"] == "completed"
        assert result["steers"][-1]["applied_at"]
        assert model.seen[1][-1].content == "追加要求：接着检索"
        assert len(model.seen) == 2


def test_workspace_contents_match_archive(tmp_path):
    target = tmp_path / "history"
    examples.import_examples(target)
    for source in (examples.EXAMPLES / "conversations").glob("*.json"):
        sample = json.loads(source.read_text())
        root = target / "workspaces" / sample["task"]["id"]
        files = {
            path.relative_to(root).as_posix(): sha256(path.read_bytes()).hexdigest()
            if path.is_file()
            else None
            for path in root.rglob("*")
            if path.is_file() or not any(path.iterdir())
        }
        assert files == sample["files"]


def test_incomplete_import_is_not_published(tmp_path, monkeypatch):
    target = tmp_path / "history"
    monkeypatch.setattr(examples, "workspace_files", lambda: {})
    with pytest.raises(ValueError, match="文件"):
        examples.import_examples(target)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("name", ("../outside", "/outside"))
def test_workspace_paths_are_relative(tmp_path, name):
    with pytest.raises(ValueError, match="路径"):
        examples.restore_workspace(tmp_path / "workspace", {name: None}, {})
    assert not list(tmp_path.iterdir())
