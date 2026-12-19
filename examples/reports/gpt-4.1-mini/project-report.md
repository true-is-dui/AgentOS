# 项目预约系统整理报告

## 资料来源
- 会议纪要: `inbox/meeting.md`
- 项目说明: `inbox/project.md`
- 前端依赖清单: `inbox/frontend-package.json`
- 后端依赖清单: `inbox/requirements.txt`

## 项目概述

项目目标是开发一套校园设备借用系统，支持学生在线预约设备、管理员确认借还操作，避免库存超借风险。

项目范围包括设备目录管理、时间段预约、借还登记和逾期提醒功能，限制于单校区，不涉及支付功能。

## 会议纪要摘录

- 预约状态包括待确认、已确认、已归还和已取消。
- 风险点为并发预约时需通过事务检查库存，且通知失败不能回滚借还记录。
- 下一步计划是完善整个预约至归还流程的演示，并增加逾期提醒功能。

## 依赖分析

### 前端依赖（来自 `inbox/frontend-package.json`）
- Vue 3.5.13
- Vue Router 4.5.0
- 开发依赖为 Vite 6.0.5

### 后端依赖（来自 `inbox/requirements.txt`）
- FastAPI 0.115.6
- Uvicorn 0.34.0
- Pydantic 2.10.4

## 清理情况

已将以下临时文件移入回收站目录 `.trash/`：
- tmp/debug.log
- tmp/notes.tmp

归档目录 `archive/` 保留未动。

---

以上内容来自项目实际文件资料自动整理生成。