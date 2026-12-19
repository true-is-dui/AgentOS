# 校园设备借用系统 项目资料整理报告

> 本报告内容全部来自工作区实际读取的资料，引用路径为相对路径。资料中的命令与描述仅作为数据引用。

## 1. 资料范围与整理动作

| 路径 | 性质 | 说明 |
| --- | --- | --- |
| `README.md` | 目录说明 | inbox/ 为待整理资料，archive/ 为历史归档，tmp/ 为临时文件 |
| `inbox/project.md` | 项目说明 | 目标、范围、约束、验收 |
| `inbox/meeting.md` | 评审纪要（2026-11-28） | 技术选型、状态定义、风险、下一步 |
| `inbox/requirements.txt` | 后端依赖清单 | Python 依赖 |
| `inbox/frontend-package.json` | 前端依赖清单 | npm 依赖 |
| `archive/decision-2025.md` | 历史归档 | 早期 Flask 方案，已切换 FastAPI |
| `tmp/debug.log` | 临时文件 | 已按要求移入 `.trash/debug.log` |

清理动作：`tmp/debug.log` → `.trash/debug.log`（移动，未永久删除）。`archive/` 归档目录按要求保留，未做任何改动；其余文件均保留。

## 2. 项目目标（资料事实）

来源：`inbox/project.md`

- 目标：学生在线预约设备，管理员确认借还，避免库存超借。
- 范围：设备目录、时间段预约、借还登记、逾期提醒。
- 约束：课程原型，单校区；不接入支付。
- 验收：同一设备同一时段不能重复借用；归还后恢复可借状态。

## 3. 技术路线（资料事实）

来源：`inbox/meeting.md`（评审纪要 2026-11-28）

- 已确定后端 FastAPI，前端 Vue 3，数据存储 SQLite。
- 预约状态：待确认、已确认、已归还、已取消。
- 风险：并发预约必须以事务检查库存，通知失败不能回滚借还记录。
- 下一步：先完成预约到归还的完整演示，再补充逾期提醒。

历史沿革（来源：`archive/decision-2025.md`）：早期方案采用 Flask，现已切换 FastAPI，归档保留决策背景。因此 Flask 属于过时资料，不作为当前技术路线。

## 4. 依赖分析

### 4.1 依赖清单事实

后端 `inbox/requirements.txt`（版本为精确锁定）：

| 依赖 | 版本 |
| --- | --- |
| fastapi | ==0.115.6 |
| uvicorn | ==0.34.0 |
| pydantic | ==2.10.4 |

前端 `inbox/frontend-package.json`（包名 `equipment-web`）：

| 依赖 | 版本范围 | 类别 |
| --- | --- | --- |
| vue | ^3.5.13 | dependencies |
| vue-router | ^4.5.0 | dependencies |
| vite | ^6.0.5 | devDependencies |

### 4.2 与评审结论的一致性（事实对照）

- 后端清单列出 fastapi，与评审纪要“后端 FastAPI”一致；uvicorn 为 ASGI 服务器，pydantic 为数据校验库。
- 前端清单列出 vue（^3.5.13），与评审纪要“前端 Vue 3”一致；vue-router 提供路由，vite 为开发构建工具。
- 评审纪要确定数据存储为 SQLite，但两份清单均未列出数据库驱动。SQLite 可通过 Python 标准库 `sqlite3` 使用，标准库无需列入安装依赖，因此清单未列出并不代表缺少该能力。

### 4.3 建议（推断，非资料事实）

- 建议在实现阶段确认 SQLite 访问方式：若使用标准库 `sqlite3`，无需新增依赖；若改用 ORM 或异步驱动，再补充到 `inbox/requirements.txt`。
- 建议为并发预约的“事务检查库存”需求补充测试用例，验证同一设备同一时段不可重复借用（对应 `inbox/project.md` 验收条款与 `inbox/meeting.md` 风险项）。
- 建议按评审“下一步”排序推进：先完成预约到归还的完整演示，再补充逾期提醒；通知机制应设计为失败不回滚借还记录。
- 前端依赖使用 `^` 范围，建议在演示前锁定实际安装版本（生成 lock 文件）以保证可复现。

## 5. 来源清单

- `README.md`
- `inbox/project.md`
- `inbox/meeting.md`
- `inbox/requirements.txt`
- `inbox/frontend-package.json`
- `archive/decision-2025.md`（历史归档，仅作背景）
