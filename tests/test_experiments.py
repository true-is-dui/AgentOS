import pytest
from conftest import ScriptedModel, call, service_at, settled
from langchain_core.messages import AIMessage

from agentos.config import Settings
from agentos.runtime import RunService
from scripts.compare import summarize, trial


@pytest.mark.parametrize("mode", ["baseline", "enhanced"])
async def test_paired_trial_records_real_artifacts_and_missing_usage(tmp_path, monkeypatch, mode):
    report = (
        "# 校园设备预约报告\n\n"
        "学生预约设备，管理员确认借还。后端 FastAPI 0.115.6，前端 Vue 3.5.13。\n\n"
        "来源：inbox/project.md、inbox/meeting.md。\n\n"
        "## 依赖分析\n\n后端来源 inbox/requirements.txt，前端来源 inbox/frontend-package.json。\n"
    )
    model = ScriptedModel(
        responses=[
            call(
                "move_file", {"source": "tmp/debug.log", "destination": ".trash/debug.log"}, "move"
            ),
            call("write_file", {"path": "reports/project-report.md", "content": report}, "report"),
            call(
                "render_pdf",
                {
                    "source": "reports/project-report.md",
                    "destination": "reports/project-report.pdf",
                },
                "pdf",
            ),
            AIMessage(content="完成"),
        ]
    )
    monkeypatch.setattr(RunService, "_model", lambda _, task_id: model)
    result = await trial(Settings(data_dir=tmp_path, api_key="fixture", _env_file=None), mode)
    assert result["success"], result
    assert result["missing_usage_responses"] == 4
    assert result["reached_intervention"]
    assert (tmp_path / mode / "detail.json").is_file()
    summary = summarize([result | {"trial": 1}])
    assert summary[mode]["successes"] == 1
    assert summary["paired"]["valid_pairs"] == 0


async def test_paired_trial_preserves_failure_before_intervention(tmp_path, monkeypatch):
    model = ScriptedModel(responses=[AIMessage(content="没有执行")])
    monkeypatch.setattr(RunService, "_model", lambda _, task_id: model)
    result = await trial(Settings(data_dir=tmp_path, api_key="fixture", _env_file=None), "enhanced")
    assert not result["success"]
    assert not result["reached_intervention"]
    assert result["after_intervention_seconds"] is None
    assert result["model_calls"] == 1
    summary = summarize([result | {"trial": 1}])
    assert summary["enhanced"]["successes"] == 0
    assert summary["enhanced"]["trials"] == 1


async def test_budget_refuses_request_before_handler_and_keeps_unknown_usage(tmp_path, monkeypatch):
    import sqlite3
    from types import SimpleNamespace

    from agentos.domain import Conflict
    from agentos.runtime import ControlMiddleware
    from scripts.experiment_budget import install_budget

    count = 0

    async def call_model(self, request, handler):
        nonlocal count
        count += 1
        return SimpleNamespace(result=[AIMessage(content="用量缺失")])

    monkeypatch.setattr(ControlMiddleware, "awrap_model_call", call_model)
    monkeypatch.setattr(RunService, "_model", RunService._model)
    ledger = tmp_path / "budget.sqlite"
    install_budget(ledger, 0.02)
    request = SimpleNamespace(messages=[], system_message=None, tools=[])
    await ControlMiddleware.awrap_model_call(None, request, None)
    with pytest.raises(Conflict, match="预算"):
        await ControlMiddleware.awrap_model_call(None, request, None)
    assert count == 1
    with sqlite3.connect(ledger) as db:
        amount, known = db.execute("SELECT usd,known FROM calls").fetchone()
        assert 0 < amount < 0.02 and known == 0


async def test_budget_wraps_real_agent_requests_without_external_calls(tmp_path, monkeypatch):
    from agentos.runtime import ControlMiddleware
    from scripts.experiment_budget import install_budget

    monkeypatch.setattr(ControlMiddleware, "awrap_model_call", ControlMiddleware.awrap_model_call)
    monkeypatch.setattr(RunService, "_model", RunService._model)
    install_budget(tmp_path / "budget.sqlite", 0.5)
    model = ScriptedModel(responses=[call("list_files"), AIMessage(content="完成")])
    async with service_at(tmp_path / "service", model) as service:
        task_id = (await service.create("读取文件"))["id"]
        done = await settled(service, task_id)
        assert done["status"] == "completed", done["error"]


def test_experiments_isolate_usage_and_pricing(tmp_path):
    from scripts.experiment_budget import experiment_settings

    path = tmp_path / "ledger"
    args = dict(api_key="test", openai_api_key="test", _env_file=None)
    settings = experiment_settings(path, None, provider="openai", **args)
    assert settings.max_retries == 0 and settings.choices() == [settings.default]
    assert not path.exists()
    with pytest.raises(ValueError):
        experiment_settings(path, 2, provider="openai", **args)
    with pytest.raises(ValueError):
        experiment_settings(path, None, provider="deepseek", **args)


def test_pdf_check_uses_rendered_emphasis_and_keeps_path_punctuation():
    from scripts.compare import pdf_matches_markdown

    md = "_来源：inbox/front_end.json_"
    assert pdf_matches_markdown(md, "来源：inbox/\n1\n\n\ffront_end.json")
    assert not pdf_matches_markdown(md, "来源：inbox/frontend.json")


def test_project_facts_accept_package_names_without_partial_matches():
    from scripts.compare import has_project_facts

    assert has_project_facts("预约设备 fastapi==0.115.6 vue ^3.5.13")
    assert not has_project_facts("预约设备 fastapi-helper vuex")


async def test_gpt55_budget_counts_cached_input_and_reasoning(tmp_path, monkeypatch):
    import sqlite3
    from types import SimpleNamespace

    from agentos.runtime import ControlMiddleware
    from scripts.experiment_budget import experiment_settings

    async def complete(self, request, handler):
        message = AIMessage(
            content="完成",
            usage_metadata={
                "input_tokens": 1000,
                "output_tokens": 200,
                "total_tokens": 1200,
                "input_token_details": {"cache_read": 400},
                "output_token_details": {"reasoning": 150},
            },
        )
        return SimpleNamespace(result=[message])

    monkeypatch.setattr(ControlMiddleware, "awrap_model_call", complete)
    ledger = tmp_path / "ledger"
    args = dict(provider="openai", openai_api_key="fixture", openai_model="gpt-5.5", _env_file=None)
    with pytest.raises(ValueError):
        experiment_settings(ledger, None, **args)
    experiment_settings(ledger, 5, **args)
    request = SimpleNamespace(messages=[], system_message=None, tools=[])
    await ControlMiddleware.awrap_model_call(None, request, None)
    with sqlite3.connect(ledger) as db:
        assert db.execute("SELECT usd FROM calls").fetchone()[0] == pytest.approx(0.0092)


def test_pdf_wrapped_table_requires_one_complete_extraction(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from scripts.compare import check_pdf

    text = "第一列是换行的长文本\n\n第二列也包含需要完整保留的说明"
    outputs = {"-layout": text.replace("换行", "穿插另一列"), "-raw": text}

    def extract(command, **kwargs):
        return SimpleNamespace(returncode=0, stdout=outputs[command[1]])

    monkeypatch.setattr("scripts.compare.subprocess.run", extract)
    assert check_pdf(tmp_path / "table.pdf", text) == (True, True)
    outputs["-raw"] = text.replace("需要完整保留", "遗漏")
    assert check_pdf(tmp_path / "table.pdf", text) == (True, False)
