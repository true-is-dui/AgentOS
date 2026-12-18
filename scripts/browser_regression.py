"""构建前端后运行真实 HTTP/SSE 浏览器回归，使用确定性模型，无 API 计费。"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright


def exercise(url, output):
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(
            viewport={"width": 1440, "height": 1000}, record_video_dir=str(output / "video")
        )
        page = context.new_page()
        page.add_init_script("""
            window.__sseTokens = [];
            const NativeEventSource = window.EventSource;
            window.EventSource = class extends NativeEventSource {
                constructor(...args) {
                    super(...args);
                    this.addEventListener('token', event => window.__sseTokens.push(event.data));
                }
            };
        """)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)

        goal_input = page.locator("#goal-input")

        def create(goal, model=None, *, keyboard=False):
            page.locator("#new-task").click()
            if model:
                page.locator(".el-select").click()
                page.get_by_role("option", name=model).click()
            page.locator("#goal-input").fill(goal)
            with page.expect_response(
                lambda r: r.url.endswith("/api/tasks") and r.request.method == "POST"
            ) as created:
                if keyboard:
                    goal_input.press("Enter")
                else:
                    page.locator("#create-submit").click()
            return created.value.json()["id"]

        expect(page.locator("#new-task-view")).to_be_visible()
        expect(goal_input).to_be_focused()
        expect(goal_input).to_have_value("")
        expect(page.locator("#create-submit")).to_be_disabled()
        pane = page.locator(".navigation")
        separator = page.get_by_role("separator", name="调整侧栏宽度")
        collapse = page.get_by_role("button", name="收起任务列表")
        magnifier = page.get_by_role("button", name="搜索会话")
        assert magnifier.bounding_box()["x"] < collapse.bounding_box()["x"]
        default_width = pane.bounding_box()["width"]
        separator.hover()
        page.mouse.down()
        page.mouse.move(default_width + 80, 320, steps=6)
        page.mouse.up()
        resized = pane.bounding_box()["width"]
        assert resized > default_width + 70
        page.reload()
        expect(goal_input).to_be_focused()
        assert pane.bounding_box()["width"] == resized
        composer = page.locator("#new-task-view .composer")
        original = composer.bounding_box()
        collapse.click()
        expect(pane).to_be_hidden()
        assert composer.bounding_box()["y"] == original["y"]
        page.get_by_role("button", name="任务列表", exact=True).click()
        page.wait_for_function(
            "document.querySelector('.navigation').getBoundingClientRect().x === 0"
        )
        assert composer.bounding_box() == original
        separator.dblclick()
        expect(separator).to_have_attribute("aria-valuenow", str(int(default_width)))
        goal_input.fill("第一行")
        goal_input.press("Shift+Enter")
        expect(goal_input).to_have_value("第一行\n")
        goal_input.dispatch_event("keydown", {"key": "Enter", "isComposing": True})
        page.locator("#use-demo").click()
        expect(goal_input).not_to_have_value("")
        expect(page.locator("#create-submit")).to_be_enabled()
        assert page.request.get(f"{url}/api/tasks").json() == []
        page.screenshot(path=str(output / "new-task.png"))
        first = create("整理资料并询问清理范围")
        expect(page.locator("#question-panel")).to_be_visible()
        fresh = context.new_page()
        fresh.goto(url)
        expect(fresh.locator(".task-item")).to_have_count(1)
        expect(fresh.locator("#goal-input")).to_be_focused()
        expect(fresh.locator(".task-item[aria-current=true]")).to_have_count(0)
        fresh.locator(".task-item").click()
        expect(fresh.locator("#question-panel")).to_be_visible()
        fresh.locator("#new-task").click()
        expect(fresh.locator("#goal-input")).to_be_visible()
        fresh.reload()
        expect(fresh.locator("#goal-input")).to_be_focused()
        fresh.close()
        question = page.request.get(f"{url}/api/tasks/{first}").json()["question"]
        page.reload()
        expect(page.locator("#question-panel")).to_be_visible()
        assert page.request.get(f"{url}/api/tasks/{first}").json()["question"] == question
        page.locator("#steer-text").fill("尚未发送的任务草稿")
        page.locator("#new-task").click()
        expect(page.locator("#new-task-view")).to_be_visible()
        expect(page.locator("#inspector")).to_be_hidden()
        expect(page.locator("#question-panel")).to_be_hidden()
        expect(page.locator(".task-item[aria-current=true]")).to_have_count(0)
        expect(goal_input).to_have_value("")
        goal_input.fill("保留已有的任务目标")
        page.get_by_role("button", name="只读检索", exact=True).click()
        expect(goal_input).not_to_have_value("保留已有的任务目标")
        page.get_by_role("button", name="撤销").click()
        expect(goal_input).to_have_value("保留已有的任务目标")
        expect(page.get_by_role("button", name="返回原任务")).to_have_count(0)
        expect(page.locator('#connection-label, .sidebar a[href="/docs"]')).to_have_count(0)
        page.locator(".task-item").filter(has_text="整理资料并询问清理范围").click()
        expect(page.locator("#question-panel")).to_be_visible()
        expect(page.locator("#steer-text")).to_have_value("尚未发送的任务草稿")
        second = create("明确读取 README.md，无需提问", "openai / gpt-4.1-mini", keyboard=True)
        expect(page.locator("#task-model")).to_have_text("openai / gpt-4.1-mini")
        expect(page.locator("#task-status")).to_have_text("已完成")
        expect(page.locator("#question-panel")).to_have_count(0)
        expect(page.locator("#task-goal")).to_have_text("明确读取 README.md，无需提问")
        page.keyboard.press("Control+k")
        search = page.get_by_role("textbox", name="搜索标题、消息、模型或状态")
        expect(search).to_be_focused()
        search.fill("等待确认")
        expect(page.locator(".task-item")).to_have_count(1)
        search.press("Escape")
        expect(page.locator(".task-item")).to_have_count(2)
        page.locator(".task-item").filter(has_text="整理资料并询问清理范围").click()
        expect(page.locator("#question-panel")).to_be_visible()
        expect(page.locator("#steer-text")).to_have_value("尚未发送的任务草稿")
        expect(page.locator("#task-model")).to_have_text("deepseek / deepseek-flash")
        page.screenshot(path=str(output / "waiting.png"), full_page=True)
        page.locator("#custom-answer").fill("仅清理 tmp，保留归档")
        expect(page.get_by_role("radio", name="使用自定义回答")).to_be_checked()
        page.get_by_text("保留全部", exact=True).click()
        expect(page.get_by_role("radio", name="保留全部")).to_be_checked()
        page.locator("#custom-answer").focus()
        expect(page.get_by_role("radio", name="使用自定义回答")).to_be_checked()
        page.locator("#answer-submit").click()
        expect(page.locator("#task-status")).to_have_text("运行中")
        context.set_offline(True)
        httpx.post(url + "/test/disconnect").raise_for_status()
        expect(page.locator("#connection-banner")).to_be_visible(timeout=15000)
        context.set_offline(False)
        expect(page.locator("#connection-banner")).to_have_count(0, timeout=20000)
        expect(page.locator("#steer-text")).to_have_value("尚未发送的任务草稿")
        page.locator("#steer-text").fill("保留归档目录，报告新增依赖分析")
        expect(page.locator("#stop-task")).to_be_visible()
        page.locator("#steer-submit").click()
        page.locator("#stop-task").click()
        expect(page.locator("#task-status")).to_have_text("已停止")
        page.reload()
        expect(page.locator("#task-status")).to_have_text("已停止")
        expect(page.locator("#steer-text")).to_have_value("")
        page.screenshot(path=str(output / "stopped.png"), full_page=True)
        expect(page.locator("#continue-task")).to_have_text("继续运行")
        page.locator("#steer-text").fill("保留来源引用")
        page.get_by_role("button", name="仅追加").click()
        expect(page.locator("#task-status")).to_have_text("已停止")
        page.locator("#steer-text").fill("同步更新 PDF")
        expect(page.locator("#continue-task")).to_have_text("发送并继续")
        page.locator("#continue-task").click()
        expect(page.locator("#task-status")).to_have_text("已完成", timeout=30000)
        expect(page.locator("#steer-history")).to_be_visible()
        expect(page.locator("#steer-history")).to_contain_text("已生效")
        expect(page.locator("#steer-history")).to_contain_text("已接收")
        expect(page.locator("#steer-history .user").first).to_have_text("仅清理 tmp，保留归档")
        step = page.locator("#steer-history .step").first
        expect(step.locator(".details")).to_be_hidden()
        step.locator("summary").click()
        expect(step.locator(".details")).to_be_visible()
        step.locator("summary").click()
        expect(step.locator(".details")).to_be_hidden()
        expect(page.locator("#messages")).to_contain_text("确定性浏览器回归完成")
        detail = page.request.get(f"{url}/api/tasks/{first}").json()
        assert any(e["kind"] == "model_cancelled" for e in detail["events"])
        assert "未完成的临时响应" not in str(detail["messages"])
        paths = {f["path"] for f in detail["files"]}
        assert "archive/decision-2025.md" in paths and "tmp/debug.log" not in paths
        page.get_by_role("link", name="README.md", exact=True).click()
        expect(page.locator("#preview-content")).to_contain_text("演示资料")
        page.get_by_role("button", name="关闭预览", exact=True).click()
        expect(page.locator("#inspector")).to_be_hidden()
        page.get_by_role("button", name="打开工作区面板").click()
        page.get_by_role("button", name="全部收起").click()
        expect(page.locator("#file-list .change.created")).to_have_count(2)
        expect(page.locator("#file-list .change.moved")).to_have_count(2)
        report = page.locator("#file-list button").filter(has_text="report.md")
        expect(report).to_be_hidden()
        page.get_by_role("button", name="全部展开").click()
        report.click()
        expect(page.locator("#preview-content")).to_contain_text("依赖分析")
        page.get_by_role("button", name="源码", exact=True).click()
        expect(page.locator("#preview-content")).to_contain_text("# 中文报告")
        page.get_by_role("button", name="关闭预览", exact=True).click()
        expect(page.locator(".preview")).to_have_count(0)
        page.locator("#file-list button").filter(has_text="report.pdf").click()
        expect(page.locator('iframe[title="PDF 报告预览"]')).to_be_visible()
        with page.expect_download() as download:
            page.locator("#preview-download").click()
        assert download.value.path().read_bytes().startswith(b"%PDF")
        page.keyboard.press("Escape")
        expect(page.locator(".preview")).to_have_count(0)
        response = page.request.get(f"{url}/api/tasks/{first}/files/reports/report.pdf")
        assert response.body().startswith(b"%PDF")
        (output / "report.pdf").write_bytes(response.body())
        page.get_by_role("button", name="收起工作区面板").click()
        page.locator(".result button").filter(has_text="report.md").click()
        expect(page.locator("#preview-content")).to_contain_text("依赖分析")
        page.get_by_role("button", name="关闭预览", exact=True).click()
        page.get_by_role("button", name="打开工作区面板").click()
        page.mouse.move(0, 0)
        page.screenshot(path=str(output / "desktop.png"), full_page=True)
        tokens = page.evaluate("window.__sseTokens")
        assert tokens, "浏览器没有收到模型增量事件"
        follow = page.locator("#follow-up-text")
        expect(follow).to_be_visible()
        follow.fill("报告依据是什么？")
        follow.press("Enter")
        expect(page.locator('[data-turn="2"] .result')).to_contain_text("项目说明和依赖清单")
        expect(page.locator('[data-turn="2"] .report-list')).to_have_count(0)
        expect(page.locator(".task-item")).to_have_count(2)
        follow.fill("把依据补进报告")
        page.locator("#follow-up-submit").click()
        expect(page.locator('[data-turn="3"] .result')).to_contain_text("已更新报告")
        tokens = page.evaluate("window.__sseTokens")
        assert any("已更新报告" in token for token in tokens)
        page.reload()
        expect(page.locator("#messages article")).to_have_count(3)
        expect(page.locator("#messages .result")).to_have_count(3)
        expect(page.locator("#messages .request")).to_have_count(3)
        expect(page.locator(".history .control, .history .request")).to_contain_text([
            "保留归档目录", "已停止运行", "保留来源引用", "同步更新 PDF", "继续运行",
        ])
        expect(page.locator(".history .control")).to_have_count(2)
        precise_time = re.compile(r"\d{2}:\d{2}:\d{2}\.\d{3}")
        expect(page.locator(".receipt time").first).to_contain_text(precise_time)
        expect(follow).to_have_value("")
        page.screenshot(path=str(output / "conversation.png"))
        update = page.locator('[data-turn="1"] .report-updates button')
        expect(update).to_have_count(1)
        expect(update).to_contain_text("report.md 已于第 3 轮更新")
        expect(page.locator('[data-turn="1"] .report-list')).to_contain_text("report.pdf")
        update.click()
        expect(page.locator("#preview-content")).to_contain_text("项目说明和依赖清单")
        page.get_by_role("button", name="关闭预览", exact=True).click()
        page.locator('[data-turn="3"] .result button').filter(has_text="report.md").click()
        expect(page.locator("#preview-content")).to_contain_text("项目说明和依赖清单")
        page.get_by_role("button", name="关闭预览", exact=True).click()
        page.get_by_role("button", name="打开工作区面板").click()
        files = page.locator("#file-list .file")
        expect(files.filter(has_text="report.md")).to_contain_text("修改")
        expect(files.filter(has_text="report.pdf")).to_contain_text("新增")
        page.get_by_role("button", name="运行记录").click()
        expect(page.locator("#event-list time").first).to_have_text(precise_time)
        expect(page.locator(".log h3")).to_contain_text(["关键事件", "文件操作"])
        selector = page.get_by_role("combobox", name="查看轮次")
        selector.select_option("2")
        expect(page.locator(".op")).to_have_count(0)
        expect(page.locator("#event-list")).to_contain_text("报告依据是什么？")
        selector.select_option("3")
        expect(page.locator(".op")).to_have_count(1)
        expect(page.locator(".op")).to_contain_text("report.md")
        snapshot = page.request.get(f"{url}/api/tasks/{first}").json()
        assert [turn["status"] for turn in snapshot["turns"]] == ["completed"] * 3
        assert [s["text"] for s in snapshot["steers"]] == [
            "保留归档目录，报告新增依赖分析",
            "保留来源引用",
            "同步更新 PDF",
        ]
        assert all(s["applied_at"] for s in snapshot["steers"])
        assert len(page.request.get(f"{url}/api/tasks").json()) == 2
        page.set_viewport_size({"width": 390, "height": 844})
        expect(page.locator("#inspector")).to_be_hidden()
        expect(page.locator("#steer-text")).to_have_count(0)
        page.get_by_role("button", name="打开工作区面板").click()
        page.get_by_role("button", name="运行记录").click()
        expect(page.locator("#event-list")).to_contain_text("追加要求已生效")
        page.get_by_role("button", name="全部事件").click()
        expect(page.locator("#event-list")).to_contain_text("调用工具")
        page.locator("#inspector header button").filter(has_text="文件").click()
        page.locator("#file-list button").filter(has_text="report.md").click()
        expect(page.locator("#preview-content")).to_contain_text("依赖分析")
        page.get_by_role("button", name="关闭预览", exact=True).click()
        page.get_by_role("button", name="收起工作区面板").click()
        expect(page.locator("#inspector")).to_be_hidden()
        page.get_by_role("button", name="任务列表").click()
        expect(page.locator(".task-item")).to_have_count(2)
        page.keyboard.press("Escape")
        expect(page.locator("#task-list")).to_be_hidden()
        expect(page.locator("#new-task")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=str(output / "mobile.png"), full_page=True)
        page.locator("#new-task").click()
        expect(page.locator("#new-task-view")).to_be_visible()
        expect(page.locator(".el-dialog")).to_have_count(0)
        expect(goal_input).to_have_value("")
        assert page.locator("#new-task-view").evaluate("el => el.scrollWidth <= el.clientWidth")
        page.locator("#goal-input").fill("未提交的新任务")
        page.keyboard.press("Escape")
        expect(page.locator("#new-task-view")).to_be_hidden()
        expect(page.locator("#task-goal")).to_have_text("整理资料并询问清理范围")
        page.locator("#new-task").click()
        expect(page.locator("#goal-input")).to_have_value("未提交的新任务")
        page.set_viewport_size({"width": 1440, "height": 900})
        page.locator(".sidebar header").get_by_role("button", name="搜索会话").click()
        expect(search).to_be_focused()
        search.fill("明确读取")
        expect(page.locator(".task-item")).to_have_count(1)
        for term in ("报告依据是什么", "同步更新 pdf", "仅清理 tmp"):
            search.fill(term)
            expect(page.locator(".task-item")).to_contain_text("整理资料并询问清理范围")
        search.press("Escape")
        original = page.locator(".row").filter(has_text="整理资料并询问清理范围")
        original.hover()
        original.get_by_role("button", name="重命名会话").click()
        title = page.get_by_role("textbox", name="会话标题")
        title.fill("资料修订")
        title.press("Enter")
        row = page.locator(".row").filter(has_text="资料修订")
        expect(row).to_be_visible()
        page.keyboard.press("Control+k")
        search.fill("资料修订")
        expect(page.locator(".task-item")).to_have_count(1)
        search.press("Escape")
        row.locator(".task-item").click()
        expect(page.locator("#task-goal")).to_contain_text("整理资料并询问清理范围")
        row.hover()
        remove = row.get_by_role("button", name="删除会话")
        remove.click()
        dialog = page.get_by_role("dialog", name="删除会话？")
        expect(dialog).to_contain_text("整理资料并询问清理范围")
        dialog.get_by_role("button", name="取消").click()
        expect(dialog).to_be_hidden()
        expect(page.locator(".task-item")).to_have_count(2)
        remove.click()
        dialog.get_by_role("button", name="删除", exact=True).click()
        expect(row).to_have_count(0)
        expect(page.locator("#task-goal")).to_contain_text("明确读取")
        assert page.request.get(f"{url}/api/tasks/{first}").status == 404
        assert not (output / "data" / "workspaces" / first).exists()
        page.locator(".row").hover()
        page.get_by_role("button", name="删除会话", exact=True).click()
        dialog.get_by_role("button", name="删除", exact=True).click()
        expect(page.locator(".task-item")).to_have_count(0)
        expect(goal_input).to_have_value("未提交的新任务")
        page.reload()
        expect(goal_input).to_be_visible()
        assert page.request.get(f"{url}/api/tasks").json() == []
        assert not errors, errors
        result = {
            "mode": "deterministic-model",
            "task_ids": [first, second],
            "checks": [
                "rename-and-search-conversation",
                "delete-conversation",
                "multi-turn-revision",
                "turn-log-filter",
                "question-refresh",
                "task-switch",
                "task-search",
                "new-task-draft",
                "example-undo",
                "new-task-navigation",
                "fresh-tab-with-history",
                "sidebar-resize-collapse",
                "folder-toggle",
                "result-preview",
                "file-reference",
                "execution-history",
                "answer-selection",
                "model-selection",
                "draft-isolation",
                "SSE-reconnect",
                "stop-refresh-continue",
                "steer",
                "markdown-preview",
                "pdf-download",
                "mobile-layout",
                "mobile-drawers",
                "event-filter",
                "pdf-preview",
            ],
            "javascript_errors": errors,
            "tokens": tokens,
            "detail": detail,
            "conversation": snapshot,
        }
        (output / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
        context.close()
        browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("test-results/browser-regression"))
    parser.add_argument("--port", type=int, default=8017)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    url = f"http://127.0.0.1:{args.port}"
    with (args.output / "server.log").open("w") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "scripts.browser_fixture:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(args.port),
            ],
            env=os.environ | {"BROWSER_DATA": str(args.output / "data")},
            stdout=log,
            stderr=log,
        )
        try:
            for _ in range(200):
                try:
                    if httpx.get(url + "/api/config").status_code == 200:
                        break
                except httpx.ConnectError:
                    pass
                if process.poll() is not None:
                    raise RuntimeError("浏览器回归服务启动失败，详见 server.log")
                time.sleep(0.1)
            exercise(url, args.output)
            print("浏览器回归通过：", args.output, flush=True)
        finally:
            process.terminate()
            process.wait(timeout=10)


if __name__ == "__main__":
    main()
