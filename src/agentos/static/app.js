"use strict";

const $ = (id) => document.getElementById(id);
const statusNames = { running: "运行中", stopping: "正在停止", stopped: "已停止", waiting: "等待回答", completed: "已完成", failed: "执行失败" };
const statusDescriptions = {
  running: "正在执行。你可以随时追加要求，或请求在安全边界停止。",
  stopping: "已收到停止请求。当前步骤完成并保存状态后，将停止执行。",
  stopped: "执行状态已保留。点击继续运行即可完成剩余任务。",
  waiting: "Agent 正等待你的决定。回答下方问题后将继续执行。",
  completed: "任务已结束。可在右侧查看工作区文件与生成的报告。",
  failed: "执行遇到错误。查看错误与执行记录，解决原因后可重试继续。",
};
const eventNames = {
  created: "任务已创建", task_created: "任务已创建", status: "状态更新",
  started: "开始运行", running: "开始运行", resumed: "继续运行",
  stop_requested: "收到停止请求", stopped: "已停止并保存状态",
  steer_received: "收到追加要求", steer_applied: "追加要求已生效",
  ask_user: "等待用户确认", question: "等待用户确认", answered: "收到用户回答",
  answer: "收到用户回答", model_start: "开始模型推理", model_end: "模型推理完成",
  model_completed: "模型推理完成", tool_start: "开始工具调用", tool_end: "工具调用完成",
  tool_completed: "工具调用完成", tool_skipped: "跳过旧决策的工具调用",
  completed: "任务完成", failed: "任务执行失败", error: "执行错误",
  recovered: "已恢复任务状态", operation_reused: "复用已完成操作", checkpoint: "保存检查点",
  model_started: "开始模型推理", model_finished: "模型推理完成",
  tool_started: "开始工具调用", tool_finished: "工具调用完成",
  operation_recovered: "已核对并恢复文件操作", service_recovered: "服务重启后恢复任务",
};
const roleNames = { user: "你", human: "你", assistant: "Agent", ai: "Agent", tool: "工具结果", system: "系统" };
const state = { selected: localStorage.getItem("agentos.selected") || null, task: null, config: null, busy: false, polling: false, signatures: {}, questionId: null };

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function formatTime(value, date = false) {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return new Intl.DateTimeFormat("zh-CN", date ? { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" } : { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false }).format(parsed);
}

function textContent(value) {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map((part) => typeof part === "string" ? part : part.text || "").join("\n");
  return value == null ? "" : JSON.stringify(value, null, 2);
}

function changed(key, value) {
  const signature = JSON.stringify(value);
  if (state.signatures[key] === signature) return false;
  state.signatures[key] = signature;
  return true;
}

function showError(error) {
  if ($("create-dialog").open) {
    $("create-error").textContent = error.message || String(error);
    $("create-error").hidden = false;
    return;
  }
  $("error-banner").querySelector("span").textContent = error.message || String(error);
  $("error-banner").hidden = false;
}

function connected(ok) {
  document.body.classList.toggle("connected", ok);
  $("connection-label").textContent = ok ? "服务已连接" : "连接中断";
  $("connection-banner").hidden = ok;
  if (!ok) $("connection-banner").textContent = "暂时无法连接服务，正在自动重试。未发送的输入会保留。";
}

async function request(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { "Content-Type": "application/json", ...options.headers }, signal: AbortSignal.timeout(15000) });
  if (!response.ok) {
    let detail = `请求失败（${response.status}）`;
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail || body);
    } catch { /* Preserve the HTTP status when the response has no JSON body. */ }
    throw new Error(detail);
  }
  return response.json();
}

function statusBadge(status) { return element("span", `status ${status}`, statusNames[status] || status); }

function renderTasks(tasks) {
  if (!changed("tasks", [tasks, state.selected])) return;
  const list = $("task-list");
  list.replaceChildren();
  if (!tasks.length) list.append(element("p", "muted", "还没有任务，创建一个开始演示。"));
  for (const task of tasks) {
    const button = element("button", `task-item${task.id === state.selected ? " selected" : ""}`);
    button.type = "button";
    button.setAttribute("aria-current", task.id === state.selected ? "true" : "false");
    button.append(element("span", "task-item-title", task.goal));
    const meta = element("span", "task-item-meta");
    meta.append(statusBadge(task.status), element("time", "", formatTime(task.created_at, true)));
    button.append(meta);
    button.addEventListener("click", () => selectTask(task.id));
    list.append(button);
  }
}

function renderMessages(messages) {
  if (!changed("messages", messages)) return;
  const container = $("messages");
  container.replaceChildren();
  $("message-count").textContent = messages.length ? `${messages.length} 条` : "";
  if (!messages.length) container.append(element("p", "message-empty", "任务开始后，Agent 的回复会显示在这里。"));
  for (const message of messages) {
    const role = message.role || "assistant";
    const content = textContent(message.content);
    if (!content) continue;
    const item = element(role === "tool" ? "details" : "article", `message ${role}`);
    item.append(element(role === "tool" ? "summary" : "div", "message-role", roleNames[role] || role));
    item.append(element("div", "message-content", content));
    container.append(item);
  }
}

function renderQuestion(question) {
  $("question-panel").hidden = !question;
  if (!question) { state.questionId = null; return; }
  if (state.questionId === question.interrupt_id) return;
  state.questionId = question.interrupt_id;
  $("question-text").textContent = question.question;
  $("custom-answer").value = "";
  const options = $("question-options");
  options.replaceChildren(element("legend", "sr-only", "选择候选方案"));
  for (const option of question.options || []) {
    const label = element("label", "question-option");
    const input = element("input");
    input.type = "radio";
    input.name = "answer-option";
    input.value = option;
    input.checked = option === question.recommended;
    const text = element("span", "", option);
    if (option === question.recommended) text.append(element("span", "recommended", "推荐"));
    label.append(input, text);
    options.append(label);
  }
}

function renderSteers(steers) {
  if (!changed("steers", steers)) return;
  $("steer-history").replaceChildren();
  for (const steer of steers) {
    const entry = element("article", "steer-entry");
    entry.append(element("p", "", steer.text));
    const meta = element("div", "steer-meta");
    meta.append(element("span", `status ${steer.applied_at ? "completed" : "waiting"}`, steer.applied_at ? "已生效" : "已接收，等待生效"));
    meta.append(element("span", "", `接收 ${formatTime(steer.received_at)}`));
    if (steer.applied_at) meta.append(element("span", "", `生效 ${formatTime(steer.applied_at)}`));
    entry.append(meta);
    $("steer-history").append(entry);
  }
}

function fileUrl(taskId, path) { return `/api/tasks/${encodeURIComponent(taskId)}/files/${path.split("/").map(encodeURIComponent).join("/")}`; }
function formatSize(size) { return size < 1024 ? `${size} B` : size < 1048576 ? `${(size / 1024).toFixed(1)} KB` : `${(size / 1048576).toFixed(1)} MB`; }

async function previewFile(taskId, file) {
  const url = fileUrl(taskId, file.path);
  $("preview-title").textContent = file.path;
  $("preview-content").textContent = "正在读取文件…";
  $("preview-download").href = url;
  $("preview-dialog").showModal();
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(15000) });
    if (!response.ok) throw new Error(`文件读取失败（${response.status}）`);
    const text = await response.text();
    if ($("preview-download").getAttribute("href") === url) $("preview-content").textContent = text;
  } catch (error) { $("preview-content").textContent = error.message; }
}

function renderFiles(files) {
  if (!changed("files", files)) return;
  $("file-count").textContent = files.length;
  $("file-list").replaceChildren();
  if (!files.length) $("file-list").append(element("p", "muted", "工作区暂无文件。"));
  const taskId = state.selected;
  for (const file of [...files].sort((a, b) => Number(b.path.startsWith("reports/")) - Number(a.path.startsWith("reports/")) || a.path.localeCompare(b.path))) {
    const extension = file.path.split(".").pop().toLowerCase();
    const row = element("div", "file-row");
    const isText = ["md", "txt", "json", "toml", "yaml", "yml", "csv", "py", "js", "log", "ini", "cfg"].includes(extension);
    row.append(element("span", "file-kind", extension.length < 5 ? extension.toUpperCase() : "FILE"));
    const link = element(isText ? "button" : "a", "file-link", file.path);
    if (isText) { link.type = "button"; link.addEventListener("click", () => previewFile(taskId, file)); }
    else { link.href = fileUrl(taskId, file.path); link.target = "_blank"; link.rel = "noopener"; }
    row.append(link, element("span", "file-size", formatSize(file.size)));
    $("file-list").append(row);
  }
}

function renderEvents(events) {
  if (!changed("events", events)) return;
  const list = $("event-list");
  const openIds = new Set([...list.querySelectorAll("details[open]")].map((node) => node.dataset.id));
  const scrollTop = list.scrollTop;
  list.replaceChildren();
  $("event-count").textContent = events.length;
  if (!events.length) list.append(element("p", "muted", "运行事件将显示在这里。"));
  for (const event of events.slice(-100).reverse()) {
    const item = element("details", "event");
    item.dataset.id = String(event.id);
    item.open = openIds.has(String(event.id));
    const summary = element("summary");
    const name = event.data?.tool || event.data?.name;
    summary.append(element("span", "event-title", `${eventNames[event.kind] || event.kind}${typeof name === "string" ? `：${name}` : ""}`));
    summary.append(element("time", "", formatTime(event.created_at)));
    item.append(summary, element("pre", "", JSON.stringify(event.data ?? {}, null, 2)));
    list.append(item);
  }
  list.scrollTop = scrollTop;
}

function renderMetrics(metrics = {}) {
  if (!changed("metrics", metrics)) return;
  $("metrics").replaceChildren();
  for (const [label, value] of [["模型调用", metrics.model_calls || 0], ["输入 Token", metrics.input_tokens || 0], ["输出 Token", metrics.output_tokens || 0], ["模型耗时", `${Number(metrics.model_seconds || 0).toFixed(1)} s`]]) {
    const row = element("div");
    row.append(element("dt", "", label), element("dd", "", typeof value === "number" ? value.toLocaleString("zh-CN") : value));
    $("metrics").append(row);
  }
}

function renderTask(task) {
  state.task = task;
  $("empty-state").hidden = true;
  $("task-view").hidden = false;
  $("task-status").className = `status ${task.status}`;
  $("task-status").textContent = statusNames[task.status] || task.status;
  $("task-created").textContent = `创建于 ${formatTime(task.created_at, true)}`;
  $("task-goal").textContent = task.goal;
  $("status-description").textContent = statusDescriptions[task.status] || "";
  $("stop-task").hidden = !["running", "stopping"].includes(task.status);
  $("stop-task").disabled = state.busy || task.status === "stopping";
  $("stop-task").textContent = task.status === "stopping" ? "等待安全停止" : "停止运行";
  $("continue-task").hidden = !["stopped", "failed"].includes(task.status);
  $("continue-task").disabled = state.busy;
  $("continue-task").textContent = task.status === "failed" ? "重试继续" : "继续运行";
  $("task-error").hidden = !task.error;
  $("task-error").textContent = task.error || "";
  const canSteer = ["running", "stopping", "stopped", "waiting"].includes(task.status);
  $("steer-text").disabled = !canSteer || state.busy;
  $("steer-submit").disabled = !canSteer || state.busy;
  $("steer-hint").textContent = canSteer ? "已开始的操作会先完成。" : "当前任务已结束，可新建任务继续整理。";
  $("answer-submit").disabled = state.busy;
  renderQuestion(task.question);
  renderMessages(task.messages || []);
  renderSteers(task.steers || []);
  renderFiles(task.files || []);
  renderEvents(task.events || []);
  renderMetrics(task.metrics);
}

async function selectTask(id) {
  state.selected = id;
  state.task = null;
  $("task-view").hidden = true;
  localStorage.setItem("agentos.selected", id);
  state.signatures = {};
  state.questionId = null;
  $("steer-text").value = "";
  try {
    const task = await request(`/api/tasks/${encodeURIComponent(id)}`);
    if (state.selected === id) renderTask(task);
    await refresh();
  } catch (error) { showError(error); }
}

async function refresh() {
  if (state.polling) return;
  state.polling = true;
  try {
    if (!state.config) {
      state.config = await request("/api/config");
      $("model-label").textContent = state.config.configured ? state.config.model : "模型尚未配置";
      $("model-label").title = state.config.configured ? `当前模型：${state.config.model}` : "请配置服务端 DeepSeek API 密钥后创建任务。";
      $("create-submit").disabled = !state.config.configured;
      if (!$("goal-input").value) $("goal-input").value = state.config.demo_prompt || "";
    }
    const selectedBeforeFetch = state.selected;
    const tasks = await request("/api/tasks");
    if (state.selected === selectedBeforeFetch && !tasks.some((task) => task.id === state.selected)) {
      state.selected = tasks[0]?.id || null;
      state.signatures = {};
      state.questionId = null;
      if (state.selected) localStorage.setItem("agentos.selected", state.selected);
      else localStorage.removeItem("agentos.selected");
    }
    renderTasks(tasks);
    if (state.selected) {
      const selected = state.selected;
      const task = await request(`/api/tasks/${encodeURIComponent(selected)}`);
      if (state.selected === selected) renderTask(task);
    }
    connected(true);
  } catch { connected(false); }
  finally { state.polling = false; }
}

async function mutate(action) {
  if (state.busy) return;
  state.busy = true;
  $("error-banner").hidden = true;
  $("create-error").hidden = true;
  $("create-submit").disabled = true;
  if (state.task) renderTask(state.task);
  try { await action(); }
  catch (error) { showError(error); }
  finally {
    state.busy = false;
    $("create-submit").disabled = !state.config?.configured;
    if (state.task) renderTask(state.task);
    await refresh();
  }
}

function openCreate() { $("create-error").hidden = true; $("create-dialog").showModal(); $("goal-input").focus(); }
$("new-task").addEventListener("click", openCreate);
$("empty-create").addEventListener("click", openCreate);
$("use-demo").addEventListener("click", () => { $("goal-input").value = state.config?.demo_prompt || ""; $("goal-input").focus(); });
document.querySelectorAll("[data-close]").forEach((button) => button.addEventListener("click", () => $(button.dataset.close).close()));
$("error-banner").querySelector("button").addEventListener("click", () => { $("error-banner").hidden = true; });
$("create-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const goal = $("goal-input").value.trim();
  if (!goal) return;
  mutate(async () => {
    const task = await request("/api/tasks", { method: "POST", body: JSON.stringify({ goal }) });
    $("create-dialog").close();
    await selectTask(task.id);
  });
});
for (const [button, endpoint] of [["stop-task", "stop"], ["continue-task", "continue"]]) {
  $(button).addEventListener("click", () => mutate(async () => {
    await request(`/api/tasks/${encodeURIComponent(state.selected)}/${endpoint}`, { method: "POST" });
  }));
}
$("steer-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const text = $("steer-text").value.trim();
  if (!text) return;
  mutate(async () => {
    await request(`/api/tasks/${encodeURIComponent(state.selected)}/steer`, { method: "POST", body: JSON.stringify({ text }) });
    $("steer-text").value = "";
  });
});
$("answer-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const answer = $("custom-answer").value.trim() || document.querySelector('input[name="answer-option"]:checked')?.value;
  if (!answer) { $("custom-answer").focus(); showError(new Error("请选择候选方案，或输入自己的决定。")); return; }
  const interrupt_id = state.questionId;
  mutate(async () => {
    await request(`/api/tasks/${encodeURIComponent(state.selected)}/answer`, { method: "POST", body: JSON.stringify({ interrupt_id, answer }) });
  });
});
for (const [input, form] of [["goal-input", "create-form"], ["steer-text", "steer-form"], ["custom-answer", "answer-form"]]) {
  $(input).addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) { event.preventDefault(); $(form).requestSubmit(); }
  });
}
refresh();
setInterval(refresh, 1000);
