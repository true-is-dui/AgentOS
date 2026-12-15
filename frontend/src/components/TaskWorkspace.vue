<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import {
  ChatLineSquare,
  Check,
  Close,
  Document,
  EditPen,
  Folder,
  InfoFilled,
  Printer,
  Promotion,
  Search,
  Switch,
} from "@element-plus/icons-vue";
import QuestionPanel from "@/components/QuestionPanel.vue";
import type { TaskDetail, TaskMessage, TaskOperation, ToolCallItem } from "@/types/api";
import {
  TOOL_LABELS,
  describeActiveWork,
  formatMessageContent,
  formatTime,
  formatToolTarget,
  shortId,
} from "@/utils/format";
import { renderMarkdown } from "@/utils/markdown";

const props = defineProps<{
  task: TaskDetail;
  streamingText: string;
  busy: boolean;
  onSteer: (text: string) => Promise<boolean>;
}>();

const emit = defineEmits<{
  answer: [payload: { interruptId: string; answer: string }];
  validationError: [message: string];
}>();

const draftKey = (id: string) => `agentos.steer.${id}`;
const steerText = ref(sessionStorage.getItem(draftKey(props.task.id)) ?? "");
watch(steerText, (text) => {
  if (text) sessionStorage.setItem(draftKey(props.task.id), text);
  else sessionStorage.removeItem(draftKey(props.task.id));
}, { flush: "sync" });
const scrollEl = ref<HTMLElement | null>(null);
const steerSummaryExpanded = ref(false);
let pinnedToBottom = true;

watch(
  () => props.task.id,
  (id, previousId) => {
    sessionStorage.setItem(draftKey(previousId), steerText.value);
    steerText.value = sessionStorage.getItem(draftKey(id)) ?? "";
    steerSummaryExpanded.value = false;
    pinnedToBottom = true;
    void nextTick(() => scrollToBottom(false));
  },
);

const canSteer = computed(() =>
  ["running", "stopping", "stopped", "waiting", "failed"].includes(props.task.status),
);

const toolResultByCallId = computed(() => {
  const map = new Map<string, TaskMessage>();
  for (const msg of props.task.messages) {
    if (msg.role === "tool" && msg.tool_call_id) {
      map.set(msg.tool_call_id, msg);
    }
  }
  return map;
});

const opByCallId = computed(() => {
  const map = new Map<string, TaskOperation>();
  for (const op of props.task.operations ?? []) {
    map.set(op.call_id, op);
  }
  return map;
});

const reusedCallIds = computed(() => {
  const set = new Set<string>();
  for (const ev of props.task.events ?? []) {
    if (ev.kind === "operation_reused" || ev.kind === "operation_recovered") {
      const id = ev.data?.call_id;
      if (typeof id === "string" && id) set.add(id);
    }
  }
  return set;
});

const skippedCallIds = computed(() => {
  const set = new Set<string>();
  for (const ev of props.task.events ?? []) {
    if (ev.kind === "tool_skipped") {
      const id = ev.data?.call_id;
      if (typeof id === "string" && id) set.add(id);
    }
  }
  return set;
});

interface ToolStepView {
  id: string;
  name: string;
  label: string;
  target: string;
  args: Record<string, unknown>;
  resultText: string;
  isAskUser: boolean;
  status: "running" | "done" | "reused" | "skipped" | "error";
  statusLabel: string;
}

interface TimelineEntry {
  key: string;
  kind: "steer" | "agent" | "user";
  text: string;
  html: string;
  appliedAt: string | null;
  steps: ToolStepView[];
}

function buildToolStep(tc: ToolCallItem): ToolStepView {
  const result = toolResultByCallId.value.get(tc.id);
  const op = opByCallId.value.get(tc.id);
  const resultText = result ? formatMessageContent(result.content) : "";
  const isAskUser = tc.name === "ask_user";
  let status: ToolStepView["status"] = "running";
  let statusLabel = "执行中";

  if (skippedCallIds.value.has(tc.id)) {
    status = "skipped";
    statusLabel = "已跳过";
  } else if (result?.status === "error" || op?.status === "failed") {
    status = "error";
    statusLabel = "失败";
  } else if (reusedCallIds.value.has(tc.id)) {
    status = "reused";
    statusLabel = "复用已提交";
  } else if (result) {
    status = "done";
    statusLabel = isAskUser ? "已确认" : "完成";
  }

  return {
    id: tc.id,
    name: tc.name,
    label: TOOL_LABELS[tc.name] ?? tc.name,
    target: formatToolTarget(tc.name, tc.args ?? {}),
    args: tc.args ?? {},
    resultText,
    isAskUser,
    status,
    statusLabel,
  };
}

const timelineEntries = computed<TimelineEntry[]>(() => {
  const entries: TimelineEntry[] = [];
  let skippedGoal = false;
  let steerCursor = 0;

  props.task.messages.forEach((message, index) => {
    if (message.role === "tool") return;
    const text = formatMessageContent(message.content).trim();

    if (message.role === "human" || message.role === "user") {
      if (!skippedGoal && text === props.task.goal.trim()) {
        skippedGoal = true;
        return;
      }
      if (text.startsWith("追加要求：")) {
        const cleanText = text.slice("追加要求：".length).trim();
        const matchedSteer =
          props.task.steers.find((s, i) => i >= steerCursor && s.text.trim() === cleanText) ??
          props.task.steers[steerCursor];
        if (matchedSteer) steerCursor += 1;
        entries.push({
          key: `steer-${index}`,
          kind: "steer",
          text: cleanText,
          html: "",
          appliedAt: matchedSteer?.applied_at ?? null,
          steps: [],
        });
        return;
      }
      if (text) {
        entries.push({
          key: `user-${index}`,
          kind: "user",
          text,
          html: "",
          appliedAt: null,
          steps: [],
        });
      }
      return;
    }

    const rawCalls = message.tool_calls ?? [];
    const steps = rawCalls
      .map(buildToolStep)
      // Hide unanswered ask_user step because QuestionPanel renders it prominently below.
      .filter((step) => !(step.isAskUser && step.status === "running" && props.task.question));

    if (!text && !steps.length) return;
    entries.push({
      key: `agent-${index}`,
      kind: "agent",
      text,
      html: text ? renderMarkdown(text) : "",
      appliedAt: null,
      steps,
    });
  });

  return entries;
});

const pendingSteers = computed(() => props.task.steers.filter((s) => !s.applied_at));
const appliedSteerCount = computed(() => props.task.steers.filter((s) => Boolean(s.applied_at)).length);

const streamingHtml = computed(() => (props.streamingText ? renderMarkdown(props.streamingText) : ""));

const activeWorkText = computed(() =>
  describeActiveWork(props.task.status, props.task.events ?? []),
);

const composerHint = computed(() => {
  switch (props.task.status) {
    case "running":
    case "stopping":
      return "将在下一次模型决策前注入上下文 · Ctrl/⌘ + Enter 发送";
    case "stopped":
      return "追加要求会保留，点击「继续运行」后生效 · Ctrl/⌘ + Enter";
    case "waiting":
      return "也可同时追加要求，回答问题继续后生效 · Ctrl/⌘ + Enter";
    case "failed":
      return "可先补充修正要求，再点击右上角「重试继续」";
    default:
      return "任务已完成，点击左侧「新建任务」开始新整理";
  }
});

function toolIcon(name: string) {
  switch (name) {
    case "list_files":
      return Folder;
    case "search_files":
      return Search;
    case "read_file":
      return Document;
    case "move_file":
      return Switch;
    case "write_file":
      return EditPen;
    case "render_pdf":
      return Printer;
    case "ask_user":
      return ChatLineSquare;
    default:
      return Document;
  }
}

function handleScroll() {
  const el = scrollEl.value;
  if (!el) return;
  pinnedToBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 120;
}

function scrollToBottom(smooth = true) {
  const el = scrollEl.value;
  if (!el) return;
  el.scrollTo({ top: el.scrollHeight, behavior: smooth ? "smooth" : "auto" });
}

watch(
  () => [
    timelineEntries.value.length,
    props.streamingText.length,
    props.task.status,
    props.task.question?.interrupt_id ?? "",
    pendingSteers.value.length,
  ],
  async () => {
    if (!pinnedToBottom) return;
    await nextTick();
    scrollToBottom(false);
  },
);

async function submitSteer() {
  const trimmed = steerText.value.trim();
  if (!trimmed || !canSteer.value || props.busy) return;
  const ok = await props.onSteer(trimmed);
  if (ok) {
    steerText.value = "";
    pinnedToBottom = true;
    await nextTick();
    scrollToBottom(true);
  }
}

function handleSteerKeydown(event: Event | KeyboardEvent) {
  if (event instanceof KeyboardEvent && event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    void submitSteer();
  }
}
</script>

<template>
  <section id="task-view" class="task-workspace">
    <div ref="scrollEl" class="timeline-scroll" @scroll="handleScroll">
      <div class="timeline-inner">
        <div id="messages" class="messages-stream">
          <div class="msg-row msg-user">
            <div class="user-bubble">
              <small id="task-model">
                {{ task.provider ? task.provider + " / " + task.model : "历史任务未记录模型" }}
              </small>
              <div id="task-goal" class="user-bubble-text">{{ task.goal }}</div>
            </div>
          </div>

          <template v-for="entry in timelineEntries" :key="entry.key">
            <div v-if="entry.kind === 'steer'" class="msg-row msg-user">
              <div class="steer-bubble">
                <div class="steer-bubble-head">
                  <span class="steer-tag">运行中追加</span>
                  <span class="steer-state">已生效</span>
                  <time v-if="entry.appliedAt" class="tabular-nums">
                    {{ formatTime(entry.appliedAt) }}
                  </time>
                </div>
                <div class="steer-bubble-text">{{ entry.text }}</div>
              </div>
            </div>

            <div v-else-if="entry.kind === 'user'" class="msg-row msg-user">
              <div class="user-bubble">
                <div class="user-bubble-text">{{ entry.text }}</div>
              </div>
            </div>

            <article v-else class="msg-row msg-agent">
              <!-- eslint-disable-next-line vue/no-v-html -->
              <div v-if="entry.html" class="md-prose agent-prose" v-html="entry.html" />

              <div v-if="entry.steps.length" class="tool-steps">
                <template v-for="step in entry.steps" :key="step.id">
                  <details v-if="step.isAskUser" class="decision-recap">
                    <summary class="decision-summary">
                      <el-icon class="decision-icon"><ChatLineSquare /></el-icon>
                      <span class="decision-label">已确认范围</span>
                      <span class="decision-answer">{{ step.resultText }}</span>
                    </summary>
                    <div class="step-detail">
                      <div class="step-detail-block">
                        <span class="detail-key">提问内容</span>
                        <p class="detail-text">{{ step.target }}</p>
                      </div>
                      <div class="step-detail-block">
                        <span class="detail-key">你的决定</span>
                        <p class="detail-text">{{ step.resultText }}</p>
                      </div>
                    </div>
                  </details>

                  <details v-else class="tool-step" :class="`step-${step.status}`">
                    <summary class="tool-summary">
                      <el-icon class="tool-icon"><component :is="toolIcon(step.name)" /></el-icon>
                      <span class="tool-verb">{{ step.label }}</span>
                      <span v-if="step.target" class="tool-target mono">{{ step.target }}</span>
                      <span class="tool-status" :class="`badge-${step.status}`">
                        <el-icon v-if="step.status === 'done'"><Check /></el-icon>
                        <el-icon v-else-if="step.status === 'error'"><Close /></el-icon>
                        <span v-else>{{ step.statusLabel }}</span>
                      </span>
                    </summary>
                    <div class="step-detail">
                      <div v-if="Object.keys(step.args).length" class="step-detail-block">
                        <span class="detail-key">调用参数</span>
                        <pre class="detail-pre">{{ JSON.stringify(step.args, null, 2) }}</pre>
                      </div>
                      <div v-if="step.resultText" class="step-detail-block">
                        <span class="detail-key">返回结果</span>
                        <pre class="detail-pre">{{ step.resultText }}</pre>
                      </div>
                    </div>
                  </details>
                </template>
              </div>
            </article>
          </template>

          <article v-if="streamingHtml" class="msg-row msg-agent streaming-turn">
            <!-- eslint-disable-next-line vue/no-v-html -->
            <div class="md-prose agent-prose" v-html="streamingHtml" />
            <span class="streaming-caret" aria-hidden="true" />
          </article>

          <div
            v-for="steer in pendingSteers"
            :key="steer.id"
            class="msg-row msg-user"
          >
            <div class="steer-bubble pending">
              <div class="steer-bubble-head">
                <span class="steer-tag">运行中追加</span>
                <span class="steer-state pending">等待生效</span>
                <time class="tabular-nums">{{ formatTime(steer.received_at) }}</time>
              </div>
              <div class="steer-bubble-text">{{ steer.text }}</div>
            </div>
          </div>
        </div>

        <div
          v-if="task.status === 'running' || task.status === 'stopping'"
          class="live-status-row"
          role="status"
        >
          <span class="live-dot" :class="{ stopping: task.status === 'stopping' }" />
          <span>{{ activeWorkText }}</span>
        </div>

        <div v-if="task.status === 'stopped'" class="checkpoint-banner" role="status">
          <el-icon class="checkpoint-icon"><InfoFilled /></el-icon>
          <div class="checkpoint-copy">
            <strong>执行已在安全边界暂停</strong>
            <span>
              检查点
              <code class="mono">{{ shortId(task.checkpoint_id, 10) }}</code>
              已持久化，已完成的操作不会重复执行。点击右上角「继续运行」即可恢复。
            </span>
          </div>
        </div>

        <el-alert
          v-if="task.error"
          id="task-error"
          type="error"
          :title="task.error"
          show-icon
          :closable="false"
        />

        <QuestionPanel
          v-if="task.question"
          :question="task.question"
          :busy="busy"
          @submit="emit('answer', $event)"
          @validation-error="emit('validationError', $event)"
        />
      </div>
    </div>

    <div class="composer-dock">
      <div class="composer-wrap">
        <div v-if="task.steers.length" id="steer-history" class="steer-strip">
          <button
            type="button"
            class="steer-strip-btn"
            @click="steerSummaryExpanded = !steerSummaryExpanded"
          >
            <span class="steer-strip-dot" :class="{ pending: pendingSteers.length > 0 }" />
            <span>
              追加要求：
              <template v-if="pendingSteers.length">{{ pendingSteers.length }} 条等待生效</template>
              <template v-if="pendingSteers.length && appliedSteerCount"> · </template>
              <template v-if="appliedSteerCount">{{ appliedSteerCount }} 条已生效</template>
            </span>
            <span class="steer-strip-toggle">{{ steerSummaryExpanded ? "收起" : "详情" }}</span>
          </button>
          <div v-if="steerSummaryExpanded" class="steer-strip-list">
            <div v-for="steer in task.steers" :key="steer.id" class="steer-strip-item tabular-nums">
              <span class="steer-strip-text">{{ steer.text }}</span>
              <span class="steer-strip-meta">
                {{ steer.applied_at ? `已生效 ${formatTime(steer.applied_at)}` : `待生效 ${formatTime(steer.received_at)}` }}
              </span>
            </div>
          </div>
        </div>
        <div v-else id="steer-history" class="steer-empty" />

        <div class="composer-box" :class="{ disabled: !canSteer || busy }">
          <el-input
            id="steer-text"
            v-model="steerText"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 5 }"
            :maxlength="8000"
            resize="none"
            :disabled="!canSteer || busy"
            placeholder="运行中随时追加或修正要求，例如：保留 archive/ 归档目录，报告新增依赖分析"
            @keydown="handleSteerKeydown"
          />
          <div class="composer-footer">
            <span id="steer-hint" class="composer-hint">{{ composerHint }}</span>
            <el-button
              id="steer-submit"
              type="primary"
              size="small"
              :icon="Promotion"
              :disabled="!canSteer || busy || !steerText.trim()"
              @click="submitSteer"
            >
              发送要求
            </el-button>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.task-workspace {
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
  background: var(--agentos-bg);
}

.timeline-scroll {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 24px 32px 36px;
  scrollbar-width: thin;
  scrollbar-color: #d1d8e3 transparent;
}

.timeline-inner {
  width: min(780px, 100%);
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.messages-stream {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.msg-user {
  display: flex;
  justify-content: flex-end;
}

.user-bubble {
  max-width: min(82%, 620px);
  padding: 12px 16px;
  border-radius: 14px;
  background: #f1f5f9;
  color: var(--agentos-ink);
  font-size: 14.5px;
  line-height: 1.65;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.steer-bubble {
  max-width: min(80%, 580px);
  padding: 10px 14px;
  border-radius: 12px;
  background: var(--agentos-accent-soft);
  border: 1px solid #cfe0f0;
  color: var(--agentos-ink);
}

.steer-bubble.pending {
  background: var(--agentos-waiting-soft);
  border-color: var(--agentos-waiting-border);
}

.steer-bubble-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
  font-size: 11.5px;
  color: var(--agentos-muted);
}

.steer-tag {
  font-weight: 600;
  color: var(--agentos-accent);
}

.steer-bubble.pending .steer-tag {
  color: var(--agentos-waiting);
}

.steer-state {
  padding: 0 6px;
  border-radius: 999px;
  background: #dcfce7;
  color: var(--agentos-success);
  font-weight: 550;
}

.steer-state.pending {
  background: #fef3c7;
  color: var(--agentos-waiting);
}

.steer-bubble-text {
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.msg-agent {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.agent-prose {
  max-width: 72ch;
}

.streaming-turn {
  position: relative;
}

.streaming-caret {
  display: inline-block;
  width: 7px;
  height: 14px;
  border-radius: 2px;
  background: var(--agentos-accent);
  animation: blink-caret 0.9s steps(1) infinite;
}

@keyframes blink-caret {
  0%,
  49% {
    opacity: 1;
  }
  50%,
  100% {
    opacity: 0;
  }
}

.tool-steps {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.tool-step,
.decision-recap {
  border: 1px solid var(--agentos-line);
  border-radius: 9px;
  background: var(--agentos-panel);
  transition: border-color 0.14s ease;
}

.tool-step:hover,
.decision-recap:hover {
  border-color: var(--agentos-line-strong);
}

.decision-recap {
  border-color: #ead7b0;
  background: #fffdf7;
}

.tool-summary,
.decision-summary {
  list-style: none;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 11px;
  font-size: 12.5px;
  line-height: 1.45;
  color: var(--agentos-ink-2);
  user-select: none;
}

.tool-summary::-webkit-details-marker,
.decision-summary::-webkit-details-marker {
  display: none;
}

.tool-icon {
  color: var(--agentos-muted);
  font-size: 14px;
  flex-shrink: 0;
}

.decision-icon {
  color: var(--agentos-waiting);
  font-size: 14px;
  flex-shrink: 0;
}

.tool-verb {
  font-weight: 550;
  color: var(--agentos-ink);
  flex-shrink: 0;
}

.decision-label {
  font-weight: 600;
  color: #92400e;
  flex-shrink: 0;
}

.tool-target {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: var(--agentos-muted);
}

.decision-answer {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--agentos-ink);
}

.tool-status {
  margin-left: auto;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: 11px;
  font-weight: 550;
  padding: 1px 7px;
  border-radius: 999px;
}

.badge-done {
  color: var(--agentos-success);
  background: var(--agentos-success-soft);
}

.badge-reused {
  color: var(--agentos-accent);
  background: var(--agentos-accent-soft);
}

.badge-skipped {
  color: var(--agentos-waiting);
  background: #fef3c7;
}

.badge-running {
  color: var(--agentos-running);
  background: var(--agentos-running-soft);
}

.badge-error {
  color: var(--agentos-danger);
  background: var(--agentos-danger-soft);
}

.step-detail {
  padding: 10px 12px 12px;
  border-top: 1px solid var(--agentos-line);
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: #ffffff;
  border-radius: 0 0 9px 9px;
}

.step-detail-block {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.detail-key {
  font-size: 11px;
  font-weight: 600;
  color: var(--agentos-subtle);
}

.detail-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--agentos-ink);
  white-space: pre-wrap;
}

.detail-pre {
  margin: 0;
  padding: 9px 11px;
  border-radius: 7px;
  background: var(--agentos-surface);
  font-family: var(--font-mono);
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--agentos-ink-2);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 220px;
  overflow-y: auto;
}

.live-status-row {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  padding: 6px 2px;
  font-size: 13px;
  color: var(--agentos-muted);
}

.live-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--agentos-running);
  animation: pulse-live 1.5s ease-in-out infinite;
  flex-shrink: 0;
}

.live-dot.stopping {
  background: #d97706;
}

@keyframes pulse-live {
  0%,
  100% {
    opacity: 1;
    transform: scale(1);
  }
  50% {
    opacity: 0.45;
    transform: scale(0.82);
  }
}

.checkpoint-banner {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 13px 16px;
  border-radius: 10px;
  border: 1px solid var(--agentos-line-strong);
  background: var(--agentos-surface);
  font-size: 13px;
  color: var(--agentos-ink-2);
}

.checkpoint-icon {
  color: var(--agentos-accent);
  font-size: 16px;
  margin-top: 2px;
  flex-shrink: 0;
}

.checkpoint-copy {
  display: flex;
  flex-direction: column;
  gap: 3px;
  line-height: 1.55;
}

.checkpoint-copy strong {
  font-size: 13.5px;
  color: var(--agentos-ink);
}

.checkpoint-copy code {
  padding: 1px 5px;
  border-radius: 4px;
  background: #ffffff;
  border: 1px solid var(--agentos-line);
  font-size: 11.5px;
}

.composer-dock {
  flex: none;
  padding: 10px 32px 16px;
  border-top: 1px solid var(--agentos-line);
  background: var(--agentos-bg);
}

.composer-wrap {
  width: min(780px, 100%);
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.steer-strip {
  border: 1px solid var(--agentos-line);
  border-radius: 8px;
  background: var(--agentos-panel);
  overflow: hidden;
}

.steer-strip-btn {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border: 0;
  background: transparent;
  font: inherit;
  font-size: 12px;
  color: var(--agentos-muted);
  cursor: pointer;
  text-align: left;
}

.steer-strip-btn:hover {
  color: var(--agentos-ink);
}

.steer-strip-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--agentos-success);
  flex-shrink: 0;
}

.steer-strip-dot.pending {
  background: #d97706;
}

.steer-strip-toggle {
  margin-left: auto;
  color: var(--agentos-accent);
  font-weight: 550;
}

.steer-strip-list {
  padding: 6px 12px 9px;
  border-top: 1px solid var(--agentos-line);
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.steer-strip-item {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  font-size: 12px;
}

.steer-strip-text {
  color: var(--agentos-ink-2);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.steer-strip-meta {
  flex-shrink: 0;
  font-size: 11px;
  color: var(--agentos-subtle);
}

.steer-empty {
  display: none;
}

.composer-box {
  border: 1px solid var(--agentos-line-strong);
  border-radius: 12px;
  background: #ffffff;
  overflow: hidden;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.composer-box:focus-within {
  border-color: var(--agentos-accent);
  box-shadow: 0 0 0 3px var(--agentos-accent-ring);
}

.composer-box.disabled {
  background: var(--agentos-rail);
  border-color: var(--agentos-line);
}

.composer-box :deep(.el-textarea__inner) {
  border: 0;
  box-shadow: none;
  padding: 11px 14px 4px;
  background: transparent;
  font-size: 14px;
  line-height: 1.6;
  color: var(--agentos-ink);
}

.composer-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 10px 9px 14px;
}

.composer-hint {
  font-size: 12px;
  color: var(--agentos-subtle);
}
</style>
