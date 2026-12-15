import type { MessageRole, TaskEvent, TaskMessage, TaskOperation, TaskStatus } from "@/types/api";

export const STATUS_NAMES: Record<TaskStatus, string> = {
  running: "运行中",
  stopping: "正在停止",
  stopped: "已停止",
  waiting: "等待确认",
  completed: "已完成",
  failed: "执行失败",
};

export const STATUS_DESCRIPTIONS: Record<TaskStatus, string> = {
  running: "正在执行中，可随时追加要求或在安全边界暂停",
  stopping: "已收到停止请求，当前步骤完成并写入检查点后暂停",
  stopped: "已在安全边界暂停并保存检查点，点击继续即可无损恢复",
  waiting: "检测到关键范围歧义，等待你的决策后继续执行",
  completed: "任务已完成，可在右侧预览或下载最终报告",
  failed: "执行出现异常，可补充要求后重试继续",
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

export const TOOL_LABELS: Record<string, string> = {
  list_files: "列出文件",
  search_files: "检索文本",
  read_file: "读取文件",
  move_file: "移动文件",
  write_file: "写入文件",
  render_pdf: "渲染 PDF",
  ask_user: "确认执行范围",
};

export const OPERATION_STATUS_LABELS: Record<string, string> = {
  completed: "已提交",
  prepared: "预写中",
  failed: "失败",
};

export const EVENT_NAMES: Record<string, string> = {
  created: "创建任务",
  status: "状态变更",
  stop_requested: "请求安全停止",
  steer_received: "收到追加要求",
  steer_applied: "追加要求已注入",
  ask_user: "发起范围确认",
  answer: "收到用户决策",
  model_started: "开始模型推理",
  model_cancelled: "已取消等待模型响应",
  question_repair: "正在将文字提问转换为确认选项",
  model_error: "模型请求失败",
  model_finished: "模型推理完成",
  tool_started: "调用工具",
  tool_finished: "工具完成",
  tool_skipped: "跳过工具调用",
  operation_reused: "复用已完成操作",
  operation_recovered: "恢复文件操作",
  service_recovered: "服务重启恢复",
};

export const CONTROL_EVENT_KINDS = new Set([
  "created",
  "status",
  "stop_requested",
  "model_cancelled",
  "steer_received",
  "steer_applied",
  "ask_user",
  "answer",
  "tool_skipped",
  "operation_reused",
  "operation_recovered",
  "service_recovered",
]);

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
  "tmp",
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
      ? { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false }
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

export function isMarkdownFile(filePath: string): boolean {
  return fileExtension(filePath) === "md";
}

export function isPdfFile(filePath: string): boolean {
  return fileExtension(filePath) === "pdf";
}

export function shortId(value: string | null | undefined, len = 8): string {
  if (!value) return "—";
  return value.length > len ? value.slice(0, len) : value;
}

export function formatToolTarget(name: string, args: Record<string, unknown> = {}): string {
  switch (name) {
    case "list_files":
      return typeof args.directory === "string" && args.directory ? args.directory : "工作区根目录";
    case "search_files":
      return typeof args.query === "string" ? `“${args.query}”` : "";
    case "read_file":
      return typeof args.path === "string" ? args.path : "";
    case "move_file":
      if (typeof args.source === "string" && typeof args.destination === "string") {
        return `${args.source} → ${args.destination}`;
      }
      return "";
    case "write_file":
      return typeof args.path === "string" ? args.path : "";
    case "render_pdf":
      if (typeof args.destination === "string") return args.destination;
      if (typeof args.source === "string") return args.source;
      return "";
    case "ask_user":
      return typeof args.question === "string" ? args.question : "";
    default:
      return "";
  }
}

export function formatOperationTarget(op: TaskOperation): string {
  const target = formatToolTarget(op.name, op.args ?? {});
  return target || op.result || op.call_id;
}

export function formatEventSummary(event: TaskEvent): string {
  const d = event.data ?? {};
  switch (event.kind) {
    case "status": {
      const s = typeof d.status === "string" ? (STATUS_NAMES[d.status as TaskStatus] ?? d.status) : "";
      return s ? `切换为「${s}」` : "状态变更";
    }
    case "steer_received":
      return typeof d.text === "string" ? d.text : "收到追加要求";
    case "steer_applied":
      return "新要求已在下一次决策前注入上下文";
    case "model_cancelled":
      return "继续时从检查点重新请求模型";
    case "answer":
      return typeof d.answer === "string" ? d.answer : "已提交用户决策";
    case "tool_skipped": {
      const name = typeof d.name === "string" ? (TOOL_LABELS[d.name] ?? d.name) : "工具";
      if (d.reason === "write_order") return name + "（本轮仅执行第一项文件修改）";
      const reason = d.reason === "ask_user" ? "等待用户确认" : "检测到新追加要求";
      return `${name}（${reason}）`;
    }
    case "operation_reused":
    case "operation_recovered": {
      const name = typeof d.name === "string" ? (TOOL_LABELS[d.name] ?? d.name) : "文件操作";
      return `${name} · 幂等校验通过`;
    }
    case "tool_started":
    case "tool_finished": {
      const name = typeof d.name === "string" ? (TOOL_LABELS[d.name] ?? d.name) : "工具";
      const target =
        d.args && typeof d.args === "object"
          ? formatToolTarget(String(d.name ?? ""), d.args as Record<string, unknown>)
          : "";
      return target ? `${name} · ${target}` : name;
    }
    case "model_finished": {
      const sec = typeof d.seconds === "number" ? `${d.seconds.toFixed(1)}s` : "";
      const tools = Array.isArray(d.tools) && d.tools.length ? ` → ${d.tools.join(", ")}` : "";
      return `${sec}${tools}`.trim() || "模型输出完成";
    }
    case "stop_requested":
      return "将在最近安全边界暂停并保留检查点";
    case "service_recovered":
      return "进程重启后已安全置为可继续状态";
    default:
      return "";
  }
}

export function describeActiveWork(status: TaskStatus, events: TaskEvent[]): string {
  if (status === "stopping") {
    return "正在等待当前步骤结束并保存检查点…";
  }
  if (status !== "running") return "";
  for (let i = events.length - 1; i >= 0; i -= 1) {
    const ev = events[i];
    if (ev.kind === "tool_started") {
      const name = String(ev.data?.name ?? "");
      const label = TOOL_LABELS[name] ?? name;
      const target =
        ev.data?.args && typeof ev.data.args === "object"
          ? formatToolTarget(name, ev.data.args as Record<string, unknown>)
          : "";
      return target ? `正在执行 · ${label} ${target}` : `正在执行 · ${label}`;
    }
    if (ev.kind === "model_started") {
      return "模型正在思考并规划下一步…";
    }
    if (ev.kind === "tool_finished" || ev.kind === "model_finished") {
      return "正在准备下一步执行…";
    }
  }
  return "任务已启动，正在等待 Agent 响应…";
}
