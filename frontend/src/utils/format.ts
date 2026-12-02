import type { MessageRole, TaskMessage, TaskStatus } from "@/types/api";

export const STATUS_NAMES: Record<TaskStatus, string> = {
  running: "运行中",
  stopping: "正在停止",
  stopped: "已停止",
  waiting: "等待回答",
  completed: "已完成",
  failed: "执行失败",
};

export const STATUS_DESCRIPTIONS: Record<TaskStatus, string> = {
  running: "正在执行。你可以随时追加要求，或请求在安全边界停止。",
  stopping: "已收到停止请求。当前步骤完成并保存状态后，将停止执行。",
  stopped: "执行状态已保留。点击继续运行即可完成剩余任务。",
  waiting: "Agent 正等待你的决定。回答下方问题后将继续执行。",
  completed: "任务已结束。可在右侧查看工作区文件与生成的报告。",
  failed: "执行遇到错误。查看错误与执行记录，解决原因后可重试继续。",
};

export type ElTagType = "primary" | "success" | "warning" | "info" | "danger";

export const STATUS_TAG_TYPES: Record<TaskStatus, ElTagType> = {
  running: "primary",
  stopping: "warning",
  stopped: "info",
  waiting: "warning",
  completed: "success",
  failed: "danger",
};

export const EVENT_NAMES: Record<string, string> = {
  created: "任务已创建",
  task_created: "任务已创建",
  status: "状态更新",
  started: "开始运行",
  running: "开始运行",
  resumed: "继续运行",
  stop_requested: "收到停止请求",
  stopped: "已停止并保存状态",
  steer_received: "收到追加要求",
  steer_applied: "追加要求已生效",
  ask_user: "等待用户确认",
  question: "等待用户确认",
  answered: "收到用户回答",
  answer: "收到用户回答",
  model_start: "开始模型推理",
  model_end: "模型推理完成",
  model_completed: "模型推理完成",
  model_started: "开始模型推理",
  model_finished: "模型推理完成",
  tool_start: "开始工具调用",
  tool_end: "工具调用完成",
  tool_completed: "工具调用完成",
  tool_started: "开始工具调用",
  tool_finished: "工具调用完成",
  tool_skipped: "跳过旧决策的工具调用",
  completed: "任务完成",
  failed: "任务执行失败",
  error: "执行错误",
  recovered: "已恢复任务状态",
  operation_reused: "复用已完成操作",
  operation_recovered: "已核对并恢复文件操作",
  service_recovered: "服务重启后恢复任务",
  checkpoint: "保存检查点",
};

export const ROLE_NAMES: Record<MessageRole, string> = {
  user: "你",
  human: "你",
  assistant: "Agent",
  ai: "Agent",
  tool: "工具结果",
  system: "系统",
};

const TEXT_EXTENSIONS = new Set([
  "md",
  "txt",
  "json",
  "toml",
  "yaml",
  "yml",
  "csv",
  "py",
  "js",
  "ts",
  "log",
  "ini",
  "cfg",
]);

export function formatTime(value: string | null | undefined, withDate = false): string {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return new Intl.DateTimeFormat(
    "zh-CN",
    withDate
      ? { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }
      : { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false },
  ).format(parsed);
}

export function formatSize(size: number): string {
  if (size < 1024) return `${size} B`;
  if (size < 1048576) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / 1048576).toFixed(1)} MB`;
}

export function formatMessageContent(content: TaskMessage["content"]): string {
  if (typeof content === "string") return content;
  if (Array.isArray(content)) {
    return content
      .map((part) => (typeof part === "string" ? part : part.text ?? ""))
      .join("\n");
  }
  return content == null ? "" : JSON.stringify(content, null, 2);
}

export function fileExtension(filePath: string): string {
  const parts = filePath.split(".");
  return parts.length > 1 ? parts[parts.length - 1].toLowerCase() : "";
}

export function isTextFile(filePath: string): boolean {
  return TEXT_EXTENSIONS.has(fileExtension(filePath));
}
