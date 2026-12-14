"""Exercise the live UI. Uses the configured model and consumes API tokens."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    output = Path("test-results")
    output.mkdir(exist_ok=True)
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(args.url)
        page.locator("#new-task").click()
        page.locator("#use-demo").click()
        with page.expect_response(
            lambda r: r.url.endswith("/api/tasks") and r.request.method == "POST"
        ) as created:
            page.locator("#create-submit").click()
        task_id = created.value.json()["id"]
        expect(page.locator("#question-panel")).to_be_visible(timeout=180000)
        page.screenshot(path=str(output / "console-question.png"), full_page=True)
        page.locator("#custom-answer").fill(
            "仅清理 tmp/ 下 .log 和 .tmp 文件，移动到 .trash/，保留其他文件。"
        )
        page.locator("#answer-submit").click()
        page.locator("#steer-text").fill("保留 archive/ 归档目录，报告新增依赖分析。")
        page.locator("#steer-submit").click()
        page.locator("#stop-task").click()
        expect(page.locator("#task-status")).to_have_text("已停止", timeout=180000)
        page.screenshot(path=str(output / "console-stopped.png"), full_page=True)
        page.reload()
        expect(page.locator("#task-status")).to_have_text("已停止", timeout=30000)
        page.locator("#continue-task").click()
        expect(page.locator("#task-status")).to_have_text("已完成", timeout=180000)
        expect(page.locator("#steer-history")).to_contain_text("已生效")
        detail = page.request.get(args.url + "/api/tasks/" + task_id).json()
        paths = [f["path"] for f in detail["files"]]
        assert "archive/decision-2025.md" in paths
        assert "tmp/debug.log" not in paths and "tmp/notes.tmp" not in paths
        assert any(
            e["kind"] == "tool_finished" and e["data"]["name"] == "search_files"
            for e in detail["events"]
        )
        markdown = next(
            path for path in paths if path.startswith("reports/") and path.endswith(".md")
        )
        pdf = next(path for path in paths if path.startswith("reports/") and path.endswith(".pdf"))
        page.locator("#file-list .file-link").filter(has_text=markdown).click()
        expect(page.locator("#preview-content")).to_contain_text("依赖")
        page.get_by_role("button", name="关闭预览", exact=True).click()
        pdf_response = page.request.get(args.url + "/api/tasks/" + task_id + "/files/" + pdf)
        assert pdf_response.body().startswith(b"%PDF")
        page.screenshot(path=str(output / "console-desktop.png"), full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        if page.locator("#inspector").is_visible():
            page.get_by_role("button", name="收起工作区面板").click()
        page.screenshot(path=str(output / "console-mobile.png"), full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.set_viewport_size({"width": 1440, "height": 1000})
        page.locator("#new-task").click()
        clear_goal = (
            "仅检索包含‘预约’的文本，阅读 README.md，用一句中文总结。无需修改文件或生成报告。"
        )
        page.locator("#goal-input").fill(clear_goal)
        with page.expect_response(
            lambda r: r.url.endswith("/api/tasks") and r.request.method == "POST"
        ) as created:
            page.locator("#create-submit").click()
        clear_id = created.value.json()["id"]
        expect(page.locator("#task-goal")).to_have_text(clear_goal, timeout=30000)
        expect(page.locator("#task-status")).to_have_text("已完成", timeout=180000)
        clear = page.request.get(args.url + "/api/tasks/" + clear_id).json()
        assert not any(
            e["kind"] == "tool_started" and e["data"]["name"] == "ask_user" for e in clear["events"]
        )
        assert not clear["operations"]
        assert clear["status"] == "completed" and clear["metrics"]["model_calls"] > 0
        assert not errors, errors
        result = {
            "demo_task_id": task_id,
            "explicit_task_id": clear_id,
            "javascript_errors": errors,
            "mobile_width": 390,
            "demo_metrics": detail["metrics"],
            "explicit_metrics": clear["metrics"],
        }
        (output / "browser-smoke.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
        print(json.dumps(result, ensure_ascii=False), flush=True)
        browser.close()


if __name__ == "__main__":
    main()
