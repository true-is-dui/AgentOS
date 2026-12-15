"""实验专用共享预算：按峰时、未命中缓存价格预留，未知用量不退还预留。"""

import json
import sqlite3
from pathlib import Path

from langchain_core.utils.function_calling import convert_to_openai_tool

from agentos.config import Settings
from agentos.domain import Conflict, Provider
from agentos.runtime import ControlMiddleware


def install_budget(path: Path, limit: float):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY, usd REAL, known INTEGER)")
    original = ControlMiddleware.awrap_model_call

    async def guarded(self, request, handler):
        payload = {
            "messages": [m.model_dump(mode="json") for m in request.messages],
            "system": str(request.system_message),
            "tools": [convert_to_openai_tool(t) for t in request.tools],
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

    ControlMiddleware.awrap_model_call = guarded


def experiment_settings(path: Path, limit: float | None, **kwargs) -> Settings:
    settings = Settings(max_retries=0, **kwargs)
    choice = settings.default
    settings.validate_choice(choice)
    settings.extra_models = []
    if choice.provider == Provider.OPENAI:
        if limit is not None:
            raise ValueError("OpenAI 实验只记录用量，请移除 DeepSeek 美元预算参数")
        settings.api_key = None
    else:
        if (
            choice.model != "deepseek-flash"
            or settings.endpoint(choice.provider) != "https://api.deepseek.com"
            or not limit
            or not 0 < limit < float("inf")
        ):
            raise ValueError("美元预算仅适用于官方 deepseek-flash，请提供已批准的正数预算")
        settings.openai_api_key = None
        install_budget(path, limit)
    return settings


def create_live_app():
    import os

    from agentos.api import create_app

    budget = os.environ.get("EXPERIMENT_BUDGET_USD")
    settings = experiment_settings(
        Path(os.environ.get("EXPERIMENT_BUDGET_FILE", "test-results/live-budget.sqlite")),
        float(budget) if budget else None,
        data_dir=Path(os.environ["EXPERIMENT_DATA_DIR"]),
        max_model_calls=24,
    )
    return create_app(settings)
