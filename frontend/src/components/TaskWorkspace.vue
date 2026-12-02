<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { VideoPause, VideoPlay } from "@element-plus/icons-vue";
import QuestionPanel from "@/components/QuestionPanel.vue";
import type { TaskDetail } from "@/types/api";
import {
  ROLE_NAMES,
  STATUS_DESCRIPTIONS,
  STATUS_NAMES,
  STATUS_TAG_TYPES,
  formatMessageContent,
  formatTime,
} from "@/utils/format";

const props = defineProps<{
  task: TaskDetail;
  busy: boolean;
}>();

const emit = defineEmits<{
  stop: [];
  continue: [];
  steer: [text: string];
  answer: [payload: { interruptId: string; answer: string }];
  validationError: [message: string];
}>();

const steerText = ref("");
const goalExpanded = ref<string[]>(["goal"]);

watch(
  () => props.task.id,
  () => {
    steerText.value = "";
  },
);

const canStop = computed(() => ["running", "stopping"].includes(props.task.status));
const canContinue = computed(() => ["stopped", "failed"].includes(props.task.status));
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
  <section id="task-view" class="task-view">
    <div class="task-heading">
      <div>
        <div class="task-heading-line">
          <h1>任务工作区</h1>
          <el-tag
            id="task-status"
            size="small"
            effect="light"
            :type="STATUS_TAG_TYPES[task.status] ?? 'info'"
          >
            {{ STATUS_NAMES[task.status] ?? task.status }}
          </el-tag>
        </div>
        <p id="task-created" class="muted">
          创建于 {{ formatTime(task.created_at, true) }}
        </p>
      </div>

      <div class="run-actions">
        <el-button
          v-if="canStop"
          id="stop-task"
          :icon="VideoPause"
          :disabled="busy || task.status === 'stopping'"
          @click="emit('stop')"
        >
          {{ task.status === "stopping" ? "等待安全停止" : "停止运行" }}
        </el-button>
        <el-button
          v-if="canContinue"
          id="continue-task"
          type="primary"
          :icon="VideoPlay"
          :disabled="busy"
          @click="emit('continue')"
        >
          {{ task.status === "failed" ? "重试继续" : "继续运行" }}
        </el-button>
      </div>
    </div>

    <p id="status-description" class="status-description" role="status">
      {{ STATUS_DESCRIPTIONS[task.status] ?? "" }}
    </p>

    <el-collapse v-model="goalExpanded" class="goal-panel">
      <el-collapse-item title="任务要求" name="goal">
        <p id="task-goal" class="goal-text">{{ task.goal }}</p>
      </el-collapse-item>
    </el-collapse>

    <el-alert
      v-if="task.error"
      id="task-error"
      class="task-error"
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

    <section class="conversation-section" aria-labelledby="conversation-title">
      <div class="section-title">
        <h2 id="conversation-title">任务对话</h2>
        <span id="message-count" class="muted">
          {{ formattedMessages.length ? `${formattedMessages.length} 条` : "" }}
        </span>
      </div>

      <div id="messages" class="messages">
        <p v-if="!formattedMessages.length" class="message-empty">
          任务开始后，Agent 的回复会显示在这里。
        </p>
        <template v-for="message in formattedMessages" :key="message.id">
          <details v-if="message.role === 'tool'" class="message tool">
            <summary class="message-role">{{ ROLE_NAMES[message.role] ?? message.role }}</summary>
            <div class="message-content">{{ message.content }}</div>
          </details>
          <article v-else class="message" :class="message.role">
            <div class="message-role">{{ ROLE_NAMES[message.role] ?? message.role }}</div>
            <div class="message-content">{{ message.content }}</div>
          </article>
        </template>
      </div>
    </section>

    <section class="steer-section" aria-labelledby="steer-title">
      <div class="section-title">
        <h2 id="steer-title">追加要求</h2>
        <span class="muted">在下一次模型决策前生效</span>
      </div>

      <div id="steer-history" class="steer-history">
        <article v-for="steer in task.steers" :key="steer.id" class="steer-entry">
          <p>{{ steer.text }}</p>
          <div class="steer-meta">
            <el-tag
              size="small"
              effect="light"
              :type="steer.applied_at ? 'success' : 'warning'"
            >
              {{ steer.applied_at ? "已生效" : "已接收，等待生效" }}
            </el-tag>
            <span>接收 {{ formatTime(steer.received_at) }}</span>
            <span v-if="steer.applied_at">生效 {{ formatTime(steer.applied_at) }}</span>
          </div>
        </article>
      </div>

      <el-form @submit.prevent="submitSteer">
        <el-input
          id="steer-text"
          v-model="steerText"
          type="textarea"
          :rows="2"
          :maxlength="8000"
          :disabled="!canSteer || busy"
          placeholder="例如：保留归档目录，报告新增依赖分析。"
          @keydown="handleSteerKeydown"
        />
        <div class="form-footer">
          <span id="steer-hint" class="muted">
            {{
              canSteer
                ? "已开始的操作会先完成。"
                : "当前任务已结束，可新建任务继续整理。"
            }}
          </span>
          <el-button
            id="steer-submit"
            type="primary"
            :disabled="!canSteer || busy || !steerText.trim()"
            @click="submitSteer"
          >
            发送要求
          </el-button>
        </div>
      </el-form>
    </section>
  </section>
</template>

<style scoped>
.task-heading {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
}

.task-heading-line {
  display: flex;
  align-items: center;
  gap: 13px;
  flex-wrap: wrap;
}

.task-heading h1 {
  margin: 0;
  font-size: 23px;
  font-weight: 650;
  line-height: 1.4;
}

.task-heading .muted {
  margin: 6px 0 0;
}

.run-actions {
  display: flex;
  gap: 10px;
}

.status-description {
  margin: 19px 0 22px;
  padding-left: 12px;
  border-left: 3px solid #cbdaf1;
  color: #5d6f86;
  font-size: 12px;
  line-height: 1.8;
}

.goal-panel {
  margin-bottom: 28px;
  border: 0;
  border-radius: 7px;
  background: #f6f8fb;
  padding: 4px 17px;
}

:deep(.el-collapse-item__header) {
  background: transparent;
  border-bottom: 0;
  font-size: 12px;
  font-weight: 650;
  color: #546a84;
  height: 40px;
}

:deep(.el-collapse-item__wrap) {
  background: transparent;
  border-bottom: 0;
}

:deep(.el-collapse-item__content) {
  padding-bottom: 12px;
}

.goal-text {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font-size: 13px;
}

.task-error {
  margin-bottom: 24px;
}

.section-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 15px;
}

.section-title h2 {
  margin: 0;
  font-size: 14px;
  font-weight: 650;
}

.conversation-section {
  margin-bottom: 27px;
}

.messages {
  display: flex;
  flex-direction: column;
  gap: 19px;
}

.message {
  padding: 0 0 0 15px;
  border-left: 2px solid #dee6f0;
}

.message.assistant,
.message.ai {
  border-left-color: #7ca3dc;
}

.message-role {
  color: #647891;
  font-size: 11px;
  font-weight: 650;
  margin-bottom: 6px;
}

.message-content {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  line-height: 1.85;
  font-size: 13px;
}

.message.tool {
  padding: 9px 12px;
  background: #f7f9fc;
  border-radius: 4px;
  font-size: 12px;
}

.message.tool .message-content {
  max-height: 240px;
  overflow: auto;
  font-size: 12px;
}

.message-empty {
  margin: 0;
  padding: 18px 0;
  color: var(--agentos-muted);
  font-size: 13px;
}

.steer-section {
  border-top: 1px solid var(--agentos-line);
  padding-top: 23px;
}

.steer-section .section-title {
  flex-wrap: wrap;
  gap: 4px;
}

.steer-history {
  margin-bottom: 12px;
}

.steer-history:empty {
  display: none;
}

.steer-entry {
  padding: 11px 13px;
  margin-bottom: 10px;
  background: #f1f5fc;
  border-radius: 5px;
}

.steer-entry p {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font-size: 13px;
}

.steer-meta {
  margin-top: 6px;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
  font-size: 11px;
  color: var(--agentos-muted);
}

.form-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-top: 10px;
}

@media (max-width: 620px) {
  .task-heading {
    flex-wrap: wrap;
  }

  .task-heading-line {
    gap: 10px;
  }

  .task-heading h1 {
    font-size: 21px;
  }

  .status-description {
    margin-top: 16px;
  }

  .form-footer {
    align-items: flex-start;
  }

  .form-footer .muted {
    max-width: 55%;
  }
}
</style>
