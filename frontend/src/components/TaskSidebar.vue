<script setup lang="ts">
import { Plus } from "@element-plus/icons-vue";
import type { AppConfig, TaskStatus, TaskSummary } from "@/types/api";
import { STATUS_NAMES, formatTime } from "@/utils/format";

const props = defineProps<{
  tasks: TaskSummary[];
  selectedId: string | null;
  connected: boolean;
  config: AppConfig | null;
}>();

const emit = defineEmits<{
  create: [];
  select: [taskId: string];
}>();

function dotClass(status: TaskStatus): string {
  return `dot-${status}`;
}

function taskNumber(index: number): number {
  return props.tasks.length - index;
}
</script>

<template>
  <div class="sidebar-shell">
    <div class="sidebar-top">
      <a class="brand" href="/" aria-label="AgentOS 首页">
        <span class="brand-mark" aria-hidden="true">
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
            <rect x="2" y="2" width="5" height="5" rx="1.5" fill="currentColor" />
            <rect x="9" y="2" width="5" height="5" rx="1.5" fill="currentColor" opacity="0.45" />
            <rect x="2" y="9" width="5" height="5" rx="1.5" fill="currentColor" opacity="0.45" />
            <rect x="9" y="9" width="5" height="5" rx="1.5" fill="currentColor" />
          </svg>
        </span>
        <span class="brand-copy">
          <strong>AgentOS</strong>
          <small>可控运行台</small>
        </span>
      </a>

      <el-button
        id="new-task"
        type="primary"
        class="new-task-btn"
        :icon="Plus"
        @click="emit('create')"
      >
        新建任务
      </el-button>
    </div>

    <div class="section-heading">
      <span>运行记录</span>
      <span v-if="tasks.length" class="section-count tabular-nums">{{ tasks.length }}</span>
    </div>

    <nav id="task-list" class="task-list" aria-label="任务列表">
      <p v-if="!tasks.length" class="empty-hint">
        暂无任务记录，点击上方按钮或右侧示例即可开始。
      </p>

      <button
        v-for="(task, index) in tasks"
        :key="task.id"
        type="button"
        class="task-item"
        :class="{
          active: task.id === selectedId,
          attention: task.status === 'waiting',
        }"
        :aria-current="task.id === selectedId ? 'true' : 'false'"
        @click="emit('select', task.id)"
      >
        <span class="task-item-top">
          <span class="task-index tabular-nums">#{{ taskNumber(index) }}</span>
          <span class="task-status-pill" :class="`status-${task.status}`">
            <span class="status-dot" :class="dotClass(task.status)" aria-hidden="true" />
            <span>{{ STATUS_NAMES[task.status] ?? task.status }}</span>
          </span>
          <time class="task-time tabular-nums">{{ formatTime(task.created_at, true) }}</time>
        </span>
        <span class="task-item-title">{{ task.goal }}</span>
        <span v-if="task.metrics.model_calls > 0" class="task-item-foot tabular-nums">
          {{ task.metrics.model_calls }} 轮决策 ·
          {{ (task.metrics.input_tokens + task.metrics.output_tokens).toLocaleString("zh-CN") }} tok
        </span>
      </button>
    </nav>

    <footer class="sidebar-footer">
      <div class="footer-status">
        <span class="conn-dot" :class="{ online: connected }" aria-hidden="true" />
        <span id="connection-label">{{ connected ? "SSE 实时连接" : "正在重连…" }}</span>
        <a href="/docs" target="_blank" rel="noopener">API</a>
      </div>
      <div
        id="model-label"
        class="footer-model mono"
        :title="
          config?.configured
            ? `快捷任务默认模型：${config.model}`
            : '请配置默认供应商的 API 密钥后创建任务。'
        "
      >
        {{
          !config
            ? "读取配置中…"
            : config.configured
              ? "默认 " + config.model
              : "未配置模型密钥"
        }}
      </div>
    </footer>
  </div>
</template>

<style scoped>
.sidebar-shell {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--agentos-rail);
}

.sidebar-top {
  padding: 16px 14px 12px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 2px 4px;
  margin-bottom: 14px;
  color: var(--agentos-ink);
  text-decoration: none;
}

.brand-mark {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  background: var(--agentos-accent);
  color: #ffffff;
  flex-shrink: 0;
}

.brand-copy {
  display: flex;
  align-items: baseline;
  gap: 7px;
  min-width: 0;
}

.brand-copy strong {
  font-size: 15.5px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.brand-copy small {
  font-size: 11.5px;
  color: var(--agentos-muted);
}

.new-task-btn {
  width: 100%;
  height: 38px;
  font-weight: 600;
  border-radius: 8px;
}

.section-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6px 18px 8px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--agentos-muted);
}

.section-count {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 999px;
  background: #e9edf3;
  color: var(--agentos-muted);
}

.task-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 0 10px 12px;
  scrollbar-width: thin;
  scrollbar-color: #cfd6e0 transparent;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.empty-hint {
  margin: 12px 8px;
  font-size: 12.5px;
  color: var(--agentos-subtle);
  line-height: 1.65;
}

.task-item {
  width: 100%;
  padding: 10px 11px;
  text-align: left;
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  color: inherit;
  cursor: pointer;
  font: inherit;
  display: flex;
  flex-direction: column;
  gap: 5px;
  transition: background-color 0.14s ease, border-color 0.14s ease, box-shadow 0.14s ease;
}

.task-item:hover {
  background: #edf0f5;
}

.task-item.active {
  background: #ffffff;
  border-color: var(--agentos-line-strong);
  box-shadow: 0 1px 3px rgba(17, 24, 39, 0.05);
}

.task-item.attention:not(.active) {
  background: #fef9ee;
  border-color: #f3dba8;
}

.task-item-top {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
}

.task-index {
  color: var(--agentos-subtle);
  font-weight: 600;
}

.task-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-weight: 550;
  color: var(--agentos-muted);
}

.task-status-pill.status-running {
  color: var(--agentos-running);
}

.task-status-pill.status-waiting {
  color: var(--agentos-waiting);
}

.task-status-pill.status-completed {
  color: var(--agentos-success);
}

.task-status-pill.status-failed {
  color: var(--agentos-danger);
}

.task-time {
  margin-left: auto;
  color: var(--agentos-subtle);
}

.task-item-title {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  font-size: 13px;
  line-height: 1.45;
  color: var(--agentos-ink-2);
  overflow-wrap: anywhere;
}

.task-item.active .task-item-title {
  font-weight: 600;
  color: var(--agentos-ink);
}

.task-item-foot {
  font-size: 11px;
  color: var(--agentos-subtle);
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #94a3b8;
  flex-shrink: 0;
}

.dot-running {
  background: var(--agentos-running);
  animation: pulse-dot 1.6s ease-in-out infinite;
}

.dot-stopping,
.dot-waiting {
  background: #d97706;
}

.dot-completed {
  background: var(--agentos-success);
}

.dot-failed {
  background: var(--agentos-danger);
}

@keyframes pulse-dot {
  0%,
  100% {
    opacity: 1;
    box-shadow: 0 0 0 0 rgba(37, 99, 235, 0.35);
  }
  50% {
    opacity: 0.7;
    box-shadow: 0 0 0 4px rgba(37, 99, 235, 0);
  }
}

.sidebar-footer {
  padding: 12px 16px 14px;
  border-top: 1px solid var(--agentos-line);
  font-size: 11.5px;
  color: var(--agentos-muted);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.footer-status {
  display: flex;
  align-items: center;
  gap: 6px;
}

.footer-status a {
  margin-left: auto;
  color: var(--agentos-accent);
  text-decoration: none;
  font-weight: 550;
}

.footer-status a:hover {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.conn-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #d97706;
}

.conn-dot.online {
  background: var(--agentos-success);
}

.footer-model {
  font-size: 11px;
  color: var(--agentos-subtle);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
@media (max-width: 900px) {
  .sidebar-top { display: flex; align-items: center; gap: 12px; padding: 8px 12px; }
  .brand { margin: 0; }
  .brand-copy small, .section-heading, .sidebar-footer { display: none; }
  .new-task-btn { width: auto; margin-left: auto; }
  .task-list { display: flex; flex-direction: row; gap: 8px; overflow-x: auto; padding: 4px 12px; }
  .task-item { flex: 0 0 200px; width: 200px; margin: 0; }
}
</style>
