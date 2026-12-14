"""用 SIGKILL 验证真实 LangGraph/SQLite 文件恢复；原始证据保存在输出目录。"""

import argparse
import asyncio
import ctypes
import json
import os
import signal
import struct
import subprocess
import sys
import time
from pathlib import Path

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from agentos.config import Settings
from agentos.demo import seed
from agentos.runtime import RunService
from agentos.store import Store
from agentos.workspace import digest

CALLS = {
    "move": ("move_file", {"source": "tmp/debug.log", "destination": "reports/result.txt"}),
    "write": ("write_file", {"path": "reports/result.txt", "content": "恢复后的中文报告"}),
    "pdf": ("render_pdf", {"source": "reports/source.md", "destination": "reports/result.pdf"}),
}
STAGES = ["before_prepare", "prepared", "file_changed", "completed", "external_change"]


class RecoveryModel(BaseChatModel):
    operation: str

    @property
    def _llm_type(self):
        return "deterministic-recovery"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, **kwargs):
        raise NotImplementedError

    async def _agenerate(self, messages, **kwargs):
        name, args = CALLS[self.operation]
        message = (
            AIMessage(content="完成")
            if any(m.type == "tool" for m in messages)
            else (
                AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": "file-call"}])
            )
        )
        return ChatResult(generations=[ChatGeneration(message=message)])


async def worker(root: Path, operation: str, stage: str, resume: bool):
    store = Store(root / "tasks.sqlite")
    async with AsyncSqliteSaver.from_conn_string(str(root / "checkpoints.sqlite")) as saver:
        await saver.setup()
        service = RunService(
            Settings(data_dir=root, _env_file=None),
            store,
            saver,
            lambda: RecoveryModel(operation=operation),
        )
        await service.recover()
        if not resume:

            def gate(position):
                if position == ("prepared" if stage == "external_change" else stage):
                    (root / "gate.json").write_text(
                        json.dumps(
                            {
                                "position": position,
                                "task_id": "fault-task",
                                "call_id": "file-call",
                                "operation": store.operation("fault-task", "file-call"),
                            }
                        ),
                        encoding="utf-8",
                    )
                    signal.pause()

            prepare, finish = store.prepare, store.finish

            def gated_prepare(*args, **kwargs):
                gate("before_prepare")
                prepare(*args, **kwargs)
                gate("prepared")

            def gated_finish(*args, **kwargs):
                gate("file_changed")
                finish(*args, **kwargs)
                gate("completed")

            store.prepare, store.finish = gated_prepare, gated_finish
            store.create("fault-task", "验证受控文件恢复")
            service._launch("fault-task", {"messages": [HumanMessage(content="执行文件操作")]})
        else:
            await service.continue_task("fault-task")
        try:
            await service.workers["fault-task"]
            detail = await service.detail("fault-task")
            (root / "detail.json").write_text(json.dumps(detail, ensure_ascii=False, indent=2))
        finally:
            await service.close()
            store.close()


class FileObserver:
    """父进程通过 Linux inotify 观察目标目录的真实替换和移动。"""

    def __init__(self, directory: Path):
        libc = ctypes.CDLL(None, use_errno=True)
        self.fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        if self.fd < 0 or libc.inotify_add_watch(self.fd, os.fsencode(directory), 0x80) < 0:
            raise OSError(ctypes.get_errno(), "无法启动文件变化观察")

    def drain(self):
        events = []
        while True:
            try:
                data = os.read(self.fd, 65536)
            except BlockingIOError:
                break
            offset = 0
            while offset < len(data):
                wd, mask, cookie, length = struct.unpack_from("iIII", data, offset)
                name = data[offset + 16 : offset + 16 + length].split(b"\0")[0].decode()
                events.append({"watch": wd, "mask": mask, "cookie": cookie, "name": name})
                offset += 16 + length
        return events


def trial(root: Path, operation: str, stage: str):
    root.mkdir(parents=True)
    workspace = root / "workspaces" / "fault-task"
    seed(workspace)
    reports = workspace / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "source.md").write_text("# 故障恢复报告\n\n中文正文与来源。")
    target = reports / ("result.pdf" if operation == "pdf" else "result.txt")
    if operation == "write":
        target.write_text("覆盖前内容")
    observer = FileObserver(reports)
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--worker",
        str(root),
        "--operation",
        operation,
        "--stage",
        stage,
    ]
    before = {"source": digest(workspace / "tmp/debug.log"), "target": digest(target)}
    with (root / "process.log").open("w") as log:
        process = subprocess.Popen(command, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 30
            while not (root / "gate.json").exists():
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError(f"故障位置未到达：{root}")
                time.sleep(0.01)
            process.kill()
            process.wait(timeout=10)
            assert process.returncode == -signal.SIGKILL
            gate = json.loads((root / "gate.json").read_text())
            killed = {"source": digest(workspace / "tmp/debug.log"), "target": digest(target)}
            if stage == "external_change":
                target.write_text("外部修改必须保留")
            started = time.monotonic()
            subprocess.run([*command, "--resume"], check=True, timeout=30, stdout=log, stderr=log)
            seconds = time.monotonic() - started
            mutations = observer.drain()
            detail = json.loads((root / "detail.json").read_text())
            after = {"source": digest(workspace / "tmp/debug.log"), "target": digest(target)}
            conflict = stage == "external_change"
            checks = {
                "status": detail["status"] == ("failed" if conflict else "completed"),
                "mutation_count": len(mutations) == (0 if conflict else 1),
                "result": target.read_text() == "外部修改必须保留"
                if conflict
                else (
                    after["target"]
                    == (gate["operation"] or {})
                    .get("plan", {})
                    .get("after", {})
                    .get(str(target.relative_to(workspace)), after["target"])
                    if stage in ("file_changed", "completed")
                    else target.is_file()
                ),
                "move_source": operation != "move"
                or (after["source"] == before["source"] if conflict else after["source"] is None),
            }
            return {
                "operation": operation,
                "stage": stage,
                "checks": checks,
                "success": all(checks.values()),
                "before": before,
                "killed": killed,
                "after": after,
                "mutations": mutations,
                "exit_code": process.returncode,
                "resume_process_seconds": seconds,
                "gate": gate,
                "task_id": "fault-task",
                "call_id": "file-call",
                "evidence": str(root),
            }
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            os.close(observer.fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--operation", choices=CALLS)
    parser.add_argument("--stage", choices=STAGES)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", type=Path, default=Path("test-results/fault-injection"))
    args = parser.parse_args()
    if args.worker:
        asyncio.run(worker(args.worker, args.operation, args.stage, args.resume))
        return
    args.output.mkdir(parents=True, exist_ok=True)
    results = []
    for operation in CALLS:
        for stage in STAGES:
            for repeat in range(args.repeats):
                result = trial(args.output / f"{operation}-{stage}-{repeat + 1}", operation, stage)
                results.append(result)
                (args.output / "results.json").write_text(
                    json.dumps(
                        {
                            "code_version": subprocess.check_output(
                                ["git", "rev-parse", "HEAD"], text=True
                            ).strip(),
                            "results": results,
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                )
                print(operation, stage, repeat + 1, result["checks"], flush=True)
    assert all(r["success"] for r in results), "存在未通过的故障恢复场景"


if __name__ == "__main__":
    main()
