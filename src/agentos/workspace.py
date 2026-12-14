import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import markdown
import nh3
from weasyprint import HTML

from agentos.domain import Conflict
from agentos.store import Store


def digest(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def deny_resource(url, **kwargs):
    raise ValueError("报告不允许加载外部资源")


class Workspace:
    def __init__(self, root: Path, task_id: str, store: Store):
        self.root = root.resolve()
        self.task_id = task_id
        self.store = store

    def path(self, relative: str) -> Path:
        path = Path(relative)
        if path.is_absolute() or ".." in path.parts or "\\" in relative:
            raise ValueError("只能使用工作区内的相对路径")
        target = self.root / path
        if not target.resolve().is_relative_to(self.root):
            raise ValueError("路径超出任务工作区")
        if any(p.is_symlink() for p in [target, *target.parents] if p != self.root.parent):
            raise ValueError("工作区不允许访问符号链接")
        return target

    def files(self) -> list[dict]:
        return [
            {"path": str(p.relative_to(self.root)), "size": p.stat().st_size}
            for p in sorted(self.root.rglob("*"))
            if p.is_file() and not p.is_symlink() and self.path(str(p.relative_to(self.root)))
        ]

    def read(self, path: str) -> str:
        target = self.path(path)
        if target.stat().st_size > 200_000:
            raise ValueError("单次读取限 200 KB，请先缩小资料范围")
        return target.read_text(encoding="utf-8")

    def search(self, query: str) -> str:
        result = subprocess.run(
            [
                "rg",
                "--line-number",
                "--fixed-strings",
                "--max-count",
                "20",
                "--max-filesize",
                "200K",
                "--glob",
                "!.trash/**",
                "--",
                query,
                ".",
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode not in (0, 1):
            raise ValueError("检索失败，请检查工作区中的文本文件")
        return result.stdout[:24000] or "没有匹配内容"

    def _atomic_write(self, path: Path, content: bytes):
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".agentos-", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def _verify(self, hashes: dict) -> bool:
        return all(
            (not self.path(name).exists()) if value is None else digest(self.path(name)) == value
            for name, value in hashes.items()
        )

    def _reuse_or_recover(self, call_id: str, name: str, args: dict) -> str | None:
        operation = self.store.operation(self.task_id, call_id)
        if not operation:
            return None
        if operation["name"] != name or operation["args"] != args:
            raise Conflict("同一工具调用标识对应了不同操作")
        if operation["status"] == "completed":
            # Later operations may legitimately have changed these paths.
            self.store.event(
                self.task_id,
                "operation_reused",
                {
                    "call_id": call_id,
                    "files_match": self._verify(operation["plan"]["after"]),
                },
            )
            return operation["result"]
        before, after = operation["plan"]["before"], operation["plan"]["after"]
        if operation["status"] == "prepared" and self._verify(after):
            result = json.dumps({"operation": name, "paths": list(after)}, ensure_ascii=False)
            self.store.finish(self.task_id, call_id, result)
            self.store.event(self.task_id, "operation_recovered", {"call_id": call_id})
            return result
        if not self._verify(before):
            raise Conflict("文件状态与操作记录冲突，请检查工作区后再继续")
        return None

    def _operation(
        self,
        call_id: str,
        name: str,
        args: dict,
        before: dict,
        after: dict,
        action,
        *,
        update_after: bool = False,
    ):
        reused = self._reuse_or_recover(call_id, name, args)
        if reused is not None:
            return reused
        operation = self.store.operation(self.task_id, call_id)
        if operation:
            before = operation["plan"]["before"]
            if not update_after:
                after = operation["plan"]["after"]
            if update_after or operation["status"] == "failed":
                self.store.reprepare(self.task_id, call_id, {"before": before, "after": after})
        else:
            self.store.prepare(
                self.task_id, call_id, name, args, {"before": before, "after": after}
            )
        try:
            action()
        except (ValueError, OSError) as exc:
            if self._verify(before):
                self.store.fail_operation(self.task_id, call_id, str(exc))
            raise
        if not self._verify(after):
            raise Conflict("文件操作结果与预期指纹不一致")
        result = json.dumps({"operation": name, "paths": list(after)}, ensure_ascii=False)
        self.store.finish(self.task_id, call_id, result)
        return result

    def move(self, call_id: str, source: str, destination: str) -> str:
        src, dst = self.path(source), self.path(destination)
        args = {"source": source, "destination": destination}
        existing = self.store.operation(self.task_id, call_id)
        if existing:
            before, after = existing["plan"]["before"], existing["plan"]["after"]
        else:
            if not src.is_file() or dst.exists() or src == dst:
                raise ValueError("移动要求源文件存在且目标文件不存在")
            before = {source: digest(src), destination: None}
            after = {source: None, destination: digest(src)}

        def action():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(src, dst)

        return self._operation(call_id, "move_file", args, before, after, action)

    def write(self, call_id: str, path: str, content: str) -> str:
        target = self.path(path)
        if target.is_dir():
            raise ValueError("写入目标必须是文件")
        data = content.encode("utf-8")
        return self._operation(
            call_id,
            "write_file",
            {"path": path, "content": content},
            {path: digest(target)},
            {path: hashlib.sha256(data).hexdigest()},
            lambda: self._atomic_write(target, data),
        )

    def reuse_pdf(self, call_id: str, source: str, destination: str) -> str | None:
        if not destination.endswith(".pdf") or source == destination:
            raise ValueError("PDF 输出路径必须以 .pdf 结尾")
        self.path(destination)
        return self._reuse_or_recover(
            call_id, "render_pdf", {"source": source, "destination": destination}
        )

    def pdf(
        self,
        call_id: str,
        source: str,
        destination: str,
        data: bytes | None = None,
        expected: dict | None = None,
    ) -> str:
        reused = self.reuse_pdf(call_id, source, destination)
        if reused is not None:
            return reused
        target = self.path(destination)
        if data is None:
            data = self.render(self.read(source))
        if expected is not None and not self._verify(expected):
            raise Conflict("PDF 渲染期间源文件或目标文件发生修改，请检查工作区后再继续")
        before = expected or {destination: digest(target)}
        return self._operation(
            call_id,
            "render_pdf",
            {"source": source, "destination": destination},
            before,
            before | {destination: hashlib.sha256(data).hexdigest()},
            lambda: self._atomic_write(target, data),
            update_after=True,
        )

    @staticmethod
    def render(source: str) -> bytes:
        body = nh3.clean(
            markdown.markdown(source, extensions=["tables", "fenced_code"]),
            tags={
                "p",
                "h1",
                "h2",
                "h3",
                "h4",
                "h5",
                "h6",
                "ul",
                "ol",
                "li",
                "strong",
                "em",
                "code",
                "pre",
                "blockquote",
                "table",
                "thead",
                "tbody",
                "tr",
                "th",
                "td",
                "hr",
                "br",
                "a",
            },
            attributes={"a": {"href"}},
            url_schemes={"http", "https"},
        )
        document = (
            """<!doctype html><html lang="zh"><meta charset="utf-8"><style>
            @page { size: A4; margin: 20mm; @bottom-center { content: counter(page); } }
            body { font: 11pt 'Noto Sans CJK SC', 'Noto Sans SC', sans-serif; line-height: 1.65; }
            h1 { font-size: 22pt; } h2 { font-size: 16pt; } h3 { font-size: 13pt; }
            h1,h2,h3 { break-after: avoid; } p,li { overflow-wrap: anywhere; }
            pre { white-space: pre-wrap; font-size: 9pt; } table { border-collapse: collapse; }
            td,th { border-bottom: 1px solid #aaa; padding: 6px; text-align: left; }
            tr { break-inside: avoid; } thead { display: table-header-group; }
            blockquote { border-left: 2px solid #aaa; margin-left: 0; padding-left: 12px; }
        </style>"""
            + body
            + "</html>"
        )
        return HTML(string=document, url_fetcher=deny_resource).write_pdf()
