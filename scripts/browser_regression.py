"""构建前端后运行真实 HTTP/SSE 浏览器回归，使用确定性模型，无 API 计费。"""

import argparse
import json
import os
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

        def create(goal, model=None):
            page.locator("#new-task").click()
            if model:
                page.locator(".el-select").click()
                page.get_by_role("option", name=model).click()
            page.locator("#goal-input").fill(goal)
            with page.expect_response(
                lambda r: r.url.endswith("/api/tasks") and r.request.method == "POST"
            ) as created:
                page.locator("#create-submit").click()
            return created.value.json()["id"]

        first = create("整理资料并询问清理范围")
        expect(page.locator("#question-panel")).to_be_visible()
        question = page.request.get(f"{url}/api/tasks/{first}").json()["question"]
        page.reload()
        expect(page.locator("#question-panel")).to_be_visible()
        assert page.request.get(f"{url}/api/tasks/{first}").json()["question"] == question
        page.locator("#steer-text").fill("尚未发送的任务草稿")
        second = create("明确读取 README.md，无需提问", "openai / gpt-4.1-mini")
        expect(page.locator("#task-model")).to_have_text("openai / gpt-4.1-mini")
        expect(page.locator("#task-status")).to_have_text("已完成")
        expect(page.locator("#question-panel")).to_have_count(0)
        expect(page.locator("#task-goal")).to_have_text("明确读取 README.md，无需提问")
        page.locator(".task-item").filter(has_text="整理资料并询问清理范围").click()
        expect(page.locator("#question-panel")).to_be_visible()
        expect(page.locator("#steer-text")).to_have_value("尚未发送的任务草稿")
        expect(page.locator("#task-model")).to_have_text("deepseek / deepseek-flash")
        page.screenshot(path=str(output / "waiting.png"), full_page=True)
        page.locator("#custom-answer").fill("仅清理 tmp，保留归档")
        page.locator("#answer-submit").click()
        expect(page.locator("#task-status")).to_have_text("运行中")
        context.set_offline(True)
        httpx.post(url + "/test/disconnect").raise_for_status()
        expect(page.locator("#connection-banner")).to_be_visible(timeout=15000)
        context.set_offline(False)
        expect(page.locator("#connection-banner")).to_have_count(0, timeout=20000)
        expect(page.locator("#steer-text")).to_have_value("尚未发送的任务草稿")
        page.locator("#steer-text").fill("保留归档目录，报告新增依赖分析")
        page.locator("#steer-submit").click()
        page.locator("#stop-task").click()
        expect(page.locator("#task-status")).to_have_text("已停止")
        page.reload()
        expect(page.locator("#task-status")).to_have_text("已停止")
        expect(page.locator("#steer-text")).to_have_value("")
        page.screenshot(path=str(output / "stopped.png"), full_page=True)
        page.locator("#continue-task").click()
        expect(page.locator("#task-status")).to_have_text("已完成", timeout=30000)
        expect(page.locator("#steer-history")).to_contain_text("已生效")
        expect(page.locator("#messages")).to_contain_text("确定性浏览器回归完成")
        detail = page.request.get(f"{url}/api/tasks/{first}").json()
        assert any(e["kind"] == "model_cancelled" for e in detail["events"])
        assert "未完成的临时响应" not in str(detail["messages"])
        paths = {f["path"] for f in detail["files"]}
        assert "archive/decision-2025.md" in paths and "tmp/debug.log" not in paths
        page.locator("#file-list button").filter(has_text="report.md").click()
        expect(page.locator("#preview-content")).to_contain_text("依赖分析")
        page.get_by_role("button", name="源码", exact=True).click()
        expect(page.locator("#preview-content")).to_contain_text("# 中文报告")
        page.get_by_role("button", name="关闭预览", exact=True).click()
        response = page.request.get(f"{url}/api/tasks/{first}/files/reports/report.pdf")
        assert response.body().startswith(b"%PDF")
        (output / "report.pdf").write_bytes(response.body())
        page.screenshot(path=str(output / "desktop.png"), full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        # Close the inspector through the same topbar toggle used on desktop.
        page.get_by_role("button", name="收起工作区面板").click()
        expect(page.locator("#new-task")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=str(output / "mobile.png"), full_page=True)
        page.locator("#new-task").click()
        assert page.locator(".el-dialog").bounding_box()["width"] <= 390
        page.keyboard.press("Escape")
        expect(page.locator(".el-dialog")).to_be_hidden()
        assert not errors, errors
        tokens = page.evaluate("window.__sseTokens")
        assert tokens, "浏览器没有收到模型增量事件"
        result = {
            "mode": "deterministic-model",
            "task_ids": [first, second],
            "checks": [
                "question-refresh",
                "task-switch",
                "model-selection",
                "draft-isolation",
                "SSE-reconnect",
                "stop-refresh-continue",
                "steer",
                "markdown-preview",
                "pdf-download",
                "mobile-layout",
            ],
            "javascript_errors": errors,
            "tokens": tokens,
            "detail": detail,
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
