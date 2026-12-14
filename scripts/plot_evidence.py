"""从原始实验记录生成汇报图表；不生成或补造缺失实验数据。"""

import argparse
import csv
import json
import subprocess
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

OP_NAMES = {"move": "移动", "write": "覆盖写入", "pdf": "PDF 生成"}
STAGE_NAMES = {
    "before_prepare": "准备记录之前",
    "prepared": "已准备，未修改文件",
    "file_changed": "文件已变，未登记结果",
    "completed": "已完成，未保存工具检查点",
    "external_change": "外部修改冲突",
}


def save(fig, output, name):
    fig.savefig(output / f"{name}.png", dpi=180, bbox_inches="tight")
    fig.savefig(output / f"{name}.svg", bbox_inches="tight")
    plt.close(fig)


def fault_chart(path, output):
    data = json.loads(path.read_text())
    rows = data["results"]
    operations = list(dict.fromkeys(row["operation"] for row in rows))
    stages = list(dict.fromkeys(row["stage"] for row in rows))
    cells = []
    totals = []
    for operation in operations:
        values = []
        for stage in stages:
            group = [r for r in rows if r["operation"] == operation and r["stage"] == stage]
            correct = sum(r["success"] for r in group)
            duplicates = sum(max(0, len(r["mutations"]) - 1) for r in group)
            values.append(f"{correct}/{len(group)} 通过\n重复修改 {duplicates} 次")
            totals.append(
                {
                    "operation": operation,
                    "stage": stage,
                    "passed": correct,
                    "attempts": len(group),
                    "duplicate_changes": duplicates,
                }
            )
        cells.append(values)
    fig, ax = plt.subplots(figsize=(13, 3.3))
    ax.axis("off")
    table = ax.table(
        cellText=cells,
        rowLabels=[OP_NAMES[name] for name in operations],
        colLabels=[STAGE_NAMES[s] for s in stages],
        loc="center",
        cellLoc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 3)
    ax.set_title(
        f"进程级故障恢复：{len(rows)} 次 SIGKILL 实验\n父进程通过 inotify 独立记录文件替换与移动",
        pad=22,
    )
    fig.text(0.1, 0.01, f"文件实现版本：{data['code_version'][:12]} | 原始数据：{path}", fontsize=8)
    save(fig, output, "fault-recovery")
    with (output / "fault-recovery.csv").open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(totals[0]))
        writer.writeheader()
        writer.writerows(totals)


def control_chart(directory, output):
    latencies = []
    chosen = None
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_text())
        events = data["detail"]["events"]
        for index, event in enumerate(events):
            if event["kind"] == "stop_requested":
                stopped = next(
                    (
                        e
                        for e in events[index + 1 :]
                        if e["kind"] == "status" and e["data"]["status"] == "stopped"
                    ),
                    None,
                )
                if stopped:
                    latencies.append(
                        {
                            "source": str(path),
                            "kind": "stop",
                            "seconds": (
                                datetime.fromisoformat(stopped["created_at"])
                                - datetime.fromisoformat(event["created_at"])
                            ).total_seconds(),
                        }
                    )
        for steer in data["detail"]["steers"]:
            if steer["applied_at"]:
                latencies.append(
                    {
                        "source": str(path),
                        "kind": "steer",
                        "seconds": (
                            datetime.fromisoformat(steer["applied_at"])
                            - datetime.fromisoformat(steer["received_at"])
                        ).total_seconds(),
                    }
                )
        if "test_stop_during_slow_tool" in data["fixture"]:
            chosen = data
    (output / "control-latencies.json").write_text(
        json.dumps(
            {
                "measurement": "受控模型的事件顺序实验，包含测试主动阻塞与暂停，不代表真实模型延迟",
                "records": latencies,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if chosen is None:
        return
    events = chosen["detail"]["events"]
    origin = datetime.fromisoformat(events[0]["created_at"])
    relevant = [
        e
        for e in events
        if e["kind"]
        in (
            "stop_requested",
            "steer_received",
            "steer_applied",
            "tool_started",
            "tool_finished",
            "status",
        )
    ]
    fig, ax = plt.subplots(figsize=(11, 4))
    labels = {
        "tool_started": "工具开始",
        "stop_requested": "收到 Stop",
        "steer_received": "收到追加要求",
        "tool_finished": "当前工具完成",
        "steer_applied": "追加要求注入模型上下文",
        "stopped": "已停止",
        "running": "继续运行",
        "completed": "任务完成",
    }
    for index, event in enumerate(relevant):
        x = (datetime.fromisoformat(event["created_at"]) - origin).total_seconds() * 1000
        label = labels[event["data"]["status"] if event["kind"] == "status" else event["kind"]]
        ax.scatter(x, index, color="#225f8c")
        ax.annotate(label, (x, index), xytext=(8, 0), textcoords="offset points", fontsize=9)
    ax.set_ylim(len(relevant), -1)
    ax.set_yticks([])
    ax.set_xlabel("任务创建后的毫秒数（包含测试主动等待，不表示真实模型响应时延）")
    ax.set_title("工具执行中收到 Stop 与 Steer：实际事件顺序")
    ax.margins(x=0.65)
    save(fig, output, "control-timeline")


def paired_chart(path, output):
    data = json.loads(path.read_text())
    rows = data["results"]
    pairs = []
    for case, trial in sorted({(r["case"], r["trial"]) for r in rows}):
        pair = {r["mode"]: r for r in rows if r["case"] == case and r["trial"] == trial}
        if len(pair) == 2 and all(r["success"] for r in pair.values()):
            pairs.append((case, trial, pair))
    fig, ax = plt.subplots(figsize=(10, max(3, len(pairs) * 0.55)))
    for index, (case, trial, pair) in enumerate(pairs):
        values = [pair[mode]["after_intervention_seconds"] for mode in ("baseline", "enhanced")]
        ax.plot(values, [index, index], color="#aab6c0")
        ax.scatter(values, [index, index], c=["#bd6d34", "#225f8c"])
    ax.set_yticks(range(len(pairs)), [f"{case} / {trial}" for case, trial, _ in pairs])
    ax.set_xlabel("Seconds after intervention; orange = resubmit, blue = continue")
    ax.set_title(f"Matched successful pairs: {len(pairs)}; total attempts: {len(rows)}")
    save(fig, output, "paired-latency")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--faults", type=Path, default=Path("test-results/fault-injection/results.json")
    )
    parser.add_argument("--control", type=Path, default=Path("test-results/control"))
    parser.add_argument("--comparison", type=Path)
    parser.add_argument("--output", type=Path, default=Path("test-results/figures"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    plt.rcParams["svg.fonttype"] = "none"
    font_path = subprocess.check_output(
        ["fc-match", "-f", "%{file}", "Noto Sans CJK SC,Microsoft YaHei"], text=True
    ).strip()
    font_manager.fontManager.addfont(font_path)
    plt.rcParams["font.family"] = [font_manager.FontProperties(fname=font_path).get_name()]
    if args.faults.exists():
        fault_chart(args.faults, args.output)
    if args.control.exists():
        control_chart(args.control, args.output)
    if args.comparison:
        paired_chart(args.comparison, args.output)
    print(args.output)


if __name__ == "__main__":
    main()
