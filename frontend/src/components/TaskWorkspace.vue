<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Promotion } from "@element-plus/icons-vue";
import QuestionPanel from "@/components/QuestionPanel.vue";
import type { TaskDetail } from "@/types/api";
import {
  ROLE_NAMES,
  STATUS_DESCRIPTIONS,
  formatMessageContent,
  formatTime,
} from "@/utils/format";

const props = defineProps<{
  task: TaskDetail;
  busy: boolean;
}>();

const emit = defineEmits<{
  steer: [text: string];
  answer: [payload: { interruptId: string; answer: string }];
  validationError: [message: string];
}>();

const steerText = ref("");
const goalExpanded = ref(false);

watch(
  () => props.task.id,
  () => {
    steerText.value = "";
    goalExpanded.value = false;
  },
);

const canSteer = computed(() =>
  ["running", "stopping", "stopped", "waiting"].includes(props.task.status),
);

const formattedMessages = computed(() =>
  props.task.messages
    .map((message, index) => ({
      id: `${index}-${message.role}`,
      role: message.role || "assistant",
      content: formatMessageContent(message.content),
    }))
    .filter((item) => Boolean(item.content)),
);

function submitSteer() {
  const trimmed = steerText.value.trim();
  if (!trimmed || !canSteer.value || props.busy) return;
  emit("steer", trimmed);
  steerText.value = "";
}

function handleSteerKeydown(event: Event | KeyboardEvent) {
  if (event instanceof KeyboardEvent && event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    submitSteer();
  }
}
</script>

<template>
  <section id="task-view" class="task-workspace">
    <div class="timeline-scroll">
      <div class="timeline-inner">
        <div class="goal-summary-bar">
          <div class="goal-summary-top">
            <span id="status-description" class="status-note" role="status">
              {{ STATUS_DESCRIPTIONS[task.status] ?? "" }}
            </span>
            <button
              type="button"
              class="goal-toggle-btn"
              @click="goalExpanded = !goalExpanded"
            >
              {{ goalExpanded ? "收起任务目标" : "查看任务目标" }}
            </button>
          </div>
          <p v-show="goalExpanded" id="task-goal" class="goal-full-text">{{ task.goal }}</p>
        </div>

        <el-alert
          v-if="task.error"
          id="task-error"
          type="error"
          :title="task.error"
          show-icon
          :closable="false"
        />

        <div id="messages" class="messages-stream">
          <div v-if="!formattedMessages.length" class="stream-empty">
            任务已启动，正在等待 Agent 生成第一条输出…
          </div>

          <template v-for="message in formattedMessages" :key="message.id">
            <div
              v-if="message.role === 'human' || message.role === 'user'"
              class="msg-row msg-user"
            >
              <div class="user-bubble">{{ message.content }}</div>
            </div>

            <details v-else-if="message.role === 'tool'" class="msg-tool">
              <summary>{{ ROLE_NAMES[message.role] ?? message.role }}</summary>
              <pre>{{ message.content }}</pre>
            </details>

            <article v-else class="msg-row msg-agent">
              <div class="msg-agent-label">
                {{ ROLE_NAMES[message.role] ?? message.role }}
              </div>
              <div class="msg-agent-prose">{{ message.content }}</div>
            </article>
          </template>
        </div>

        <div v-if="task.steers.length" id="steer-history" class="steer-timeline">
          <div class="steer-timeline-label">运行中追加要求</div>
          <div v-for="steer in task.steers" :key="steer.id" class="steer-item">
            <p class="steer-item-text">{{ steer.text }}</p>
            <div class="steer-item-meta tabular-nums">
              <el-tag
                size="small"
                effect="light"
                disable-transitions
                :type="steer.applied_at ? 'success' : 'warning'"
              >
                {{ steer.applied_at ? "已生效" : "已接收，等待生效" }}
              </el-tag>
              <span>接收 {{ formatTime(steer.received_at) }}</span>
              <span v-if="steer.applied_at">生效 {{ formatTime(steer.applied_at) }}</span>
            </div>
          </div>
        </div>
        <div v-else id="steer-history" class="steer-empty" />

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
      <div class="composer-box" :class="{ disabled: !canSteer || busy }">
        <el-input
          id="steer-text"
          v-model="steerText"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 5 }"
          :maxlength="8000"
          resize="none"
          :disabled="!canSteer || busy"
          placeholder="运行中随时追加或修正要求，例如：保留归档目录，报告新增依赖分析"
          @keydown="handleSteerKeydown"
        />
        <div class="composer-footer">
          <span id="steer-hint" class="composer-hint">
            {{
              canSteer
                ? "在下一次模型决策前生效 · Ctrl/⌘ + Enter 发送"
                : "当前任务已结束，可新建任务继续整理"
            }}
          </span>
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
  padding: 20px 28px 32px;
  scrollbar-width: thin;
  scrollbar-color: #c5d1dc transparent;
}

.timeline-inner {
  width: min(800px, 100%);
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.goal-summary-bar {
  padding: 11px 14px;
  border: 1px solid var(--agentos-line);
  border-radius: 10px;
  background: var(--agentos-surface-alt);
}

.goal-summary-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.status-note {
  font-size: 12.5px;
  color: var(--agentos-muted);
  line-height: 1.5;
}

.goal-toggle-btn {
  flex-shrink: 0;
  border: 0;
  padding: 2px 6px;
  background: transparent;
  color: var(--agentos-accent);
  font: inherit;
  font-size: 12px;
  font-weight: 550;
  cursor: pointer;
}

.goal-toggle-btn:hover {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.goal-full-text {
  margin: 10px 0 0;
  padding-top: 10px;
  border-top: 1px dashed var(--agentos-line);
  font-size: 13px;
  line-height: 1.65;
  color: var(--agentos-ink);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.messages-stream {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.stream-empty {
  padding: 20px 0;
  color: var(--agentos-subtle);
  font-size: 13.5px;
}

.msg-user {
  display: flex;
  justify-content: flex-end;
}

.user-bubble {
  max-width: min(82%, 640px);
  padding: 11px 16px;
  border-radius: 12px;
  background: var(--agentos-surface);
  color: var(--agentos-ink);
  font-size: 14.5px;
  line-height: 1.65;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.msg-agent {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.msg-agent-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--agentos-muted);
}

.msg-agent-prose {
  color: var(--agentos-ink);
  font-size: 14.5px;
  line-height: 1.75;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-width: 74ch;
}

.msg-tool {
  padding: 8px 12px;
  border: 1px solid var(--agentos-line);
  border-radius: 8px;
  background: var(--agentos-surface-alt);
  font-size: 12px;
}

.msg-tool summary {
  cursor: pointer;
  color: var(--agentos-muted);
  font-weight: 550;
}

.msg-tool pre {
  margin: 8px 0 0;
  max-height: 220px;
  overflow: auto;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font-family: "Cascadia Code", Consolas, monospace;
  font-size: 11.5px;
  color: #485b6d;
}

.steer-timeline {
  border-top: 1px solid var(--agentos-line);
  padding-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.steer-timeline-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--agentos-muted);
}

.steer-item {
  padding: 11px 14px;
  border: 1px solid #d5e2ec;
  border-radius: 10px;
  background: #f6f9fc;
}

.steer-item-text {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--agentos-ink);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.steer-item-meta {
  margin-top: 7px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 11.5px;
  color: var(--agentos-muted);
}

.steer-empty {
  display: none;
}

.composer-dock {
  flex: none;
  padding: 10px 28px 16px;
  border-top: 1px solid #edf1f5;
  background: var(--agentos-bg);
}

.composer-box {
  width: min(800px, 100%);
  margin: 0 auto;
  border: 1px solid var(--agentos-line-strong);
  border-radius: 12px;
  background: #ffffff;
  overflow: hidden;
  transition: border-color 0.15s ease;
}

.composer-box:focus-within {
  border-color: var(--agentos-accent);
}

.composer-box.disabled {
  background: #f8fafc;
}

.composer-box :deep(.el-textarea__inner) {
  border: 0 !important;
  box-shadow: none !important;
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
