<script setup lang="ts">
import { Plus } from "@element-plus/icons-vue";
import type { TaskSummary } from "@/types/api";
import { STATUS_NAMES, STATUS_TAG_TYPES, formatTime } from "@/utils/format";

defineProps<{
  tasks: TaskSummary[];
  selectedId: string | null;
  connected: boolean;
}>();

const emit = defineEmits<{
  create: [];
  select: [taskId: string];
}>();
</script>

<template>
  <aside class="task-sidebar" aria-label="任务导航">
    <div class="sidebar-heading">
      <h2>任务</h2>
      <el-button
        id="new-task"
        type="primary"
        size="small"
        :icon="Plus"
        @click="emit('create')"
      >
        新建任务
      </el-button>
    </div>

    <p class="sidebar-note">每个新任务使用独立的初始资料副本。</p>

    <nav id="task-list" class="task-list" aria-label="任务列表">
      <p v-if="!tasks.length" class="muted empty-hint">
        还没有任务，创建一个开始演示。
      </p>
      <button
        v-for="task in tasks"
        :key="task.id"
        type="button"
        class="task-item"
        :class="{ selected: task.id === selectedId }"
        :aria-current="task.id === selectedId ? 'true' : 'false'"
        @click="emit('select', task.id)"
      >
        <span class="task-item-title">{{ task.goal }}</span>
        <span class="task-item-meta">
          <el-tag
            size="small"
            effect="light"
            :type="STATUS_TAG_TYPES[task.status] ?? 'info'"
          >
            {{ STATUS_NAMES[task.status] ?? task.status }}
          </el-tag>
          <time>{{ formatTime(task.created_at, true) }}</time>
        </span>
      </button>
    </nav>

    <div class="sidebar-footer">
      <span class="connection-dot" :class="{ online: connected }" aria-hidden="true" />
      <span id="connection-label">{{ connected ? "服务已连接" : "连接中断" }}</span>
      <a href="/docs" target="_blank" rel="noopener">API 文档</a>
    </div>
  </aside>
</template>

<style scoped>
.task-sidebar {
  padding: 25px 17px 18px;
  border-right: 1px solid var(--agentos-line);
  display: flex;
  flex-direction: column;
  gap: 16px;
  background: #f7f9fc;
}

.sidebar-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.sidebar-heading h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 650;
}

.sidebar-note {
  margin: 0;
  font-size: 12px;
  color: var(--agentos-muted);
  padding: 0 4px;
}

.empty-hint {
  margin: 0;
  padding: 0 4px;
}

.task-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.task-item {
  width: 100%;
  padding: 13px 12px;
  text-align: left;
  border: 1px solid transparent;
  border-radius: 7px;
  background: transparent;
  color: inherit;
  cursor: pointer;
  font: inherit;
}

.task-item:hover {
  background: #eef3f9;
}

.task-item.selected {
  background: #e8effb;
  border-color: #cadbf4;
  box-shadow: inset 3px 0 var(--agentos-accent);
}

.task-item-title {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  font-weight: 550;
  font-size: 13px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.task-item-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 8px;
  gap: 5px;
  font-size: 11px;
  color: var(--agentos-muted);
}

.sidebar-footer {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: auto;
  padding: 25px 4px 0;
  font-size: 11px;
  color: var(--agentos-muted);
}

.sidebar-footer a {
  margin-left: auto;
  color: var(--agentos-accent);
  text-decoration: none;
}

.sidebar-footer a:hover {
  text-decoration: underline;
}

.connection-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #7b8b9d;
}

.connection-dot.online {
  background: #3e876b;
}

@media (max-width: 950px) {
  .task-sidebar {
    grid-row: 1 / 3;
  }
}

@media (max-width: 620px) {
  .task-sidebar {
    padding: 17px;
    border-right: 0;
    border-bottom: 1px solid var(--agentos-line);
    gap: 10px;
  }

  .sidebar-note,
  .sidebar-footer {
    display: none;
  }

  .task-list {
    flex-direction: row;
    overflow-x: auto;
    padding-bottom: 3px;
  }

  .task-item {
    min-width: 200px;
    width: 200px;
  }

  .task-item-title {
    -webkit-line-clamp: 1;
  }
}
</style>
