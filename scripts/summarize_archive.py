"""用仓库内的逐次记录复算实验指标，不调用模型。"""

import argparse
import json
from collections import Counter
from decimal import Decimal
from itertools import product
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1] / "experiments"
BATCHES = (
    "gpt-4.1-mini/initial",
    "gpt-4.1-mini/ordered",
    "gpt-5.5/paired",
    "deepseek/before-sync",
    "deepseek/sync",
)
MODES = ("baseline", "enhanced")


def load(name):
    return json.loads((ROOT / f"{name}.json").read_text(), parse_float=Decimal)


def paired(name):
    data = load(name)
    rows = data["results"]
    index = {(r["case"], r["trial"], r["mode"]): r for r in rows}
    pairs = list(product(data["cases"], range(1, data["trials_per_mode"] + 1)))
    if len(index) != len(rows) or set(index) != {(*p, m) for p in pairs for m in MODES}:
        raise ValueError(f"{name} 有缺失或重复的配对记录")
    deltas = []
    for case, trial in pairs:
        base, continued = (index[case, trial, mode] for mode in MODES)
        if base["success"] and continued["success"]:
            deltas.append(
                continued["after_intervention_seconds"] - base["after_intervention_seconds"]
            )
    print(f"{name}  {data['code_version'][:7]}")
    for mode in MODES:
        group = [r for r in rows if r["mode"] == mode]
        initial = sum(r["initial"]["success"] for r in group)
        passed = sum(r["success"] for r in group)
        tokens = sum(r["input_tokens"] + r["output_tokens"] for r in group)
        print(f"  {mode} 初判 {initial}/{len(group)}，复核 {passed}/{len(group)}，{tokens:,} Token")
    if deltas:
        faster = sum(x < 0 for x in deltas)
        print(f"  继续更快 {faster}/{len(deltas)} 对，干预后耗时差中位数 {median(deltas):+} 秒")


def recovery(name):
    data = load(f"recovery/{name}")
    rows = data["results"]
    passed = sum(r["success"] for r in rows)
    changes = Counter(len(r["mutations"]) for r in rows)
    counts = "，".join(
        f"文件变更 {n} 次的试验有 {count} 项" for n, count in sorted(changes.items())
    )
    print(f"{name}  {data['code_version'][:7]}  通过 {passed}/{len(rows)}，{counts}")


def figures(output):
    from plot_evidence import configure_fonts, control_chart, fault_chart, model_chart, paired_chart

    configure_fonts()
    output.mkdir(exist_ok=True, parents=True)
    for name in BATCHES:
        paired_chart(ROOT / f"{name}.json", output, name.replace("/", "-"))
    model_chart([ROOT / f"{name}.json" for name in BATCHES[1:3]], output)
    fault_chart(ROOT / "recovery/single-turn.json", output)
    control_chart(ROOT / "control", output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figures", type=Path, help="同时将图表写入指定目录")
    args = parser.parse_args()
    for batch in BATCHES:
        paired(batch)
    for name in ("single-turn", "revision-before-sync", "revision-sync"):
        recovery(name)
    if args.figures:
        figures(args.figures)


if __name__ == "__main__":
    main()
