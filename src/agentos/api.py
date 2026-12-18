import fcntl
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from agentos.config import Settings
from agentos.demo import DEMO_PROMPT
from agentos.domain import AnswerRequest, Conflict, CreateTask, RenameTask, StartTurn, SteerRequest
from agentos.runtime import RunService
from agentos.store import Store

STATIC = Path(__file__).parent / "static"
SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def _sse_frame(event: str, payload: object) -> str:
    if event == "ping":
        return ": keepalive\n\n"
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def create_app(settings: Settings | None = None, model_factory=None, tool_factory=None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        with (settings.data_dir / "runtime.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            store = Store(settings.data_dir / "tasks.sqlite")
            async with AsyncSqliteSaver.from_conn_string(
                str(settings.data_dir / "checkpoints.sqlite")
            ) as checkpointer:
                await checkpointer.setup()
                kwargs = {"tool_factory": tool_factory} if tool_factory else {}
                service = RunService(settings, store, checkpointer, model_factory, **kwargs)
                app.state.service = service
                await service.recover()
                try:
                    yield
                finally:
                    await service.close()
                    store.close()

    app = FastAPI(title="AgentOS", version="0.1.0", lifespan=lifespan)

    @app.exception_handler(Conflict)
    async def conflict_handler(request, exc):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(KeyError)
    async def missing_handler(request, exc):
        return JSONResponse(status_code=404, content={"detail": "任务不存在"})

    @app.get("/api/config")
    async def config():
        return {
            **settings.default.model_dump(),
            "choices": settings.choices(),
            "configured": bool(settings.key(settings.provider)),
            "demo_prompt": DEMO_PROMPT,
        }

    @app.get("/api/tasks")
    async def tasks(request: Request):
        return request.app.state.service.list_tasks()

    @app.get("/api/stream")
    async def stream_tasks(request: Request):
        service = request.app.state.service

        async def generate():
            async for event, payload in service.stream_tasks():
                if await request.is_disconnected():
                    break
                yield _sse_frame(event, payload)

        return StreamingResponse(generate(), media_type="text/event-stream", headers=SSE_HEADERS)

    @app.post("/api/tasks", status_code=201)
    async def create(body: CreateTask, request: Request):
        return await request.app.state.service.create(body.goal, body.selection)

    @app.get("/api/tasks/search")
    async def search_tasks(q: str, request: Request) -> list[str]:
        """按标题、模型或各轮用户输入查找会话 ID。"""
        return request.app.state.service.store.search_tasks(q)

    @app.patch("/api/tasks/{task_id}")
    async def rename(task_id: str, body: RenameTask, request: Request):
        """修改会话标题，保留原始目标和运行时间。"""
        return request.app.state.service.store.rename_task(task_id, body.title)

    @app.get("/api/tasks/{task_id}")
    async def detail(task_id: str, request: Request):
        return await request.app.state.service.detail(task_id)

    @app.delete(
        "/api/tasks/{task_id}",
        status_code=204,
        responses={
            202: {"description": "会话已移除，剩余清理将在重启时重试"},
            409: {"description": "会话仍在运行或轮次已变化"},
        },
    )
    async def delete_task(task_id: str, request: Request, turn_no: int | None = None):
        """删除会话及其全部轮次、检查点和工作区。"""
        done = await request.app.state.service.delete_task(task_id, turn_no)
        return Response(status_code=204 if done else 202)

    @app.get("/api/tasks/{task_id}/stream")
    async def stream_task(task_id: str, request: Request):
        service = request.app.state.service
        service.store.task(task_id)

        async def generate():
            async for event, payload in service.stream_task(task_id):
                if await request.is_disconnected():
                    break
                yield _sse_frame(event, payload)

        return StreamingResponse(generate(), media_type="text/event-stream", headers=SSE_HEADERS)

    @app.post("/api/tasks/{task_id}/turns", status_code=201)
    async def start_turn(task_id: str, body: StartTurn, request: Request):
        """在最近完成的轮次之后提交新指令。轮号或状态不匹配时返回 409。"""
        return await request.app.state.service.start_turn(task_id, body.after_turn, body.text)

    @app.post("/api/tasks/{task_id}/stop")
    async def stop(task_id: str, request: Request, turn_no: int | None = None):
        service = request.app.state.service
        service.stop(task_id, turn_no)
        return service.store.task(task_id)

    @app.post("/api/tasks/{task_id}/continue")
    async def continue_task(
        task_id: str, request: Request, turn_no: int | None = None, body: SteerRequest | None = None
    ):
        """从检查点继续。若附带新要求，先保存要求再恢复执行。"""
        service = request.app.state.service
        await service.continue_task(task_id, turn_no=turn_no, steer=body.text if body else None)
        return service.store.task(task_id)

    @app.post("/api/tasks/{task_id}/steer")
    async def steer(task_id: str, body: SteerRequest, request: Request, turn_no: int | None = None):
        service = request.app.state.service
        service.store.add_steer(task_id, body.text, turn_no)
        return service.store.task(task_id)

    @app.post("/api/tasks/{task_id}/answer")
    async def answer(task_id: str, body: AnswerRequest, request: Request):
        service = request.app.state.service
        await service.continue_task(task_id, body.answer, body.interrupt_id)
        return service.store.task(task_id)

    @app.get("/api/tasks/{task_id}/files/{path:path}")
    async def file(task_id: str, path: str, request: Request):
        try:
            target = request.app.state.service.workspace(task_id).path(path)
            if not target.is_file():
                return JSONResponse(status_code=404, content={"detail": "文件不存在"})
            media_type = "application/pdf" if target.suffix == ".pdf" else "text/plain"
            return FileResponse(
                target, media_type=media_type, headers={"X-Content-Type-Options": "nosniff"}
            )
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.get("/")
    async def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC, check_dir=False), name="static")
    return app


app = create_app()
