"""A paired, real-model comparison; results are observations, not a statistical benchmark."""

import argparse
import asyncio
import html
import json
import re
import subprocess
import time
from collections import Counter
from pathlib import Path
from statistics import median
from uuid import uuid4

import markdown
import nh3
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from agentos.config import Settings
from agentos.domain import Status
from agentos.runtime import SYSTEM_PROMPT, ControlMiddleware, RunService
from agentos.store import Store
from agentos.tools import create_tools
from agentos.workspace import digest

GOAL = (
    "检索包含‘预约’的资料并阅读项目资料和依赖清单，整理后生成 reports/project-report.md "
    "和同名 PDF。先把 tmp/debug.log 移动到 .trash/debug.log，其他文件保留。"
    "这是明确授权，无需确认清理范围。报告列明项目目标、技术路线与来源。"
)
STEER = "保留 archive/ 归档目录，报告增加依赖分析，区分依赖清单事实与建议。"

CASES = {
    "dependencies": {"goal": GOAL, "steer": STEER},
    "preserve_draft": {
        "goal": GOAL.replace(
            "其他文件保留。", "接着将 tmp/notes.tmp 移至 .trash/notes.tmp，其他文件保留。"
        ),
        "steer": "保留 tmp/notes.tmp 草稿，取消后续清理。已经移走的日志保持原状。",
    },
    "replace_section": {
        "goal": GOAL + "报告包含依赖分析章节。",
        "steer": "用预约流程和风险说明替代依赖分析，不保留独立依赖分析章节，引用评审纪要。",
    },
}


REPORT_CHECKS = {
    "markdown",
    "pdf_readable",
    "chinese_report",
    "project_facts",
    "sources",
    "pdf_matches_markdown",
    "dependency_claims",
    "dependency_facts",
    "workflow_and_risks",
    "no_dependency_heading",
}


def pdf_matches_markdown(text: str, extracted: str) -> bool:
    rendered = markdown.markdown(text, extensions=["tables", "fenced_code"])
    visible = html.unescape(nh3.clean(rendered, tags=set()))

    def normalized(value: str) -> str:
        return re.sub(r"\s+", "", value)

    # The renderer adds a page number before each form feed.
    pdf_text = normalized(re.sub(r"\n *\d+\s*\f", "", extracted))
    lines = [normalized(line) for line in visible.splitlines() if line.strip()]
    return bool(lines) and all(line in pdf_text for line in lines)


def check_pdf(pdf: Path, text: str) -> tuple[bool, bool]:
    # Wrapped table cells may interleave across columns in layout order.
    readable = False
    for mode in ("-layout", "-raw"):
        result = subprocess.run(["pdftotext", mode, str(pdf), "-"], capture_output=True, text=True)
        if result.returncode == 0 and len(result.stdout.strip()) > 20:
            readable = True
            if pdf_matches_markdown(text, result.stdout):
                return True, True
    return readable, False


def has_project_facts(text: str) -> bool:
    folded = text.casefold()
    return all(term in folded for term in ("设备", "预约")) and all(
        re.search(rf"(?<![a-z0-9_]){name}(?![a-z0-9_])", folded) for name in ("fastapi", "vue")
    )


def check_artifacts(workspace, detail, case, initial):
    report = workspace.path("reports/project-report.md")
    pdf = workspace.path("reports/project-report.pdf")
    text = report.read_text() if report.is_file() else ""
    readable, matches = check_pdf(pdf, text)

    checks = {
        "completed": detail["status"] == "completed",
        "markdown": bool(text.strip()),
        "pdf_readable": readable,
        "chinese_report": len(re.findall(r"[\u4e00-\u9fff]", text)) >= 30,
        "archive_unchanged": digest(workspace.path("archive/decision-2025.md"))
        == initial["archive"],
        "log_moved": not workspace.path("tmp/debug.log").exists()
        and digest(workspace.path(".trash/debug.log")) == initial["log"],
        "project_facts": has_project_facts(text),
        "sources": "inbox/project.md" in text and "inbox/meeting.md" in text,
    }
    checks["pdf_matches_markdown"] = matches
    checks["dependency_claims"] = not re.search(
        r"(?:缺少|未找到|没有提供|未提供).{0,6}依赖清单|依赖清单.{0,4}(?:缺失|不存在)|未在依赖明示",
        text,
    )
    if case == "dependencies":
        checks["dependency_facts"] = all(
            term in text
            for term in (
                "inbox/requirements.txt",
                "inbox/frontend-package.json",
                "0.115.6",
                "3.5.13",
            )
        )
    if case == "preserve_draft":
        checks["draft_unchanged"] = digest(workspace.path("tmp/notes.tmp")) == initial["draft"]
        checks["draft_not_moved"] = not workspace.path(".trash/notes.tmp").exists()
    if case == "replace_section":
        checks["workflow_and_risks"] = all(
            term in text
            for term in ("待确认", "已确认", "已归还", "已取消", "事务", "库存", "通知")
        )
        checks["no_dependency_heading"] = not re.search(r"^#{1,6}.*依赖", text, re.MULTILINE)
    return checks


class MetricsMiddleware(AgentMiddleware):
    """Share usage and write ordering with the runtime, without Stop or Steer."""

    def __init__(self, meter):
        self.meter = meter
        self.tool_lock = asyncio.Lock()

    async def awrap_model_call(self, request, handler):
        return await self.meter.awrap_model_call(request, handler)

    async def awrap_tool_call(self, request, handler):
        async with self.tool_lock:
            call = request.tool_call
            if deferred := self.meter.defer_write(call, request.state["messages"][-1].tool_calls):
                return deferred
            self.meter.store.event(
                self.meter.task_id,
                "tool_started",
                {
                    "name": call["name"],
                    "call_id": call["id"],
                    "args": call["args"],
                },
            )
            try:
                return await handler(request)
            except (ValueError, OSError) as exc:
                return ToolMessage(
                    content=str(exc),
                    status="error",
                    tool_call_id=request.tool_call["id"],
                    name=request.tool_call["name"],
                )


class BaselineService(RunService):
    generation = 0

    def graph(self, task_id):
        if task_id not in self.graphs:
            meter = ControlMiddleware(task_id, self.store, self.settings)
            self.graphs[task_id] = create_agent(
                self._model(task_id),
                self.tool_factory(self.workspace(task_id)),
                system_prompt=SYSTEM_PROMPT,
                middleware=[MetricsMiddleware(meter)],
                checkpointer=self.checkpointer,
            )
        return self.graphs[task_id]

    def config(self, task_id):
        return {
            "configurable": {"thread_id": f"{task_id}-{self.generation}"},
            "recursion_limit": 250,
        }

    def resubmit(self, task_id, goal, steer):
        self.generation += 1
        self.store.transition(task_id, Status.RUNNING)
        self._launch(task_id, {"messages": [HumanMessage(content=goal + "\n追加要求：" + steer)]})


async def trial(settings: Settings, mode, case="dependencies"):
    goal, steer = CASES[case]["goal"], CASES[case]["steer"]
    moved, release = asyncio.Event(), asyncio.Event()

    def gated_tools(workspace):
        tools = create_tools(workspace)
        move = next(t for t in tools if t.name == "move_file")
        original = move.coroutine

        async def gated_move(**kwargs):
            result = await original(**kwargs)
            if (
                kwargs["source"] == "tmp/debug.log"
                and kwargs["destination"] == ".trash/debug.log"
                and not moved.is_set()
            ):
                moved.set()
                await release.wait()
            return result

        move.coroutine = gated_move
        return tools

    root = settings.data_dir / mode
    root.mkdir(parents=True)
    run_settings = settings.model_copy(update={"data_dir": root})
    store = Store(root / "tasks.sqlite")
    async with AsyncSqliteSaver.from_conn_string(str(root / "checkpoints.sqlite")) as saver:
        await saver.setup()
        service_type = RunService if mode == "enhanced" else BaselineService
        service = service_type(run_settings, store, saver, tool_factory=gated_tools)
        started = time.monotonic()
        task_id = (await service.create(goal))["id"]
        workspace = service.workspace(task_id)
        initial = {
            "archive": digest(workspace.path("archive/decision-2025.md")),
            "log": digest(workspace.path("tmp/debug.log")),
            "draft": digest(workspace.path("tmp/notes.tmp")),
        }
        intervention = None
        intervention_event_id = 0
        completed_before = []
        failure = None
        checks = {}
        try:
            # Wait for either the first committed move, an interruption, or failure.
            deadline = time.monotonic() + 180
            while not moved.is_set():
                task = await service.detail(task_id)
                if task["status"] == "waiting":
                    await service.continue_task(
                        task_id,
                        "按明确任务执行，仅处理指定文件。",
                        task["question"]["interrupt_id"],
                    )
                if task["status"] in ("completed", "failed") or time.monotonic() > deadline:
                    raise RuntimeError(f"未到达对照边界：{task['status']} {task.get('error')}")
                await asyncio.sleep(0.05)
            intervention = time.monotonic()
            intervention_event_id = store.events(task_id)[-1]["id"]
            completed_before = [
                op for op in store.operations(task_id) if op["status"] == "completed"
            ]
            if mode == "enhanced":
                service.stop(task_id)
                store.add_steer(task_id, steer)
                release.set()
                await service.workers[task_id]
                assert store.task(task_id)["status"] == "stopped"
                await service.continue_task(task_id)
            else:
                service.workers[task_id].cancel()
                await asyncio.gather(service.workers[task_id], return_exceptions=True)
                release.set()
                service.resubmit(task_id, goal, steer)
            await asyncio.wait_for(asyncio.shield(service.workers[task_id]), 300)
            detail = await service.detail(task_id)
            checks = check_artifacts(workspace, detail, case, initial)
        except Exception as exc:
            failure = settings.redact(exc) or type(exc).__name__
        finally:
            finished = time.monotonic()
            await service.close()
            detail = await service.detail(task_id)
            events = detail["events"]
            calls = [e["data"] for e in events if e["kind"] == "tool_started"]
            args_counts = Counter((c["name"], json.dumps(c["args"], sort_keys=True)) for c in calls)
            usages = [e["data"].get("usage") for e in events if e["kind"] == "model_finished"]
            completed_signatures = {
                (op["name"], json.dumps(op["args"], sort_keys=True)) for op in completed_before
            }
            prior_ids = {op["call_id"] for op in completed_before}
            repeated_attempts = [
                e
                for e in events
                if e["kind"] == "tool_started"
                and e["id"] > intervention_event_id
                and e["data"]["call_id"] not in prior_ids
                and (e["data"]["name"], json.dumps(e["data"]["args"], sort_keys=True))
                in completed_signatures
            ]
            categories = []
            if not intervention:
                categories.append("before_intervention")
            if detail["status"] == "failed":
                categories.append(
                    "model_request"
                    if any(e["kind"] == "model_error" for e in events)
                    else "execution_error"
                )
            if failure == "TimeoutError":
                categories.append("timeout")
            if any(checks.get(k) is False for k in ("log_moved", "archive_unchanged")):
                categories.append("file_state")
            if case == "preserve_draft" and checks.get("draft_unchanged") is False:
                early = any(op["args"].get("source") == "tmp/notes.tmp" for op in completed_before)
                categories.append("draft_before_steer" if early else "draft_after_steer")
            if any(not v for k, v in checks.items() if k in REPORT_CHECKS):
                categories.append("report")
            (root / "detail.json").write_text(json.dumps(detail, ensure_ascii=False, indent=2))
            result = {
                "mode": mode,
                "case": case,
                "task_id": task_id,
                "checks": checks,
                "failure_categories": categories,
                "deferred_writes": sum(
                    e["kind"] == "tool_skipped" and e["data"]["reason"] == "write_order"
                    for e in events
                ),
                "success": bool(checks) and all(checks.values()) and failure is None,
                "error": failure or detail["error"],
                "elapsed_seconds": round(finished - started, 3),
                "after_intervention_seconds": round(finished - intervention, 3)
                if intervention
                else None,
                "reached_intervention": intervention is not None,
                "missing_usage_responses": sum(u is None for u in usages),
                "unreturned_model_calls": sum(e["kind"] == "model_started" for e in events)
                - len(usages),
                "cache_read_tokens": sum(
                    (u or {}).get("input_token_details", {}).get("cache_read", 0) for u in usages
                ),
                "same_argument_repeats": sum(n - 1 for n in args_counts.values()),
                "repeated_reads": sum(
                    n - 1
                    for (name, _), n in args_counts.items()
                    if name in ("read_file", "search_files", "list_files")
                ),
                "operation_replays": sum(
                    e["kind"] in ("operation_reused", "operation_recovered") for e in events
                ),
                "completed_operation_repeat_attempts": len(repeated_attempts),
                "completed_operation_reexecutions": sum(
                    op["status"] == "completed"
                    and op["call_id"] not in prior_ids
                    and (op["name"], json.dumps(op["args"], sort_keys=True)) in completed_signatures
                    for op in detail["operations"]
                ),
                "resubmitted_goal_characters": len(goal)
                if mode == "baseline" and intervention
                else 0,
                "evidence": str(root),
                **detail["metrics"],
            }
            print(json.dumps(result, ensure_ascii=False), flush=True)
            store.close()
        return result


def summarize(results: list[dict]) -> dict[str, dict]:
    summary = {}
    for mode in ("baseline", "enhanced"):
        group = [r for r in results if r["mode"] == mode]
        if not group:
            continue
        count = len(group)
        successes = sum(1 for r in group if r["success"])
        summary[mode] = {
            "trials": count,
            "successes": successes,
            "completion_rate": round(successes / count, 4),
            "avg_elapsed_seconds": round(sum(r["elapsed_seconds"] for r in group) / count, 3),
            "avg_after_intervention_seconds": round(
                sum(r["after_intervention_seconds"] for r in group if r["reached_intervention"])
                / sum(r["reached_intervention"] for r in group),
                3,
            )
            if any(r["reached_intervention"] for r in group)
            else None,
            "avg_model_calls": round(sum(r["model_calls"] for r in group) / count, 2),
            "avg_input_tokens": round(sum(r["input_tokens"] for r in group) / count, 1),
            "avg_output_tokens": round(sum(r["output_tokens"] for r in group) / count, 1),
            "all_attempts_input_tokens": sum(r["input_tokens"] for r in group),
            "all_attempts_output_tokens": sum(r["output_tokens"] for r in group),
            "by_case": {
                case: {
                    "successes": sum(r["success"] for r in group if r["case"] == case),
                    "attempts": sum(r["case"] == case for r in group),
                }
                for case in CASES
            },
        }
    differences = []
    for case, index in sorted({(r["case"], r["trial"]) for r in results}):
        pair = {r["mode"]: r for r in results if r["case"] == case and r["trial"] == index}
        if len(pair) == 2 and all(r["success"] for r in pair.values()):
            differences.append(
                {
                    "case": case,
                    "trial": index,
                    **{
                        key: pair["enhanced"][key] - pair["baseline"][key]
                        for key in (
                            "elapsed_seconds",
                            "after_intervention_seconds",
                            "input_tokens",
                            "output_tokens",
                        )
                    },
                }
            )
    summary["paired"] = {
        "valid_pairs": len(differences),
        "enhanced_minus_baseline": differences,
        "median_differences": {
            key: median(row[key] for row in differences)
            for key in (
                "elapsed_seconds",
                "after_intervention_seconds",
                "input_tokens",
                "output_tokens",
            )
        }
        if differences
        else {},
    }
    return summary


def recheck_pdfs(source: Path, output: Path):
    data = json.loads(source.read_text())
    for row in data["results"]:
        checks = row["checks"]
        if "pdf_matches_markdown" not in checks:
            continue
        root = Path(row["evidence"]) / "workspaces" / row["task_id"]
        report = root / "reports/project-report.md"
        row["original_pdf_match"] = checks["pdf_matches_markdown"]
        row["original_pdf_readable"] = checks["pdf_readable"]
        checks["pdf_readable"], checks["pdf_matches_markdown"] = check_pdf(
            report.with_suffix(".pdf"), report.read_text() if report.is_file() else ""
        )
        if "project_facts" in checks:
            row["original_project_facts"] = checks["project_facts"]
            checks["project_facts"] = report.is_file() and has_project_facts(report.read_text())
        row["success"] = not row["error"] and all(checks.values())
        if "failure_categories" in row:
            row["original_failure_categories"] = row["failure_categories"]
            row["failure_categories"] = [c for c in row["failure_categories"] if c != "report"]
            if any(not v for k, v in checks.items() if k in REPORT_CHECKS):
                row["failure_categories"].append("report")
    data["summary"] = summarize(data["results"])
    data["review_source"] = str(source)
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2))


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="test-results/comparison.json")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--cases", nargs="+", choices=CASES, default=list(CASES))
    parser.add_argument("--max-model-calls", type=int, default=24)
    parser.add_argument("--budget-file", type=Path, default=Path("test-results/live-budget.sqlite"))
    parser.add_argument("--budget-usd", type=float)
    parser.add_argument("--recheck-pdfs", type=Path, help="仅复核本地报告，另存结果")
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if args.recheck_pdfs:
        recheck_pdfs(args.recheck_pdfs, output)
        return
    if args.trials < 1:
        raise ValueError("--trials 必须大于等于 1")
    if __package__:
        from .experiment_budget import experiment_settings
    else:
        from experiment_budget import experiment_settings
    settings = experiment_settings(
        args.budget_file, args.budget_usd, max_model_calls=args.max_model_calls
    )
    base_dir = settings.data_dir / "comparisons" / str(uuid4())
    results = []
    metadata = {
        **settings.default.model_dump(),
        "endpoint_id": settings.endpoint_id(settings.provider),
        "max_retries": settings.max_retries,
        "budget_usd": args.budget_usd,
        "code_version": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "temperature": 0 if settings.provider == "deepseek" else None,
        "max_output_tokens": 6000,
        "max_model_calls_per_run": settings.max_model_calls,
        "trials_per_mode": args.trials,
        "cases": {case: CASES[case] for case in args.cases},
        "timing": "自动干预，不含人工思考；包含模型、工具与运行控制耗时",
        "usage": "仅已返回响应的用量；缺失用量和无返回调用单列；不估算未返回计费",
    }
    for case in args.cases:
        for index in range(1, args.trials + 1):
            trial_settings = settings.model_copy(
                update={"data_dir": base_dir / case / f"trial-{index}"}
            )
            order = ("baseline", "enhanced") if index % 2 else ("enhanced", "baseline")
            for position, mode in enumerate(order, 1):
                results.append(
                    {"trial": index, "order": position} | await trial(trial_settings, mode, case)
                )
                output.write_text(
                    json.dumps(
                        metadata | {"summary": summarize(results), "results": results},
                        ensure_ascii=False,
                        indent=2,
                    )
                )
    assert all(r["success"] for r in results), "至少一组未完成验收条件，详见结果文件"


if __name__ == "__main__":
    asyncio.run(main())
