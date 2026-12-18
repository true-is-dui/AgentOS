import time

from conftest import ScriptedModel
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from agentos.api import create_app
from agentos.config import Settings


def test_api_validation_task_creation_and_file_isolation(tmp_path):
    settings = Settings(data_dir=tmp_path, _env_file=None)
    app = create_app(settings, lambda: ScriptedModel(responses=[AIMessage(content="完成")]))
    with TestClient(app) as client:
        assert client.post("/api/tasks", json={"goal": "  "}).status_code == 422
        response = client.post("/api/tasks", json={"goal": "明确任务"})
        assert response.status_code == 201
        task_id = response.json()["id"]
        for _ in range(100):
            detail = client.get(f"/api/tasks/{task_id}").json()
            if detail["status"] == "completed":
                break
            time.sleep(0.01)
        assert detail["status"] == "completed"
        assert client.get(f"/api/tasks/{task_id}/files/README.md").status_code == 200
        assert client.get(f"/api/tasks/{task_id}/files/%2e%2e%2fsecret").status_code == 400
        assert client.get("/api/tasks/unknown").status_code == 404
        assert client.post(f"/api/tasks/{task_id}/continue").status_code == 409
        assert client.post(f"/api/tasks/{task_id}/stop").status_code == 409
        assert client.post(f"/api/tasks/{task_id}/steer", json={"text": "新增"}).status_code == 409


def test_rename_and_search_preserve_conversation(tmp_path):
    settings = Settings(data_dir=tmp_path, _env_file=None)
    with TestClient(create_app(settings)) as client:
        store = client.app.state.service.store
        client.portal.call(store.create, "first", "最初的目标")
        client.portal.call(store.add_steer, "first", "保留 PDF")
        original = client.get("/api/tasks").json()[0]
        for title in ("  ", "长" * 81):
            assert client.patch("/api/tasks/first", json={"title": title}).status_code == 422
        assert client.patch("/api/tasks/unknown", json={"title": "标题"}).status_code == 404
        response = client.patch("/api/tasks/first", json={"title": "  版本核对  "})
        assert response.json()["title"] == "版本核对"
        assert client.get("/api/tasks").json() == [original | {"title": "版本核对"}]
    with TestClient(create_app(settings)) as client:
        for query in ("版本核对", "最初", "pdf"):
            assert client.get("/api/tasks/search", params={"q": query}).json() == ["first"]
        assert client.get("/api/tasks/search?q=%25").json() == []


def test_unconfigured_model_has_actionable_error(tmp_path):
    with TestClient(create_app(Settings(data_dir=tmp_path, _env_file=None))) as client:
        response = client.post("/api/tasks", json={"goal": "测试"})
        assert response.status_code == 409
        assert "密钥" in response.json()["detail"]
        assert client.get("/api/tasks").json() == []


def test_sse_stream_endpoints(tmp_path):
    settings = Settings(data_dir=tmp_path, _env_file=None)
    app = create_app(settings, lambda: ScriptedModel(responses=[AIMessage(content="完成")]))
    with TestClient(app) as client:
        assert client.get("/api/tasks/missing/stream").status_code == 404
        task_id = client.post("/api/tasks", json={"goal": "流式测试"}).json()["id"]
        with client.stream("GET", f"/api/tasks/{task_id}/stream") as response:
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("text/event-stream")
            seen_snapshot = False
            for line in response.iter_lines():
                if line.startswith("event: snapshot"):
                    seen_snapshot = True
                    break
            assert seen_snapshot


def test_provider_selection_and_restart(tmp_path):
    from agentos.domain import Status

    settings = Settings(
        data_dir=tmp_path,
        api_key="one-key",
        openai_api_key="other-key",
        provider="openai",
        _env_file=None,
    )
    app = create_app(settings, lambda: ScriptedModel(responses=[AIMessage(content="完成")]))
    with TestClient(app) as client:
        config = client.get("/api/config")
        assert "one-key" not in config.text and "other-key" not in config.text
        choices = config.json()["choices"]
        assert [m["provider"] for m in choices] == ["openai", "deepseek"]
        bad = {"goal": "测试", "selection": choices[0] | {"model": "unknown"}}
        # Validate against the production service below.
        ids = [
            client.post("/api/tasks", json={"goal": "测试", "selection": m}).json()["id"]
            for m in choices
        ]
    settings.provider = "deepseek"
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.post("/api/tasks", json=bad).status_code == 409
        service = app.state.service
        gpt, deepseek = [client.portal.call(service._model, i) for i in ids]
        assert gpt.model_name == "gpt-4.1-mini" and gpt.extra_body is None
        assert gpt.openai_api_key.get_secret_value() == "other-key"
        assert deepseek.extra_body == {"thinking": {"type": "disabled"}}
        assert deepseek.openai_api_key.get_secret_value() == "one-key"
    path = f"/api/tasks/{ids[0]}"
    for changes in (
        {"openai_model": "another"},
        {"openai_api_key": None},
        {"openai_base_url": "https://example.org"},
    ):
        app = create_app(settings.model_copy(update=changes))
        with TestClient(app) as client:
            import sqlite3

            with sqlite3.connect(tmp_path / "tasks.sqlite") as db:
                db.execute("UPDATE tasks SET status=? WHERE id=?", (Status.STOPPED, ids[0]))
            assert client.post(path + "/continue").status_code == 409
            detail = client.get(path).json()
            assert detail["status"] == "stopped" and detail["provider"] == "openai"


def test_follow_up_contract(tmp_path):
    settings = Settings(data_dir=tmp_path, _env_file=None)
    model = ScriptedModel(responses=[AIMessage(content="完成"), AIMessage(content="第二轮完成")])
    with TestClient(create_app(settings, lambda: model)) as client:
        task = client.post("/api/tasks", json={"goal": "第一轮"}).json()
        path = "/api/tasks/" + task["id"]
        for _ in range(100):
            if client.get(path).json()["status"] == "completed":
                break
            time.sleep(0.01)
        body = {"after_turn": 1, "text": "追问"}
        assert client.post(path + "/turns", json=body | {"text": " "}).status_code == 422
        response = client.post(path + "/turns", json=body)
        assert response.status_code == 201 and response.json()["turn_no"] == 2
        assert client.post(path + "/turns", json=body).status_code == 409
        for action in ("steer", "stop", "continue"):
            response = client.post(path + f"/{action}?turn_no=1", json={"text": "过期"})
            assert response.status_code == 409 and "下一轮" in response.json()["detail"]
        for _ in range(100):
            detail = client.get(path).json()
            if detail["status"] == "completed":
                break
            time.sleep(0.01)
        assert detail["turns"][1]["status"] == "completed"
        assert detail["messages"][-1]["content"] == "第二轮完成"
        assert detail["steers"] == []
