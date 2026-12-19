# 校园设备借用系统 —— 项目资料整理报告

> 整理日期：依据工作区现有资料整理
> 说明：本报告内容全部来自工作区实际读取的文件，引用均标注相对路径。文中区分「资料事实」「推断」「建议」三类表述。

---

## 1. 整理范围与工作区结构

工作区目录说明来自 `README.md`：

- `inbox/` —— 待整理资料
- `archive/` —— 历史归档
- `tmp/` —— 临时文件

本次整理按用户要求：先检索包含「预约」的资料，再阅读提取主要信息，清理无用文件，并生成带来源引用的报告。

### 1.1 「预约」关键词检索结果

检索命中两个文件，共 5 处：

| 文件 | 行号 | 命中内容 |
| --- | --- | --- |
| `inbox/project.md` | 2 | 目标：学生在线**预约**设备，管理员确认借还，避免库存超借。 |
| `inbox/project.md` | 3 | 范围：设备目录、时间段**预约**、借还登记、逾期提醒。 |
| `inbox/meeting.md` | 3 | **预约**状态：待确认、已确认、已归还、已取消。 |
| `inbox/meeting.md` | 4 | 风险：并发**预约**必须以事务检查库存，通知失败不能回滚借还记录。 |
| `inbox/meeting.md` | 5 | 下一步：先完成**预约**到归还的完整演示，再补充逾期提醒。 |

**资料事实**：核心业务围绕「预约」展开，`inbox/project.md` 定义目标与范围，`inbox/meeting.md` 定义状态机、风险与下一步计划。

---

## 2. 项目主要信息提取

### 2.1 项目目标与范围（来源：`inbox/project.md`）

| 项目 | 内容 |
| --- | --- |
| 项目名称 | 校园设备借用系统 |
| 目标 | 学生在线预约设备，管理员确认借还，避免库存超借 |
| 范围 | 设备目录、时间段预约、借还登记、逾期提醒 |
| 约束 | 课程原型，单校区；不接入支付 |
| 验收标准 | 同一设备同一时段不能重复借用；归还后恢复可借状态 |

### 2.2 评审结论（来源：`inbox/meeting.md`，评审纪要 2026-11-28）

**已确定的技术选型**：

- 后端：FastAPI
- 前端：Vue 3
- 数据存储：SQLite

**预约状态机**（4 个状态）：

```
待确认 → 已确认 → 已归还
   ↓        ↓
      已取消
```

（状态集合为资料事实；上图为按状态名称绘制的示意，资料未给出完整流转规则。）

**已识别风险**：

1. 并发预约必须以事务检查库存。
2. 通知失败不能回滚借还记录。

**下一步计划**：

1. 先完成「预约 → 归还」的完整演示。
2. 再补充逾期提醒。

### 2.3 历史决策背景（来源：`archive/decision-2025.md`）

**资料事实**：早期方案采用 Flask，现已切换 FastAPI，归档文件保留决策背景。

**推断**：`archive/decision-2025.md` 属于历史资料，其中 Flask 为已废弃方案，不应作为当前技术规格引用；当前规格以 `inbox/meeting.md`（2026-11-28 评审纪要）为准。

---

## 3. 前后端依赖分析

本节依据两份依赖清单实际读取结果分析：后端 `inbox/requirements.txt`，前端 `inbox/frontend-package.json`。

### 3.1 后端依赖清单（来源：`inbox/requirements.txt`）

| 依赖 | 版本约束（原文保留） |
| --- | --- |
| fastapi | `fastapi==0.115.6` |
| uvicorn | `uvicorn==0.34.0` |
| pydantic | `pydantic==2.10.4` |

**分析**：

- 三项均为精确锁定版本（`==`），可复现性好。
- `fastapi` 与 `pydantic` 版本组合（0.115.6 / 2.10.4）属于 FastAPI 0.115 系列与 Pydantic v2 的搭配，与 `inbox/meeting.md` 确定的后端选型 FastAPI 一致。
- `uvicorn` 为 ASGI 服务器，用于运行 FastAPI 应用。
- **资料事实**：清单中未列出任何数据库驱动或 ORM 依赖。
- **推断**：`inbox/meeting.md` 确定数据存储为 SQLite。Python 标准库自带 `sqlite3`，因此清单未列出数据库驱动并不构成缺口，无需额外安装依赖即可满足当前存储选型。
- **建议**：若后续需要 ORM 或迁移工具，再评估引入；当前阶段不必因清单缺失而新增依赖。

### 3.2 前端依赖清单（来源：`inbox/frontend-package.json`）

包名：`equipment-web`

| 类别 | 依赖 | 版本约束（原文保留） |
| --- | --- | --- |
| dependencies | vue | `^3.5.13` |
| dependencies | vue-router | `^4.5.0` |
| devDependencies | vite | `^6.0.5` |

**分析**：

- `vue` `^3.5.13` 与 `inbox/meeting.md` 确定的前端选型 Vue 3 一致。
- `vue-router` `^4.5.0` 为 Vue 3 配套路由库，与「设备目录 / 时间段预约 / 借还登记」多页面场景匹配（**推断**）。
- `vite` `^6.0.5` 位于 devDependencies，为构建工具，不进入运行时依赖。
- 三项均使用 `^` 范围符号，允许次版本/补丁升级，与后端精确锁定风格不同（**资料事实**）。
- **资料事实**：清单中未列出 HTTP 请求库（如 axios）或状态管理库（如 pinia）。
- **推断**：前端需调用 FastAPI 后端接口，但清单未列出请求库；这不能说明系统缺少该能力——可使用浏览器原生 `fetch`，或后续按需引入。是否引入应由实现阶段决定，而非依据清单缺失直接判定。

### 3.3 前后端依赖对照小结

| 维度 | 后端（`inbox/requirements.txt`） | 前端（`inbox/frontend-package.json`） |
| --- | --- | --- |
| 框架 | fastapi `==0.115.6` | vue `^3.5.13` |
| 运行/构建 | uvicorn `==0.34.0` | vite `^6.0.5`（dev） |
| 数据校验/路由 | pydantic `==2.10.4` | vue-router `^4.5.0` |
| 版本策略 | 精确锁定 `==` | 兼容范围 `^` |
| 与评审选型一致性 | 一致（FastAPI） | 一致（Vue 3） |
| 数据存储 | 清单未列驱动；SQLite 可用标准库 `sqlite3` | 不适用 |

**建议**：统一版本策略（例如前端也锁定或后端放宽）以便复现构建；在实现「并发预约事务检查库存」风险项时，需确认 SQLite 事务与并发写入的处理方式（对应 `inbox/meeting.md` 风险条目）。

---

## 4. 文件清理记录

清理范围经用户确认：仅清理 `tmp/` 下的 `.log` 与 `.tmp` 文件，移动到 `.trash/`，不永久删除；`inbox/` 与 `archive/` 全部保留。

| 原路径 | 目标路径 | 处理依据 |
| --- | --- | --- |
| `tmp/debug.log` | `.trash/debug.log` | 内容为「DEBUG: local demo cache, safe to quarantine after approval」，属临时调试缓存 |
| `tmp/notes.tmp` | `.trash/notes.tmp` | 内容为「临时草稿：测试导出，不作为正式资料。」，属临时草稿 |

**保留文件**：

- `README.md` —— 目录说明
- `inbox/project.md`、`inbox/meeting.md` —— 当前项目规格与评审纪要
- `inbox/requirements.txt`、`inbox/frontend-package.json` —— 依赖清单
- `archive/decision-2025.md` —— 历史归档（按用户要求保留）

**说明**：`.trash/` 中已存在同名文件（`debug.log`、`notes.tmp`），本次移动目标路径为 `.trash/` 下同名路径，操作已成功返回。

---

## 5. 结论与后续建议

**资料事实汇总**：

1. 项目为校园设备借用系统，课程原型、单校区、不接入支付（`inbox/project.md`）。
2. 技术选型已定：FastAPI + Vue 3 + SQLite（`inbox/meeting.md`）。
3. 预约有 4 个状态：待确认、已确认、已归还、已取消（`inbox/meeting.md`）。
4. 两项关键风险：并发预约事务检查库存；通知失败不回滚借还记录（`inbox/meeting.md`）。
5. 依赖清单与选型一致，后端精确锁定、前端使用 `^` 范围（`inbox/requirements.txt`、`inbox/frontend-package.json`）。

**建议**：

1. 按评审纪要顺序推进：先完成「预约 → 归还」完整演示，再补充逾期提醒。
2. 实现阶段优先落实并发库存事务校验，并明确通知失败与借还记录的一致性边界。
3. 归档文件 `archive/decision-2025.md` 中的 Flask 方案仅作背景参考，不作为当前规格。
4. 后续如需 ORM、HTTP 请求库或状态管理，再基于实际需要评估引入，不因清单未列出而预判能力缺失。

---

## 附录：引用来源清单

| 序号 | 相对路径 | 用途 |
| --- | --- | --- |
| 1 | `README.md` | 目录结构说明 |
| 2 | `inbox/project.md` | 项目目标、范围、约束、验收标准 |
| 3 | `inbox/meeting.md` | 评审纪要：技术选型、状态、风险、下一步 |
| 4 | `archive/decision-2025.md` | 历史决策背景（Flask → FastAPI） |
| 5 | `inbox/requirements.txt` | 后端依赖清单 |
| 6 | `inbox/frontend-package.json` | 前端依赖清单 |
| 7 | `tmp/debug.log` | 清理对象（已移入 `.trash/`） |
| 8 | `tmp/notes.tmp` | 清理对象（已移入 `.trash/`） |
