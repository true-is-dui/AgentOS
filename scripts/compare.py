"""A paired, real-model comparison; results are observations, not a statistical benchmark."""

import argparse
import asyncio
import json
import time
from pathlib import Path
from uuid import uuid4

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from agentos.config import Settings
from agentos.domain import Status
from agentos.runtime import SYSTEM_PROMPT, ControlMiddleware, RunService
from agentos.store import Store
from agentos.tools import create_tools

GOAL = (
    "检索包含‘预约’的资料并阅读项目资料和依赖清单，整理后生成 reports/project-report.md "
    "和同名 PDF。先把 tmp/debug.log 移动到 .trash/debug.log，其他文件保留。"
    "这是明确授权，无需确认清理范围。报告列明项目目标、技术路线与来源。"
)
STEER = "保留 archive/ 归档目录，报告增加依赖分析，区分依赖清单事实与建议。"


class MetricsMiddleware(AgentMiddleware):
    """Baseline middleware observes usage only; it has no Stop/Steer behavior."""

    def __init__(self, meter):
        self.meter = meter
        self.tool_lock = asyncio.Lock()

    async def awrap_model_call(self, request, handler):
        return await self.meter.awrap_model_call(request, handler)

    async def awrap_tool_call(self, request, handler):
        async with self.tool_lock:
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
                self.model_factory(),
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

    def resubmit(self, task_id):
        self.generation += 1
        self.store.transition(task_id, Status.RUNNING)
        self._launch(task_id, {"messages": [HumanMessage(content=GOAL + "\n追加要求：" + STEER)]})


async def trial(settings, mode):
    moved, release = asyncio.Event(), asyncio.Event()

    def gated_tools(workspace):
        tools = create_tools(workspace)
        move = next(t for t in tools if t.name == "move_file")
        original = move.coroutine

        async def gated_move(**kwargs):
            result = await original(**kwargs)
            if not moved.is_set():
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
        task_id = (await service.create(GOAL))["id"]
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
            if mode == "enhanced":
                store.stop(task_id)
                store.add_steer(task_id, STEER)
                release.set()
                await service.workers[task_id]
                assert store.task(task_id)["status"] == "stopped"
                await service.continue_task(task_id)
            else:
                service.workers[task_id].cancel()
                await asyncio.gather(service.workers[task_id], return_exceptions=True)
                release.set()
                service.resubmit(task_id)
            await asyncio.wait_for(asyncio.shield(service.workers[task_id]), 300)
            detail = await service.detail(task_id)
            workspace = service.workspace(task_id)
            report = workspace.path("reports/project-report.md")
            checks = {
                "completed": detail["status"] == "completed",
                "markdown": report.exists(),
                "pdf": workspace.path("reports/project-report.pdf").exists(),
                "dependency_analysis": report.exists() and "依赖" in report.read_text(),
                "archive_preserved": workspace.path("archive/decision-2025.md").exists(),
                "cleanup": not workspace.path("tmp/debug.log").exists()
                and workspace.path(".trash/debug.log").exists(),
            }
            result = {
                "mode": mode,
                "task_id": task_id,
                "checks": checks,
                "success": all(checks.values()),
                "error": detail["error"],
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "after_intervention_seconds": round(time.monotonic() - intervention, 3),
                **detail["metrics"],
            }
            print(json.dumps(result, ensure_ascii=False), flush=True)
            return result
        finally:
            await service.close()
            store.close()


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
                sum(r["after_intervention_seconds"] for r in group) / count, 3
            ),
            "avg_model_calls": round(sum(r["model_calls"] for r in group) / count, 2),
            "avg_input_tokens": round(sum(r["input_tokens"] for r in group) / count, 1),
            "avg_output_tokens": round(sum(r["output_tokens"] for r in group) / count, 1),
        }
    return summary


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="test-results/comparison.json")
    parser.add_argument("--trials", type=int, default=1)
    args = parser.parse_args()
    if args.trials < 1:
        raise ValueError("--trials 必须大于等于 1")
    settings = Settings()
    base_dir = settings.data_dir / "comparisons" / str(uuid4())
    results = []
    for index in range(1, args.trials + 1):
        trial_settings = settings.model_copy(update={"data_dir": base_dir / f"trial-{index}"})
        for mode in ("baseline", "enhanced"):
            results.append({"trial": index} | await trial(trial_settings, mode))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            {
                "model": settings.model,
                "trials_per_mode": args.trials,
                "goal": GOAL,
                "steer": STEER,
                "summary": summarize(results),
                "results": results,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    assert all(r["success"] for r in results), "至少一组未完成验收条件，详见结果文件"


if __name__ == "__main__":
    asyncio.run(main())
