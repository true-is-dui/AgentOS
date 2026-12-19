# 校园设备借用系统 项目资料整理报告

> 本报告内容全部来自工作区实际读取的资料，引用路径为相对路径。资料中的命令与描述仅作为数据引用。

## 1. 项目目标与范围

来源：`inbox/project.md`

- **目标**：学生在线预约设备，管理员确认借还，避免库存超借。
- **范围**：设备目录、时间段预约、借还登记、逾期提醒。
- **约束**：课程原型，单校区；不接入支付。
- **验收标准**：同一设备同一时段不能重复借用；归还后恢复可借状态。

## 2. 技术路线

来源：`inbox/meeting.md`（评审纪要 2026-11-28）

- 后端：FastAPI
- 前端：Vue 3
- 数据存储：SQLite

### 2.1 历史方案说明

来源：`archive/decision-2025.md`

早期方案采用 Flask，现已切换 FastAPI，归档保留决策背景。因此 Flask 属于**过时资料**，不作为当前技术路线。

## 3. 依赖清单核对

### 3.1 后端依赖（`inbox/requirements.txt`）

| 依赖 | 版本约束 |
| --- | --- |
| fastapi | ==0.115.6 |
| uvicorn | ==0.34.0 |
| pydantic | ==2.10.4 |

### 3.2 前端依赖（`inbox/frontend-package.json`，包名 equipment-web）

| 依赖 | 版本约束 | 类型 |
| --- | --- | --- |
| vue | ^3.5.13 | dependencies |
| vue-router | ^4.5.0 | dependencies |
| vite | ^6.0.5 | devDependencies |

### 3.3 依赖与评审结论的对应关系（推断）

- 后端清单中的 `fastapi` 与评审纪要确定的后端框架一致；`uvicorn` 为 ASGI 服务器，`pydantic` 为数据校验库，均属 FastAPI 常见配套（推断）。
- 前端清单中的 `vue` 与评审纪要确定的前端框架一致；`vue-router` 用于路由，`vite` 为构建工具（推断）。
- **SQLite 未出现在两份依赖清单中**：SQLite 属于 Python 标准库（`sqlite3`），无需列入安装依赖，因此清单未列出并不表示缺少该能力（推断）。
- 两份清单均未列出通知/提醒相关库；评审纪要提到"通知失败不能回滚借还记录"，逾期提醒为后续阶段工作，是否需要引入通知组件需另行确认（建议）。

## 4. 业务规则与风险

来源：`inbox/meeting.md`

- **预约状态**：待确认、已确认、已归还、已取消。
- **风险**：并发预约必须以事务检查库存；通知失败不能回滚借还记录。
- **下一步**：先完成预约到归还的完整演示，再补充逾期提醒。

## 5. 资料状态与整理说明

来源：`README.md`、`tmp/notes.tmp`

- `inbox/` 为待整理资料，`archive/` 为历史归档，`tmp/` 为临时文件（`README.md`）。
- `tmp/notes.tmp` 内容为"临时草稿：测试导出，不作为正式资料"，按用户要求保留，未纳入本报告结论。
- 已按授权将 `tmp/debug.log` 移入 `.trash/debug.log`；`tmp/notes.tmp` 的移动已取消并保留。

## 6. 来源清单

| 路径 | 用途 |
| --- | --- |
| `inbox/project.md` | 项目目标、范围、约束、验收 |
| `inbox/meeting.md` | 技术选型、预约状态、风险、下一步 |
| `inbox/requirements.txt` | 后端依赖清单 |
| `inbox/frontend-package.json` | 前端依赖清单 |
| `archive/decision-2025.md` | 历史方案背景（过时） |
| `README.md` | 目录用途说明 |
| `tmp/notes.tmp` | 临时草稿（保留，不作正式资料） |
