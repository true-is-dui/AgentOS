import json
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from agentos.domain import Conflict, ModelChoice, Status


def now() -> str:
    return datetime.now(UTC).isoformat()


class Store:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.listeners: list[Callable[[str, str], None]] = []
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY, goal TEXT NOT NULL, status TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                stop_requested INTEGER NOT NULL DEFAULT 0, error TEXT
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
                kind TEXT NOT NULL, data TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS steers (
                id TEXT PRIMARY KEY, task_id TEXT NOT NULL, text TEXT NOT NULL,
                received_at TEXT NOT NULL, applied_at TEXT
            );
            CREATE TABLE IF NOT EXISTS operations (
                task_id TEXT NOT NULL, call_id TEXT NOT NULL, name TEXT NOT NULL,
                args TEXT NOT NULL, status TEXT NOT NULL, plan TEXT NOT NULL,
                result TEXT, PRIMARY KEY(task_id, call_id)
            );
            CREATE TABLE IF NOT EXISTS model_usage (
                task_id TEXT NOT NULL, message_id TEXT NOT NULL,
                input_tokens INTEGER NOT NULL, output_tokens INTEGER NOT NULL,
                seconds REAL NOT NULL, PRIMARY KEY(task_id, message_id)
            );
        """)

        columns = {r["name"] for r in self.db.execute("PRAGMA table_info(tasks)")}
        with self.db:
            for name in ("provider", "model", "endpoint_id"):
                if name not in columns:
                    self.db.execute(f"ALTER TABLE tasks ADD COLUMN {name} TEXT")

    def close(self):
        self.db.close()

    def _notify(self, task_id: str, scope: str = "state"):
        for listener in list(self.listeners):
            listener(task_id, scope)

    def create(
        self,
        task_id: str,
        goal: str,
        choice: ModelChoice | None = None,
        endpoint_id: str | None = None,
    ):
        with self.db:
            self.db.execute(
                "INSERT INTO tasks(id,goal,status,created_at,updated_at,"
                "provider,model,endpoint_id) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (
                    task_id,
                    goal,
                    Status.RUNNING,
                    now(),
                    now(),
                    choice.provider if choice else None,
                    choice.model if choice else None,
                    endpoint_id,
                ),
            )
            self._event(task_id, "created", {"goal": goal})
        self._notify(task_id, "task")

    def task(self, task_id: str) -> dict:
        row = self.db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise KeyError(task_id)
        return dict(row)

    def tasks(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM tasks ORDER BY created_at DESC")]

    def transition(self, task_id: str, status: Status, *, error: str | None = None):
        with self.db:
            self.db.execute(
                "UPDATE tasks SET status=?,error=?,updated_at=? WHERE id=?",
                (status, error, now(), task_id),
            )
            self._event(task_id, "status", {"status": status, "error": error})
        self._notify(task_id, "task")

    def stop(self, task_id: str):
        task = self.task(task_id)
        if task["status"] in (Status.STOPPING, Status.STOPPED, Status.WAITING):
            return
        if task["status"] != Status.RUNNING:
            raise Conflict("仅运行中的任务可以停止")
        with self.db:
            self.db.execute(
                "UPDATE tasks SET stop_requested=1,status=?,updated_at=? WHERE id=?",
                (Status.STOPPING, now(), task_id),
            )
            self._event(task_id, "stop_requested", {})
        self._notify(task_id, "task")

    def clear_stop(self, task_id: str):
        with self.db:
            self.db.execute("UPDATE tasks SET stop_requested=0 WHERE id=?", (task_id,))
        self._notify(task_id, "state")

    def stop_token(self, task_id: str):
        return self.db.execute(
            "SELECT MAX(id) FROM events WHERE task_id=? AND kind='stop_requested'", (task_id,)
        ).fetchone()[0]

    def accept_answer(self, task_id: str, interrupt_id: str, answer: str):
        with self.db:
            self._event(task_id, "answer", {"interrupt_id": interrupt_id, "answer": answer})
            self.db.execute(
                "UPDATE tasks SET status=?,error=NULL,updated_at=? WHERE id=?",
                (Status.RUNNING, now(), task_id),
            )
            self._event(task_id, "status", {"status": Status.RUNNING, "error": None})
        self._notify(task_id, "task")

    def add_steer(self, task_id: str, text: str):
        if self.task(task_id)["status"] == Status.COMPLETED:
            raise Conflict("任务已经完成，请创建新任务")
        with self.db:
            steer_id = str(uuid4())
            self.db.execute(
                "INSERT INTO steers(id,task_id,text,received_at) VALUES (?,?,?,?)",
                (steer_id, task_id, text, now()),
            )
            self._event(task_id, "steer_received", {"id": steer_id, "text": text})
        self._notify(task_id, "state")

    def steers(self, task_id: str) -> list[dict]:
        return [
            dict(r)
            for r in self.db.execute(
                "SELECT * FROM steers WHERE task_id=? ORDER BY rowid", (task_id,)
            )
        ]

    def apply_steers(self, task_id: str, ids: list[str]):
        changed_any = False
        with self.db:
            for steer_id in ids:
                changed = self.db.execute(
                    "UPDATE steers SET applied_at=? WHERE id=? AND applied_at IS NULL",
                    (now(), steer_id),
                ).rowcount
                if changed:
                    changed_any = True
                    self._event(task_id, "steer_applied", {"id": steer_id})
        if changed_any:
            self._notify(task_id, "state")

    def _event(self, task_id: str, kind: str, data: dict):
        self.db.execute(
            "INSERT INTO events(task_id,kind,data,created_at) VALUES (?,?,?,?)",
            (task_id, kind, json.dumps(data, ensure_ascii=False), now()),
        )

    def event(self, task_id: str, kind: str, data: dict):
        with self.db:
            self._event(task_id, kind, data)
        self._notify(task_id, "task" if kind == "model_finished" else "state")

    def events(self, task_id: str) -> list[dict]:
        return [
            dict(r) | {"data": json.loads(r["data"])}
            for r in self.db.execute("SELECT * FROM events WHERE task_id=? ORDER BY id", (task_id,))
        ]

    def usage(self, task_id: str, message_id: str, usage: dict, seconds: float):
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO model_usage VALUES (?,?,?,?,?)",
                (
                    task_id,
                    message_id,
                    usage.get("input_tokens", 0),
                    usage.get("output_tokens", 0),
                    seconds,
                ),
            )
        self._notify(task_id, "state")

    def metrics(self, task_id: str) -> dict:
        return dict(
            self.db.execute(
                """
            SELECT COUNT(*) AS model_calls, COALESCE(SUM(input_tokens),0) AS input_tokens,
                   COALESCE(SUM(output_tokens),0) AS output_tokens,
                   COALESCE(SUM(seconds),0) AS model_seconds
            FROM model_usage WHERE task_id=?
        """,
                (task_id,),
            ).fetchone()
        )

    def operation(self, task_id: str, call_id: str) -> dict | None:
        row = self.db.execute(
            "SELECT * FROM operations WHERE task_id=? AND call_id=?", (task_id, call_id)
        ).fetchone()
        if row is None:
            return None
        return dict(row) | {"plan": json.loads(row["plan"]), "args": json.loads(row["args"])}

    def prepare(self, task_id: str, call_id: str, name: str, args: dict, plan: dict):
        with self.db:
            self.db.execute(
                "INSERT INTO operations VALUES (?,?,?,?,?,?,NULL)",
                (
                    task_id,
                    call_id,
                    name,
                    json.dumps(args, sort_keys=True),
                    "prepared",
                    json.dumps(plan),
                ),
            )
        self._notify(task_id, "state")

    def reprepare(self, task_id: str, call_id: str, plan: dict):
        with self.db:
            self.db.execute(
                "UPDATE operations SET status='prepared',plan=?,result=NULL "
                "WHERE task_id=? AND call_id=?",
                (json.dumps(plan), task_id, call_id),
            )
        self._notify(task_id, "state")

    def fail_operation(self, task_id: str, call_id: str, error: str):
        with self.db:
            self.db.execute(
                "UPDATE operations SET status='failed',result=? WHERE task_id=? AND call_id=?",
                (error, task_id, call_id),
            )
        self._notify(task_id, "state")

    def finish(self, task_id: str, call_id: str, result: str):
        with self.db:
            self.db.execute(
                "UPDATE operations SET status='completed',result=? WHERE task_id=? AND call_id=?",
                (result, task_id, call_id),
            )
        self._notify(task_id, "state")

    def operations(self, task_id: str) -> list[dict]:
        return [
            dict(r) | {"args": json.loads(r["args"])}
            for r in self.db.execute(
                "SELECT call_id,name,args,status,result FROM operations WHERE task_id=?",
                (task_id,),
            )
        ]
