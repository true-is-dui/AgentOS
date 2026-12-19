# 校园设备借用系统 项目资料整理报告

> 整理日期：依据工作区现有资料整理
> 资料来源：`inbox/project.md`、`inbox/meeting.md`、`inbox/frontend-package.json`、`inbox/requirements.txt`、`archive/decision-2025.md`、`README.md`

## 1. 项目目标

以下为资料事实，引自 `inbox/project.md`：

- **目标**：学生在线预约设备，管理员确认借还，避免库存超借。
- **范围**：设备目录、时间段预约、借还登记、逾期提醒。
- **约束**：课程原型，单校区；不接入支付。
- **验收**：同一设备同一时段不能重复借用；归还后恢复可借状态。

## 2. 技术路线

以下为资料事实，引自 `inbox/meeting.md`（评审纪要 2026-11-28）：

- 已确定后端 **FastAPI**，前端 **Vue 3**，数据存储 **SQLite**。
- 下一步：先完成预约到归还的完整演示，再补充逾期提醒。

历史背景（引自 `archive/decision-2025.md`）：早期方案采用 Flask，现已切换 FastAPI，保留决策背景。因此 Flask 属于过时方案，不作为当前技术路线。

依赖清单佐证（引自 `inbox/requirements.txt`、`inbox/frontend-package.json`）：

| 层次 | 清单文件 | 条目 |
| --- | --- | --- |
| 后端 | `inbox/requirements.txt` | `fastapi==0.115.6`、`uvicorn==0.34.0`、`pydantic==2.10.4` |
| 前端 | `inbox/frontend-package.json` | dependencies：`vue: ^3.5.13`、`vue-router: ^4.5.0`；devDependencies：`vite: ^6.0.5` |

说明：SQLite 为 Python 标准库能力（`sqlite3`），无需在依赖清单中列出安装项；两份清单均未列出 Flask，与评审纪要“已切换 FastAPI”一致。

## 3. 预约流程

以下流程依据 `inbox/meeting.md` 与 `inbox/project.md` 整理，其中状态名称为资料事实，流程顺序为按资料归纳：

1. **预约发起**：学生在线选择设备与时间段发起预约（`inbox/project.md`）。
2. **待确认**：预约进入“待确认”状态（`inbox/meeting.md`）。
3. **管理员确认**：管理员确认借还，预约转为“已确认”（`inbox/meeting.md`、`inbox/project.md`）。
4. **借出与归还登记**：管理员登记借还，归还后预约转为“已归还”，设备恢复可借状态（`inbox/meeting.md`、`inbox/project.md` 验收条款）。
5. **取消**：预约可进入“已取消”状态（`inbox/meeting.md`）。
6. **逾期提醒**：属于项目范围，但评审纪要明确“先完成预约到归还的完整演示，再补充逾期提醒”，即当前阶段为后续工作（`inbox/meeting.md`、`inbox/project.md`）。

预约状态集合（资料事实，`inbox/meeting.md`）：待确认、已确认、已归还、已取消。

## 4. 风险说明

以下风险引自 `inbox/meeting.md`（评审纪要 2026-11-28）：

- **并发预约风险**：并发预约必须以事务检查库存，否则可能出现库存超借，违反 `inbox/project.md` 中“同一设备同一时段不能重复借用”的验收要求。
- **通知失败风险**：通知失败不能回滚借还记录，即借还登记结果不因通知发送失败而撤销。

补充说明（推断，非资料原文）：上述两条风险分别对应数据一致性与业务记录可靠性，建议在实现预约确认与借还登记时优先落实事务检查，并将通知作为独立于借还事务的后续动作。

## 5. 来源清单

| 资料 | 路径 | 用途 |
| --- | --- | --- |
| 项目说明 | `inbox/project.md` | 目标、范围、约束、验收 |
| 评审纪要 2026-11-28 | `inbox/meeting.md` | 技术选型、预约状态、风险、下一步 |
| 后端依赖清单 | `inbox/requirements.txt` | 后端依赖条目 |
| 前端依赖清单 | `inbox/frontend-package.json` | 前端依赖条目 |
| 历史归档 | `archive/decision-2025.md` | 早期 Flask 方案背景（已过时） |
| 资料说明 | `README.md` | 目录用途说明 |

## 6. 文件整理记录

- 已将 `tmp/debug.log` 移动至 `.trash/debug.log`（按明确授权执行，未永久删除）。
- 其余文件（`README.md`、`archive/decision-2025.md`、`inbox/*`、`tmp/notes.tmp`）均保留，未作改动。
