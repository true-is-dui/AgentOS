"""Run the report's scenario against a running server, using its configured model."""

import argparse
import json
import time
from pathlib import Path

import httpx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--output", default="test-results/live-demo.json")
    args = parser.parse_args()
    client = httpx.Client(base_url=args.url, timeout=30)

    def post(path, body=None):
        response = client.post(path, json=body)
        response.raise_for_status()
        return response.json()

    config = client.get("/api/config").json()
    task = post("/api/tasks", {"goal": config["demo_prompt"]})
    task_id = task["id"]
    path = f"/api/tasks/{task_id}"
    started = time.monotonic()
    answered = stopped = steered = False
    last_status = None
    while time.monotonic() - started < 600:
        response = client.get(path)
        response.raise_for_status()
        task = response.json()
        if task["status"] != last_status:
            print(task_id, task["status"], flush=True)
            last_status = task["status"]
        if task["status"] == "waiting":
            question = task["question"]
            print("Question:", question["question"], flush=True)
            post(
                path + "/answer",
                {
                    "interrupt_id": question["interrupt_id"],
                    "answer": "仅清理 tmp/ 下的 .log 和 .tmp 文件，移动到 .trash/，其他资料保留。",
                },
            )
            answered = True
        if answered and not steered and task["status"] == "running":
            post(
                path + "/steer",
                {"text": "保留 archive/ 归档目录，报告新增依赖分析，请读取依赖清单。"},
            )
            steered = True
        moves = [op for op in task["operations"] if op["name"] == "move_file"]
        if answered and moves and not stopped and task["status"] == "running":
            post(path + "/stop")
            stopped = True
        if task["status"] == "stopped":
            print("Checkpoint:", task["checkpoint_id"], flush=True)
            post(path + "/continue")
        if task["status"] in ("completed", "failed"):
            break
        time.sleep(0.3)
    task["demo"] = {
        "answered": answered,
        "steered": steered,
        "stopped": stopped,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "model": task["model"],
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(task, ensure_ascii=False, indent=2))
    assert task["status"] == "completed", task.get("error")
    assert answered and stopped and steered, task["demo"]
    paths = [f["path"] for f in task["files"]]
    assert "archive/decision-2025.md" in paths
    assert "tmp/debug.log" not in paths and "tmp/notes.tmp" not in paths
    reports = [p for p in paths if p.endswith(".md") and p.startswith("reports/")]
    assert reports and any(p.endswith(".pdf") for p in paths)
    report = client.get(path + "/files/" + reports[0]).text
    assert "依赖" in report and "fastapi" in report.casefold()
    assert all(s["applied_at"] for s in task["steers"])
    assert len({op["call_id"] for op in task["operations"]}) == len(task["operations"])
    print(json.dumps(task["demo"] | task["metrics"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
