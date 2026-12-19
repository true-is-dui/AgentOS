"""将仓库里的示例会话和工作区恢复到空目录。"""

import argparse
import json
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from langchain_core.messages import messages_from_dict
from langgraph.checkpoint.sqlite import SqliteSaver

from agentos.config import Settings
from agentos.demo import DEMO_FILES
from agentos.store import Store

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def workspace_files() -> dict[str, bytes]:
    files = [text.encode() for text in DEMO_FILES.values()]
    files.extend(
        p.read_bytes() for p in (EXAMPLES / "reports").glob("*/*") if p.suffix in {".md", ".pdf"}
    )
    return {sha256(content).hexdigest(): content for content in files}


def restore_workspace(root: Path, manifest: dict[str, str | None], contents: dict[str, bytes]):
    for name, digest in manifest.items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or "\\" in name:
            raise ValueError(f"工作区路径无效：{name}")
        target = root / path
        if digest is None:
            target.mkdir(parents=True)
            continue
        if digest not in contents:
            raise ValueError(f"找不到与归档指纹匹配的文件：{name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(contents[digest])


def restore_records(db: sqlite3.Connection, sample: dict):
    task = sample["task"]
    for table in ("tasks", "turns", "events", "steers", "operations", "model_usage"):
        # 列名来自当前数据库，样例中的内容仅作为绑定参数。
        columns = [r["name"] for r in db.execute(f"PRAGMA table_info({table})")]
        params = ",".join(":" + name for name in columns)
        sql = f"INSERT INTO {table} ({','.join(columns)}) VALUES ({params})"
        rows = [task] if table == "tasks" else sample[table]
        for record in rows:
            row = record | {"task_id": task["id"]}
            for key in ("data", "args", "plan"):
                if key in row:
                    row[key] = json.dumps(row[key], ensure_ascii=False, sort_keys=key == "args")
            db.execute(sql, row)


def restore_checkpoint(saver: SqliteSaver, sample: dict):
    checkpoint = sample["checkpoint"]
    channels = checkpoint["channel_values"]
    channels["messages"] = messages_from_dict(channels["messages"])
    config = saver.put(
        {"configurable": {"thread_id": sample["task"]["id"], "checkpoint_ns": ""}},
        checkpoint,
        sample["metadata"],
        checkpoint["channel_versions"],
    )
    for node_id, channel, value in sample["pending_writes"]:
        saver.put_writes(config, [(channel, value)], node_id)


def import_examples(target: Path) -> int:
    if target.is_symlink() or (target.exists() and (not target.is_dir() or any(target.iterdir()))):
        raise ValueError(f"目标目录已占用，请指定新的空目录：{target}")
    sources = sorted((EXAMPLES / "conversations").glob("*.json"))
    if not sources:
        raise ValueError("未找到示例会话")
    contents = workspace_files()
    target.parent.mkdir(parents=True, exist_ok=True)
    # 两个 SQLite 库与工作区全部恢复成功后，才让服务看到这个目录。
    with TemporaryDirectory(dir=target.parent, prefix=".agentos-") as tmp:
        root = Path(tmp)
        with (
            closing(Store(root / "tasks.sqlite")) as store,
            store.db,
            SqliteSaver.from_conn_string(str(root / "checkpoints.sqlite")) as saver,
        ):
            for source in sources:
                sample = json.loads(source.read_text())
                task_id = sample["task"]["id"]
                if str(UUID(task_id)) != task_id:
                    raise ValueError(f"无效的会话 ID：{source.name}")
                restore_workspace(root / "workspaces" / task_id, sample["files"], contents)
                restore_records(store.db, sample)
                restore_checkpoint(saver, sample)
        root.rename(target)
    return len(sources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, help="目标目录，默认使用服务的数据目录")
    args = parser.parse_args()
    target = args.data_dir or Settings().data_dir
    try:
        count = import_examples(target)
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(f"已将 {count} 条示例会话导入 {target}")


if __name__ == "__main__":
    main()
