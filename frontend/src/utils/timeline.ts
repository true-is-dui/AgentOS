import type {
  SteerRecord,
  TaskDetail,
  TaskMessage,
  ToolCallItem,
  TaskTurn,
  WorkspaceFile,
} from "@/types/api";
import { formatMessageContent, formatToolTarget, TOOL_LABELS } from "./format";

export interface ToolStep extends ToolCallItem {
  label: string;
  target: string;
  result: string;
  state: "done" | "pending" | "running" | "reused" | "skipped" | "error";
}

interface ControlEntry {
  key: string;
  kind: "control";
  markers: { label: string; time: string }[];
  active?: boolean;
}

type Entry =
  | { key: string; kind: "user" | "agent"; text: string }
  | ControlEntry
  | { key: string; kind: "steer"; steer: SteerRecord }
  | { key: string; kind: "tools"; steps: ToolStep[] };

type TurnHistory = TaskTurn &
  Pick<TaskDetail, "messages" | "steers" | "events" | "operations" | "question"> & {
    reports: WorkspaceFile[];
  };

export function buildTimeline(task: TaskDetail) {
  const turns: TurnHistory[] = task.turns.map((turn) => ({
    ...turn,
    question: turn.turn_no === task.turn_no ? task.question : null,
    messages: [],
    steers: [],
    operations: [],
    events: [],
    reports: [],
  }));
  for (const message of task.messages) turns[message.turn_no - 1].messages.push(message);
  for (const steer of task.steers) turns[steer.turn_no - 1].steers.push(steer);
  for (const event of task.events) turns[event.turn_no - 1].events.push(event);

  // 工作区只保留当前文件，报告卡片归到最后一次写入它的轮次。
  const writers = new Map<string, number>();
  for (const op of task.operations) {
    turns[op.turn_no - 1].operations.push(op);
    if (op.target_path) writers.set(op.target_path, op.turn_no);
  }
  for (const file of task.files) {
    if (!file.path.startsWith("reports/")) continue;
    const turn = turns[(writers.get(file.path) ?? 1) - 1];
    if (turn.status === "completed") turn.reports.push(file);
  }
  return turns.map((turn) => {
    const { entries, result } = buildTurn(turn);
    const written = new Set(turn.operations.map((op) => op.target_path));
    const updates = [];
    for (const file of task.files) {
      const latest = writers.get(file.path);
      if (!file.path.startsWith("reports/") || !latest || latest <= turn.turn_no) continue;
      if (written.has(file.path) || result.includes(file.path)) updates.push({ file, latest });
    }
    return { ...turn, entries, result, updates };
  });
}

// 追加要求按接收时间放回对话。只有从停止状态恢复时才显示继续标记。
function controlEntries(task: TurnHistory) {
  const steers = new Map(task.steers.map((steer) => [steer.id, steer]));
  const entries: { id: number; entry: Entry }[] = [];
  let pause: ControlEntry | undefined;
  for (const { id, kind, data, created_at } of task.events) {
    if (kind === "steer_received") {
      const steer = steers.get(String(data.id));
      if (steer) {
        entries.push({ id, entry: { key: steer.id, kind: "steer", steer } });
        steers.delete(steer.id);
      }
    }
    if (kind !== "status") continue;
    if (data.status === "stopped") {
      pause = {
        key: "status-" + id,
        kind: "control",
        markers: [{ label: "已停止运行", time: created_at }],
      };
      entries.push({ id, entry: pause });
    } else if (pause) {
      const label = data.status === "waiting" ? "继续等待确认" : "继续运行";
      if (data.status === "running" || data.status === "waiting") {
        const marker = { label, time: created_at };
        if (entries.at(-1)?.entry === pause) pause.markers.push(marker);
        else entries.push({ id, entry: { key: "status-" + id, kind: "control", markers: [marker] } });
      }
      pause = undefined;
    }
  }
  if (pause && task.status === "stopped") pause.active = true;
  for (const steer of steers.values()) {
    entries.push({ id: Number.MAX_SAFE_INTEGER, entry: { key: steer.id, kind: "steer", steer } });
  }
  return entries;
}

function buildTurn(task: TurnHistory) {
  const results = new Map<string, TaskMessage>();
  for (const message of task.messages) {
    if (message.role === "tool" && message.tool_call_id) results.set(message.tool_call_id, message);
  }
  const toolEvents = new Map<string, number>();
  const states = new Map<string, ToolStep["state"]>();
  for (const event of task.events) {
    const id = event.data.call_id;
    if (typeof id !== "string") continue;
    if (event.kind === "tool_started" || event.kind === "tool_skipped") {
      toolEvents.set(id, event.id);
    }
    switch (event.kind) {
      case "tool_started":
        states.set(id, "running");
        break;
      case "tool_finished":
        if (states.get(id) === "running") states.delete(id);
        break;
      case "tool_skipped":
        states.set(id, "skipped");
        break;
      case "operation_reused":
      case "operation_recovered":
        states.set(id, "reused");
        break;
    }
  }
  for (const op of task.operations) {
    if (op.status === "failed") states.set(op.call_id, "error");
  }

  function step(call: ToolCallItem): ToolStep {
    const message = results.get(call.id);
    let state = states.get(call.id) ?? "pending";
    if (state === "running" && !["running", "stopping"].includes(task.status)) state = "pending";
    if (message && state !== "skipped") {
      if (message.status === "error") state = "error";
      else if (state !== "error" && state !== "reused") state = "done";
    }
    return {
      ...call,
      state,
      label: TOOL_LABELS[call.name] ?? call.name,
      target: formatToolTarget(call.name, call.args),
      result: message ? formatMessageContent(message.content) : "",
    };
  }

  const entries: Entry[] = [];
  const controls = controlEntries(task);
  const models = task.events.filter((event) => event.kind === "model_finished");
  let nextControl = 0;
  let nextModel = 0;
  function insertBefore(eventId: number) {
    while (nextControl < controls.length && controls[nextControl].id < eventId) {
      entries.push(controls[nextControl++].entry);
    }
  }
  const recorded = new Set(task.steers.map((steer) => steer.id));
  task.messages.forEach((message, index) => {
    if (message.role === "tool") return;
    const text = formatMessageContent(message.content).trim();
    const key = String(index);
    if (message.role === "human" || message.role === "user") {
      if (index === 0 && text === task.goal.trim()) return;
      if (message.id && recorded.has(message.id)) return;
      if (text) entries.push({ key, kind: "user", text });
      return;
    }
    // 检查点可能没有保存中断前的最后一条模型回复。
    if (nextControl < controls.length && (message.role === "ai" || message.role === "assistant")) {
      const names = (message.tool_calls ?? []).map((call) => call.name).join();
      const content = JSON.stringify(message.content);
      for (let i = nextModel; i < models.length; i++) {
        const { data, id } = models[i];
        if (String(data.tools) !== names || JSON.stringify(data.content) !== content) continue;
        nextModel = i + 1;
        insertBefore(id);
        break;
      }
    }
    if (text) entries.push({ key, kind: "agent", text });
    for (const call of message.tool_calls ?? []) {
      const at = toolEvents.get(call.id);
      if (at !== undefined) insertBefore(at);
      const item = step(call);
      if (item.name === "ask_user" && task.question && !item.result && item.state !== "skipped")
        continue;
      if (item.name === "ask_user" && item.state === "done") {
        entries.push({ key: call.id, kind: "agent", text: item.target });
        entries.push({ key: call.id + "-answer", kind: "user", text: item.result });
        continue;
      }
      const previous = entries.at(-1);
      if (
        previous?.kind === "tools" &&
        previous.steps[0].name === item.name &&
        item.state === "done" &&
        previous.steps[0].state === "done"
      ) {
        previous.steps.push(item);
      } else {
        entries.push({ key: call.id, kind: "tools", steps: [item] });
      }
    }
  });
  const last = entries.at(-1);
  const result = task.status === "completed" && last?.kind === "agent" ? last.text : "";
  if (result) entries.pop();
  insertBefore(Infinity);
  return { entries, result };
}
