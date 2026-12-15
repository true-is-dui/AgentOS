import type { SteerRecord, TaskDetail, TaskMessage, ToolCallItem } from "@/types/api";
import { formatMessageContent, formatToolTarget, TOOL_LABELS } from "./format";

export interface ToolStep extends ToolCallItem {
  label: string;
  target: string;
  result: string;
  state: "done" | "pending" | "running" | "reused" | "skipped" | "error";
}

type Entry =
  | { key: string; kind: "user" | "agent"; text: string }
  | { key: string; kind: "steer"; steer: SteerRecord }
  | { key: string; kind: "tools"; steps: ToolStep[] };

export function buildTimeline(task: TaskDetail) {
  const results = new Map<string, TaskMessage>();
  for (const message of task.messages) {
    if (message.role === "tool" && message.tool_call_id) results.set(message.tool_call_id, message);
  }
  const states = new Map<string, ToolStep["state"]>();
  for (const event of task.events) {
    const id = event.data.call_id;
    if (typeof id !== "string") continue;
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
  let steerIndex = 0;
  task.messages.forEach((message, index) => {
    if (message.role === "tool") return;
    const text = formatMessageContent(message.content).trim();
    const key = String(index);
    if (message.role === "human" || message.role === "user") {
      if (index === 0 && text === task.goal.trim()) return;
      const steer = task.steers[steerIndex];
      if (steer && text === "追加要求：" + steer.text) {
        entries.push({ key: steer.id, kind: "steer", steer });
        steerIndex++;
      } else if (text) entries.push({ key, kind: "user", text });
      return;
    }
    if (text) entries.push({ key, kind: "agent", text });
    for (const call of message.tool_calls ?? []) {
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
  // 要求已接收但尚未进入检查点时，也要展示接收与生效时间。
  for (const steer of task.steers.slice(steerIndex))
    entries.push({ key: steer.id, kind: "steer", steer });
  const last = entries.at(-1);
  const result = task.status === "completed" && last?.kind === "agent" ? last.text : "";
  if (result) entries.pop();
  return { entries, result };
}
