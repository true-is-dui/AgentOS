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
