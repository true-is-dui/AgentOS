import hashlib

import pytest

from agentos.domain import Conflict
from agentos.store import Store
from agentos.workspace import Workspace


@pytest.fixture
def workspace(tmp_path):
    store = Store(tmp_path / "db.sqlite")
    store.create("test", "test")
    root = tmp_path / "workspace"
    root.mkdir()
    yield Workspace(root, "test", store)
    store.close()


def test_move_is_not_repeated_after_completion(workspace):
    workspace.path("source.md").write_text("资料")
    result = workspace.move("move", "source.md", "organized/file.md")
    assert workspace.move("move", "source.md", "organized/file.md") == result
    workspace.write("edit", "organized/file.md", "更新资料")
    workspace.move("move", "source.md", "organized/file.md")
    assert workspace.read("organized/file.md") == "更新资料"


def test_recovers_write_between_file_change_and_journal_commit(workspace):
    value = "中文报告"
    after = hashlib.sha256(value.encode()).hexdigest()
    workspace.store.prepare(
        "test",
        "write",
        "write_file",
        {"path": "report.md", "content": value},
        {"before": {"report.md": None}, "after": {"report.md": after}},
    )
    workspace.path("report.md").write_text(value)
    workspace.write("write", "report.md", value)
    assert workspace.store.operation("test", "write")["status"] == "completed"


def test_conflicting_prepared_write_is_rejected(workspace):
    workspace.store.prepare(
        "test",
        "write",
        "write_file",
        {"path": "report.md", "content": "报告"},
        {"before": {"report.md": None}, "after": {"report.md": "expected"}},
    )
    workspace.path("report.md").write_text("外部修改")
    with pytest.raises(Conflict):
        workspace.write("write", "report.md", "报告")
    assert workspace.read("report.md") == "外部修改"


@pytest.mark.parametrize("path", ["../secret", "/etc/passwd", "folder/../../secret", "..\\secret"])
def test_rejects_path_escape(workspace, path):
    with pytest.raises(ValueError):
        workspace.path(path)


def test_rejects_symlink(workspace, tmp_path):
    workspace.path("link").symlink_to(tmp_path)
    with pytest.raises(ValueError):
        workspace.path("link/secret")


def test_pdf_and_text_search(workspace):
    workspace.write("text", "report.md", "# 项目报告\n\n## 依赖分析\n\nFastAPI 提供接口。\n")
    assert "report.md:5:" in workspace.search("FastAPI")
    workspace.pdf("pdf", "report.md", "report.pdf")
    assert workspace.path("report.pdf").read_bytes().startswith(b"%PDF")
    assert workspace.pdf("pdf", "report.md", "report.pdf")


async def test_render_pdf_tool_reuses_completed_without_rerender(workspace, monkeypatch):
    from types import SimpleNamespace

    from agentos.tools import create_tools

    workspace.write("text", "report.md", "# 报告\n")
    expected = workspace.pdf("pdf-1", "report.md", "report.pdf", data=b"%PDF-1.4\nfirst")
    workspace.path("report.md").unlink()

    def fail_render(_source):
        raise AssertionError("已完成操作重放时不应重新渲染 PDF")

    monkeypatch.setattr(workspace, "render", fail_render)
    render_tool = next(t for t in create_tools(workspace) if t.name == "render_pdf")
    reused = await render_tool.coroutine(
        source="report.md",
        destination="report.pdf",
        runtime=SimpleNamespace(tool_call_id="pdf-1"),
    )
    assert reused == expected


def test_prepared_pdf_replay_accepts_fresh_render_bytes_and_still_detects_conflict(workspace):
    workspace.write("text", "report.md", "# 报告\n")
    workspace.store.prepare(
        "test",
        "pdf-2",
        "render_pdf",
        {"source": "report.md", "destination": "report.pdf"},
        {"before": {"report.pdf": None}, "after": {"report.pdf": "older-render-digest"}},
    )
    fresh = b"%PDF-1.4\nrerendered-bytes"
    workspace.pdf("pdf-2", "report.md", "report.pdf", data=fresh)
    assert workspace.path("report.pdf").read_bytes() == fresh
    operation = workspace.store.operation("test", "pdf-2")
    assert operation["status"] == "completed"
    assert operation["plan"]["after"]["report.pdf"] == hashlib.sha256(fresh).hexdigest()

    workspace.store.prepare(
        "test",
        "pdf-3",
        "render_pdf",
        {"source": "report.md", "destination": "other.pdf"},
        {"before": {"other.pdf": None}, "after": {"other.pdf": "expected-digest"}},
    )
    workspace.path("other.pdf").write_bytes(b"%PDF-1.4\nexternal-change")
    with pytest.raises(Conflict):
        workspace.pdf("pdf-3", "report.md", "other.pdf", data=b"%PDF-1.4\nfresh")


def test_failed_write_marks_operation_failed_instead_of_prepared(workspace):
    workspace.path("README.md").write_text("existing")
    with pytest.raises(OSError):
        workspace.write("bad-write", "README.md/sub.md", "内容")
    operation = workspace.store.operation("test", "bad-write")
    assert operation["status"] == "failed"
    assert operation["result"]


@pytest.mark.parametrize("changed", ["report.md", "report.pdf"])
async def test_pdf_render_rejects_external_changes(workspace, monkeypatch, changed):
    from types import SimpleNamespace

    from agentos.tools import create_tools

    workspace.path("report.md").write_text("原始正文")

    def render(_):
        workspace.path(changed).write_text("外部修改")
        return b"%PDF-original"

    monkeypatch.setattr(workspace, "render", render)
    render_tool = next(t for t in create_tools(workspace) if t.name == "render_pdf")
    with pytest.raises(Conflict, match="渲染期间"):
        await render_tool.coroutine(
            source="report.md",
            destination="report.pdf",
            runtime=SimpleNamespace(tool_call_id="pdf"),
        )
    assert workspace.read(changed) == "外部修改"


def test_prepared_move_rejects_external_directory_at_destination(workspace):
    workspace.path("source.md").write_text("资料")
    original = hashlib.sha256("资料".encode()).hexdigest()
    workspace.store.prepare(
        "test",
        "move",
        "move_file",
        {"source": "source.md", "destination": "target.md"},
        {
            "before": {"source.md": original, "target.md": None},
            "after": {"source.md": None, "target.md": original},
        },
    )
    workspace.path("target.md").mkdir()
    with pytest.raises(Conflict):
        workspace.move("move", "source.md", "target.md")
    assert workspace.read("source.md") == "资料"
