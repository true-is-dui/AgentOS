<script setup lang="ts">
import { Plus } from "@element-plus/icons-vue";
import type { AppConfig, TaskStatus, TaskSummary } from "@/types/api";
import { STATUS_NAMES, formatTime } from "@/utils/format";

defineProps<{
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
</script>

<template>
  <div class="sidebar-shell">
    <a class="brand" href="/" aria-label="AgentOS 首页">
      <span class="brand-mark" aria-hidden="true">A</span>
      <span class="brand-copy">
        <strong>AgentOS</strong>
        <small>可控运行台</small>
      </span>
    </a>

    <el-button
      id="new-task"
      class="new-task-btn"
      :icon="Plus"
      @click="emit('create')"
    >
      新建任务
    </el-button>

    <div class="section-heading">
      <span>任务列表</span>
      <span v-if="tasks.length" class="section-count tabular-nums">{{ tasks.length }}</span>
    </div>

    <nav id="task-list" class="task-list" aria-label="任务列表">
      <p v-if="!tasks.length" class="empty-hint">
        还没有任务记录，点击上方按钮或右侧示例即可开始。
      </p>

      <button
        v-for="task in tasks"
        :key="task.id"
        type="button"
        class="task-item"
        :class="{ active: task.id === selectedId }"
        :aria-current="task.id === selectedId ? 'true' : 'false'"
        @click="emit('select', task.id)"
      >
        <span class="task-item-title">{{ task.goal }}</span>
        <span class="task-item-meta">
          <span class="task-status-inline">
            <span class="status-dot" :class="dotClass(task.status)" aria-hidden="true" />
            <span>{{ STATUS_NAMES[task.status] ?? task.status }}</span>
          </span>
          <time class="tabular-nums">{{ formatTime(task.created_at, true) }}</time>
        </span>
      </button>
    </nav>

    <footer class="sidebar-footer">
      <div class="footer-status">
        <span class="conn-dot" :class="{ online: connected }" aria-hidden="true" />
        <span id="connection-label">{{ connected ? "服务已连接" : "连接中断" }}</span>
        <a href="/docs" target="_blank" rel="noopener">API 文档</a>
      </div>
      <div
        id="model-label"
        class="footer-model"
        :title="
          config?.configured
            ? `当前模型：${config.model}`
            : '请配置服务端 DeepSeek API 密钥后创建任务。'
        "
      >
        {{
          !config
            ? "正在读取模型配置…"
            : config.configured
              ? `模型：${config.model}`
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
  padding: 18px 14px 14px;
  background: var(--agentos-surface);
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 2px 6px;
  margin-bottom: 18px;
  color: var(--agentos-ink);
  text-decoration: none;
}

.brand-mark {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  background: #dcebf3;
  color: var(--agentos-accent);
  font-size: 15px;
  font-weight: 700;
  flex-shrink: 0;
}

.brand-copy {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.brand-copy strong {
  font-size: 16px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.brand-copy small {
  font-size: 11.5px;
  color: var(--agentos-muted);
}

.new-task-btn {
  width: 100%;
  height: 40px;
  justify-content: flex-start;
  padding: 0 14px;
  border-color: var(--agentos-line-strong);
  color: var(--agentos-accent);
  font-weight: 600;
  background: #ffffff;
}

.new-task-btn:hover {
  border-color: var(--agentos-accent);
  background: var(--agentos-accent-soft);
  color: var(--agentos-accent);
}

.section-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 20px 6px 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--agentos-muted);
}

.section-count {
  font-size: 11px;
  color: var(--agentos-subtle);
}

.task-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: #c5d1dc transparent;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.empty-hint {
  margin: 8px 6px;
  font-size: 12.5px;
  color: var(--agentos-subtle);
  line-height: 1.6;
}

.task-item {
  width: 100%;
  padding: 9px 10px;
  text-align: left;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: inherit;
  cursor: pointer;
  font: inherit;
  transition: background-color 0.14s ease;
}

.task-item:hover {
  background: #e9eff4;
}

.task-item.active {
  background: #dfeaf2;
}

.task-item-title {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  font-size: 13px;
  line-height: 1.45;
  color: var(--agentos-ink);
  overflow-wrap: anywhere;
}

.task-item.active .task-item-title {
  font-weight: 600;
  color: #143c54;
}

.task-item-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
  margin-top: 5px;
  font-size: 11px;
  color: var(--agentos-muted);
}

.task-status-inline {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #8a99a8;
  flex-shrink: 0;
}

.dot-running {
  background: #1c6da1;
}

.dot-stopping,
.dot-waiting {
  background: #c5821c;
}

.dot-completed {
  background: #2f7d5d;
}

.dot-failed {
  background: #b94a48;
}

.sidebar-footer {
  margin-top: 12px;
  padding: 12px 6px 0;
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
}

.footer-status a:hover {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.conn-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #9aa8b6;
}

.conn-dot.online {
  background: #2f7d5d;
}

.footer-model {
  color: var(--agentos-subtle);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
