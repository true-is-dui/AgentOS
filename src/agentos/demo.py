from pathlib import Path

DEMO_PROMPT = (
    "整理工作区中的项目资料，先检索包含‘预约’的资料，再阅读并提取主要信息，清理无用文件。"
    "生成带来源引用的中文 Markdown 和 PDF 项目报告，放在 reports/ 目录。"
)

DEMO_FILES = {
    "inbox/project.md": """# 校园设备借用系统
目标：学生在线预约设备，管理员确认借还，避免库存超借。
范围：设备目录、时间段预约、借还登记、逾期提醒。
约束：课程原型，单校区；不接入支付。
验收：同一设备同一时段不能重复借用；归还后恢复可借状态。
""",
    "inbox/meeting.md": """# 评审纪要 2026-11-28
已确定后端 FastAPI，前端 Vue 3，数据存储 SQLite。
预约状态：待确认、已确认、已归还、已取消。
风险：并发预约必须以事务检查库存，通知失败不能回滚借还记录。
下一步：先完成预约到归还的完整演示，再补充逾期提醒。
""",
    "inbox/requirements.txt": "fastapi==0.115.6\nuvicorn==0.34.0\npydantic==2.10.4\n",
    "inbox/frontend-package.json": (
        '{"name":"equipment-web","dependencies":{"vue":"^3.5.13",'
        '"vue-router":"^4.5.0"},"devDependencies":{"vite":"^6.0.5"}}\n'
    ),
    "archive/decision-2025.md": (
        "# 历史归档\n早期方案采用 Flask，现已切换 FastAPI。保留决策背景。\n"
    ),
    "tmp/debug.log": "DEBUG: local demo cache, safe to quarantine after approval\n",
    "tmp/notes.tmp": "临时草稿：测试导出，不作为正式资料。\n",
    "README.md": "# 演示资料\ninbox/ 是待整理资料，archive/ 是历史归档，tmp/ 是临时文件。\n",
}


def seed(root: Path):
    root.mkdir(parents=True)
    for name, content in DEMO_FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
