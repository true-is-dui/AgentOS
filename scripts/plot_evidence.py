"""从原始实验记录生成汇报图表；不生成或补造缺失实验数据。"""

import argparse
import csv
import json
import subprocess
from datetime import datetime
from pathlib import Path
from statistics import median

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
    fig.text(0.1, 0.01, f"版本：{data['code_version'][:12]} | 数据：{path.name}", fontsize=8)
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


def paired_chart(path, output, filename="paired-latency"):
    data = json.loads(path.read_text())
    rows = data["results"]
    pairs = []
    for case, trial in sorted({(r["case"], r["trial"]) for r in rows}):
        pair = {r["mode"]: r for r in rows if r["case"] == case and r["trial"] == trial}
        if len(pair) == 2 and all(r["success"] for r in pair.values()):
            pairs.append((case, trial, pair))
    labels = {
        "dependencies": "增加依赖分析",
        "preserve_draft": "保留草稿",
        "replace_section": "替换章节",
    }
    fig, ax = plt.subplots(figsize=(10, max(4, len(pairs) * 0.65 + 2)))
    fig.subplots_adjust(bottom=0.27, left=0.22)
    for index, (case, trial, pair) in enumerate(pairs):
        values = [pair[mode]["after_intervention_seconds"] for mode in ("baseline", "enhanced")]
        ax.plot(values, [index, index], color="#aab6c0")
        ax.scatter(values, [index, index], c=["#bd6d34", "#225f8c"])
    ax.set_yticks(range(len(pairs)), [f"{labels[case]} · 第{n}对" for case, n, _ in pairs])
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=0.2)
    ax.set_xlabel("干预后耗时（秒）    橙色为重新提交，蓝色为保留状态继续")
    ax.set_title(f"{data['model']}   |   两组均通过的配对共 {len(pairs)} 对", pad=16)
    for index, (mode, name) in enumerate([("baseline", "重新提交"), ("enhanced", "保留状态")]):
        group = [r for r in rows if r["mode"] == mode]
        passed = sum(r["success"] for r in group)
        tokens = sum(r["input_tokens"] + r["output_tokens"] for r in group)
        fig.text(
            0.18,
            0.10 - index * 0.055,
            f"{name}    通过 {passed}/{len(group)}    未通过 {len(group) - passed}    "
            f"全部尝试已返回 {tokens:,} Token",
            fontsize=10,
        )
    fig.text(0.77, 0.05, data["code_version"][:10], fontsize=9)
    save(fig, output, filename)


def model_chart(paths, output):
    batches = [json.loads(path.read_text()) for path in paths]
    labels, passed, seconds, tokens = [], [], [], []
    for batch in batches:
        for mode, name in [("baseline", "重新提交"), ("enhanced", "保留状态")]:
            rows = [r for r in batch["results"] if r["mode"] == mode]
            if not rows:
                raise ValueError("模型对照图需要每批都包含重新提交和保留状态两组样本")
            labels.append(f"{batch['model']}  ·  {name}")
            passed.append(f"{sum(r['success'] for r in rows)}/{len(rows)}")
            seconds.append(median(r["elapsed_seconds"] for r in rows))
            tokens.append(sum(r["input_tokens"] + r["output_tokens"] for r in rows))
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.2), width_ratios=[1, 3, 3])
    fig.subplots_adjust(left=0.23, bottom=0.21, top=0.76)
    fig.suptitle("两批真实任务的验收、耗时与用量", fontsize=16, y=0.97)
    y = range(len(labels))
    axes[0].set_yticks(y, labels)
    axes[0].set_title("通过数", pad=10)
    for i, value in enumerate(passed):
        axes[0].text(0.5, i, value, ha="center", va="center")
    for ax, values, title, fmt in [
        (axes[1], seconds, "单次总耗时中位数（秒）", ".1f"),
        (axes[2], tokens, "整组返回 Token", ",d"),
    ]:
        bars = ax.barh(y, values, height=0.52, color=["#bd6d34", "#225f8c"])
        ax.set_xlim(0, max(values) * 1.4)
        ax.bar_label(bars, labels=[format(n, fmt) for n in values], padding=5)
        ax.set_title(title, pad=10)
        ax.set_yticks([])
    for ax in axes:
        ax.set_ylim(len(labels) - 0.5, -0.5)
        ax.set_xticks([])
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
    versions = "，".join(f"{b['model']} ({b['code_version'][:7]})" for b in batches)
    fig.text(0.04, 0.1, "含未通过样本。批次间的并发、提示词与运行时版本有差异。", fontsize=10)
    fig.text(0.04, 0.035, versions, fontsize=9)
    save(fig, output, "model-comparison")


def configure_fonts():
    plt.rcParams["svg.fonttype"] = "none"
    font_path = subprocess.check_output(
        ["fc-match", "-f", "%{file}", "Noto Sans CJK SC,Microsoft YaHei"], text=True
    ).strip()
    font_manager.fontManager.addfont(font_path)
    plt.rcParams["font.family"] = [font_manager.FontProperties(fname=font_path).get_name()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--faults", type=Path, default=Path("test-results/fault-injection/results.json")
    )
    parser.add_argument("--control", type=Path, default=Path("test-results/control"))
    parser.add_argument("--comparison", type=Path)
    parser.add_argument("--models", type=Path, nargs=2, help="两批真实任务的结果文件")
    parser.add_argument("--output", type=Path, default=Path("test-results/figures"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    configure_fonts()
    if args.faults.exists():
        fault_chart(args.faults, args.output)
    if args.control.exists():
        control_chart(args.control, args.output)
    if args.comparison:
        paired_chart(args.comparison, args.output)
    if args.models:
        model_chart(args.models, args.output)
    print(args.output)


if __name__ == "__main__":
    main()
