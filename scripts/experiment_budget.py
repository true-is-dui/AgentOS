"""实验专用共享预算：按峰时、未命中缓存价格预留，未知用量不退还预留。"""

import json
import sqlite3
from pathlib import Path

from agentos.domain import Conflict
from agentos.runtime import ControlMiddleware, RunService


def install_budget(path: Path, limit: float):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY, usd REAL, known INTEGER)")
    original = ControlMiddleware.awrap_model_call
    original_model = RunService._model

    def model(service):
        result = original_model(service)
        result.max_retries = 0
        return result

    async def guarded(self, request, handler):
        payload = {
            "messages": [m.model_dump(mode="json") for m in request.messages],
            "system": str(request.system_message),
            "tools": [
                {
                    "name": t.name,
                    "description": t.description,
                    "schema": t.args_schema.model_json_schema(),
                }
                for t in request.tools
            ],
        }
        # UTF-8 byte count plus protocol allowance conservatively bounds input tokens.
        byte_count = len(json.dumps(payload, ensure_ascii=False).encode()) + 16384
        reservation = (byte_count * 0.30 + 6000 * 1.20) / 1_000_000
        with db:
            db.execute("BEGIN IMMEDIATE")
            spent = db.execute("SELECT COALESCE(SUM(usd),0) FROM calls").fetchone()[0]
            if spent + reservation > limit:
                raise Conflict("实验预算不足以预留下一次模型请求，已停止调用")
            call_id = db.execute(
                "INSERT INTO calls(usd,known) VALUES (?,0)", (reservation,)
            ).lastrowid
        response = await original(self, request, handler)
        usage = [m.usage_metadata for m in response.result if m.type == "ai"]
        if usage and all(u is not None for u in usage):
            amount = (
                sum(u["input_tokens"] * 0.30 + u["output_tokens"] * 1.20 for u in usage) / 1_000_000
            )
            with db:
                db.execute("UPDATE calls SET usd=?,known=1 WHERE id=?", (amount, call_id))
        return response

    RunService._model = model
    ControlMiddleware.awrap_model_call = guarded


def create_live_app():
    import os

    from agentos.api import create_app
    from agentos.config import Settings

    install_budget(
        Path(os.environ["EXPERIMENT_BUDGET_FILE"]),
        float(os.environ.get("EXPERIMENT_BUDGET_USD", "2")),
    )
    settings = Settings(data_dir=Path(os.environ["EXPERIMENT_DATA_DIR"]), max_model_calls=24)
    return create_app(settings)
