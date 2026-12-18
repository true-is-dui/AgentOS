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
            CREATE TABLE IF NOT EXISTS pending_deletions (task_id TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS turns (
                task_id TEXT NOT NULL, turn_no INTEGER NOT NULL, goal TEXT NOT NULL,
                started_at TEXT NOT NULL, completed_at TEXT, PRIMARY KEY(task_id, turn_no)
            );
        """)

        self._migrate()

    def _migrate(self) -> None:
        columns = {r["name"] for r in self.db.execute("PRAGMA table_info(tasks)")}
        with self.db:
            self.db.execute("BEGIN")
            for name in ("provider", "model", "endpoint_id", "title"):
                if name not in columns:
                    self.db.execute(f"ALTER TABLE tasks ADD COLUMN {name} TEXT")
            if "turn_no" not in columns:
                for table in ("tasks", "events", "steers"):
                    self.db.execute(
                        f"ALTER TABLE {table} ADD COLUMN turn_no INTEGER NOT NULL DEFAULT 1"
                    )
                self.db.execute("""
                    INSERT INTO turns
                    SELECT id,1,goal,created_at,CASE WHEN status='completed' THEN updated_at END
                    FROM tasks
                """)
            # SQLite 修改联合主键需要重建表，旧记录全部属于第一轮。
            self._turn_table(
                "operations",
                "call_id",
                """
                call_id TEXT NOT NULL, name TEXT NOT NULL, args TEXT NOT NULL,
                status TEXT NOT NULL, plan TEXT NOT NULL, result TEXT
            """,
            )
            self._turn_table(
                "model_usage",
                "message_id",
                """
                message_id TEXT NOT NULL, input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL, seconds REAL NOT NULL
            """,
            )

    def _turn_table(self, table: str, key: str, fields: str) -> None:
        columns = {r["name"] for r in self.db.execute(f"PRAGMA table_info({table})")}
        if "turn_no" in columns:
            return
        if columns:
            self.db.execute(f"ALTER TABLE {table} RENAME TO {table}_single_turn")
        self.db.execute(f"""
            CREATE TABLE {table} (
                task_id TEXT NOT NULL, {fields}, turn_no INTEGER NOT NULL,
                PRIMARY KEY(task_id, turn_no, {key})
            )
        """)
        if columns:
            self.db.execute(f"INSERT INTO {table} SELECT *,1 FROM {table}_single_turn")
            self.db.execute(f"DROP TABLE {table}_single_turn")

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
            self.db.execute(
                "INSERT INTO turns SELECT id,1,goal,created_at,NULL FROM tasks WHERE id=?",
                (task_id,),
            )
            self._event(task_id, "created", {"goal": goal})
        self._notify(task_id, "task")

    def task(self, task_id: str, expected_turn: int | None = None) -> dict:
        row = self.db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise KeyError(task_id)
        if expected_turn is not None and row["turn_no"] != expected_turn:
            raise Conflict("会话已进入下一轮，请查看最新状态")
        return dict(row)

    def tasks(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM tasks ORDER BY created_at DESC")]

    def rename_task(self, task_id: str, title: str) -> dict:
        with self.db:
            self.db.execute("UPDATE tasks SET title=? WHERE id=?", (title, task_id))
            task = self.task(task_id)
        self._notify(task_id, "task")
        return task

    def search_tasks(self, query: str) -> list[str]:
        rows = self.db.execute(
            """
            SELECT id FROM tasks WHERE instr(lower(title), :q) OR instr(lower(model), :q)
            UNION SELECT task_id FROM turns WHERE instr(lower(goal), :q)
            UNION SELECT task_id FROM steers WHERE instr(lower(text), :q)
            UNION SELECT task_id FROM events
                WHERE kind='answer' AND instr(lower(json_extract(data, '$.answer')), :q)
            """,
            {"q": query.strip().lower()},
        )
        return [row[0] for row in rows]

    def delete_task(self, task_id: str) -> None:
        with self.db:
            self.db.execute("INSERT INTO pending_deletions VALUES (?)", (task_id,))
            for table in ("events", "steers", "turns", "operations", "model_usage"):
                self.db.execute(f"DELETE FROM {table} WHERE task_id=?", (task_id,))
            self.db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        self._notify(task_id, "task")

    def pending_deletions(self) -> list[str]:
        return [r[0] for r in self.db.execute("SELECT task_id FROM pending_deletions")]

    def finish_deletion(self, task_id: str) -> None:
        with self.db:
            self.db.execute("DELETE FROM pending_deletions WHERE task_id=?", (task_id,))

    def turns(self, task_id: str) -> list[dict]:
        return [
            dict(row)
            for row in self.db.execute(
                """
            SELECT t.turn_no,t.goal,t.started_at,t.completed_at,
                   CASE WHEN t.turn_no=s.turn_no THEN s.status ELSE 'completed' END AS status
            FROM turns t JOIN tasks s ON s.id=t.task_id
            WHERE t.task_id=? ORDER BY t.turn_no
        """,
                (task_id,),
            )
        ]

    def start_turn(self, task_id: str, after_turn: int, text: str) -> None:
        started = now()
        with self.db:
            changed = self.db.execute(
                "UPDATE tasks SET turn_no=turn_no+1,status=?,updated_at=?,error=NULL,"
                "stop_requested=0 "
                "WHERE id=? AND turn_no=? AND status=?",
                (Status.RUNNING, started, task_id, after_turn, Status.COMPLETED),
            ).rowcount
            if not changed:
                raise Conflict("会话状态已变化，请查看最新一轮后再发送")
            self.db.execute(
                "INSERT INTO turns VALUES (?,?,?,?,NULL)",
                (task_id, after_turn + 1, text, started),
            )
            self._event(task_id, "turn_started", {"goal": text})
        self._notify(task_id, "task")

    def transition(
        self, task_id: str, status: Status, *, error: str | None = None, steer: str | None = None
    ):
        with self.db:
            if steer is not None:
                self._insert_steer(task_id, self.task(task_id)["turn_no"], steer)
            self.db.execute(
                "UPDATE tasks SET status=?,error=?,updated_at=? WHERE id=?",
                (status, error, now(), task_id),
            )
            if status == Status.COMPLETED:
                self.db.execute(
                    "UPDATE turns SET completed_at=? WHERE task_id=? AND completed_at IS NULL",
                    (now(), task_id),
                )
            self._event(task_id, "status", {"status": status, "error": error})
        self._notify(task_id, "task")

    def stop(self, task_id: str, turn_no: int | None = None):
        task = self.task(task_id, turn_no)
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

    def add_steer(self, task_id: str, text: str, turn_no: int | None = None):
        task = self.task(task_id, turn_no)
        if task["status"] == Status.COMPLETED:
            raise Conflict("本轮已完成，请重新发送以开启下一轮")
        with self.db:
            self._insert_steer(task_id, task["turn_no"], text)
        self._notify(task_id, "task")

    def _insert_steer(self, task_id: str, turn_no: int, text: str) -> None:
        steer_id = str(uuid4())
        self.db.execute(
            "INSERT INTO steers(id,task_id,text,received_at,turn_no) VALUES (?,?,?,?,?)",
            (steer_id, task_id, text, now(), turn_no),
        )
        self._event(task_id, "steer_received", {"id": steer_id, "text": text})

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
            "INSERT INTO events(task_id,kind,data,created_at,turn_no) VALUES (?,?,?,?,?)",
            (
                task_id,
                kind,
                json.dumps(data, ensure_ascii=False),
                now(),
                self.task(task_id)["turn_no"],
            ),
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
                "INSERT OR IGNORE INTO model_usage VALUES (?,?,?,?,?,?)",
                (
                    task_id,
                    message_id,
                    usage.get("input_tokens", 0),
                    usage.get("output_tokens", 0),
                    seconds,
                    self.task(task_id)["turn_no"],
                ),
            )
        self._notify(task_id, "state")

    def metrics(self, task_id: str, turn_no: int | None = None) -> dict:
        return dict(
            self.db.execute(
                """
            SELECT COUNT(*) AS model_calls, COALESCE(SUM(input_tokens),0) AS input_tokens,
                   COALESCE(SUM(output_tokens),0) AS output_tokens,
                   COALESCE(SUM(seconds),0) AS model_seconds
            FROM model_usage WHERE task_id=? AND (? IS NULL OR turn_no=?)
        """,
                (task_id, turn_no, turn_no),
            ).fetchone()
        )

    def operation(self, task_id: str, call_id: str) -> dict | None:
        row = self.db.execute(
            "SELECT * FROM operations WHERE task_id=? AND call_id=? AND turn_no=?",
            (task_id, call_id, self.task(task_id)["turn_no"]),
        ).fetchone()
        if row is None:
            return None
        return dict(row) | {"plan": json.loads(row["plan"]), "args": json.loads(row["args"])}

    def prepare(self, task_id: str, call_id: str, name: str, args: dict, plan: dict):
        with self.db:
            self.db.execute(
                "INSERT INTO operations VALUES (?,?,?,?,?,?,NULL,?)",
                (
                    task_id,
                    call_id,
                    name,
                    json.dumps(args, sort_keys=True),
                    "prepared",
                    json.dumps(plan),
                    self.task(task_id)["turn_no"],
                ),
            )
        self._notify(task_id, "state")

    def reprepare(self, task_id: str, call_id: str, plan: dict):
        with self.db:
            self.db.execute(
                "UPDATE operations SET status='prepared',plan=?,result=NULL "
                "WHERE task_id=? AND call_id=? AND turn_no=?",
                (json.dumps(plan), task_id, call_id, self.task(task_id)["turn_no"]),
            )
        self._notify(task_id, "state")

    def fail_operation(self, task_id: str, call_id: str, error: str):
        with self.db:
            self.db.execute(
                "UPDATE operations SET status='failed',result=? "
                "WHERE task_id=? AND call_id=? AND turn_no=?",
                (error, task_id, call_id, self.task(task_id)["turn_no"]),
            )
        self._notify(task_id, "state")

    def finish(self, task_id: str, call_id: str, result: str):
        with self.db:
            self.db.execute(
                "UPDATE operations SET status='completed',result=? "
                "WHERE task_id=? AND call_id=? AND turn_no=?",
                (result, task_id, call_id, self.task(task_id)["turn_no"]),
            )
        self._notify(task_id, "state")

    def operations(self, task_id: str) -> list[dict]:
        operations = []
        rows = self.db.execute(
            "SELECT turn_no,call_id,name,args,status,result,plan FROM operations "
            "WHERE task_id=? ORDER BY rowid",
            (task_id,),
        )
        for row in rows:
            op = dict(row)
            op["args"] = args = json.loads(op["args"])
            before = json.loads(op.pop("plan")).get("before", {})
            path = args.get("destination") or args.get("path")
            if op["status"] == "completed" and path:
                op["target_path"] = str(Path(path))
                if op["name"] == "move_file":
                    op["change"] = "moved"
                elif path in before:
                    op["change"] = "created" if before[path] is None else "modified"
            operations.append(op)
        return operations
