<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { Close, Fold, Plus, Search, TopRight } from "@element-plus/icons-vue";
import type { TaskSummary } from "@/types/api";
import { STATUS_NAMES, formatTime } from "@/utils/format";
import TaskStatusIcon from "./TaskStatusIcon.vue";

const props = defineProps<{
  tasks: TaskSummary[];
  selectedId: string | null;
  connected: boolean;
  interrupted: boolean;
  drawer: boolean;
}>();

defineEmits<{ create: []; select: [taskId: string]; close: [] }>();
const query = ref("");
const search = ref<HTMLInputElement>();

const matches = computed(() => {
  const term = query.value.trim().toLowerCase();
  if (!term) return props.tasks;
  return props.tasks.filter((task) =>
    [task.goal, task.model, STATUS_NAMES[task.status]].some((field) =>
      field?.toLowerCase().includes(term),
    ),
  );
});

function focusSearch() {
  search.value?.select();
}

function clearFilter() {
  query.value = "";
}

function resetSearch() {
  clearFilter();
  nextTick(focusSearch);
}

function escapeSearch(event: KeyboardEvent) {
  if (!query.value) {
    search.value?.blur();
    return;
  }
  event.stopPropagation();
  resetSearch();
}

defineExpose({ focusSearch, clearFilter });
</script>

<template>
  <div class="sidebar">
    <header>
      <img class="brand-mark" src="@/assets/agentos.svg" alt="" />
      <strong>AgentOS</strong>
      <button
        class="icon-btn"
        title="收起任务列表"
        aria-label="收起任务列表"
        @click="$emit('close')"
      >
        <Close v-if="drawer" /><Fold v-else />
      </button>
    </header>

    <button
      :id="drawer ? undefined : 'new-task'"
      class="btn"
      :class="{ primary: selectedId }"
      :aria-current="!selectedId ? 'page' : undefined"
      @click="$emit('create')"
    >
      <Plus />新建任务
    </button>

    <div class="search">
      <Search />
      <input
        ref="search"
        v-model="query"
        type="text"
        placeholder="搜索任务"
        aria-label="搜索任务、模型或状态"
        @keydown.esc="escapeSearch"
      />
      <button v-if="query" class="icon-btn" aria-label="清空搜索" @click.prevent="resetSearch">
        <Close />
      </button>
      <kbd v-else-if="!drawer">Ctrl K</kbd>
    </div>

    <div class="list-title">
      {{ query.trim() ? "搜索结果" : "历史任务" }} <span>{{ matches.length }}</span>
    </div>
    <nav id="task-list" aria-label="任务列表">
      <p v-if="!matches.length" class="empty">
        {{ query.trim() ? "没有匹配的任务" : "运行过的任务会出现在这里" }}
      </p>
      <button
        v-for="task in matches"
        :key="task.id"
        class="task-item"
        :aria-current="task.id === selectedId ? 'true' : undefined"
        :title="task.goal"
        @click="$emit('select', task.id)"
      >
        <TaskStatusIcon :status="task.status" />
        <span v-if="task.status === 'completed' && task.model" class="sr-only">已完成</span>
        <span class="subject">{{ task.goal }}</span>
        <span class="meta">
          <span :title="STATUS_NAMES[task.status]">
            {{ task.status === "completed" && task.model ? task.model : STATUS_NAMES[task.status] }}
          </span>
          <time :datetime="task.created_at">{{ formatTime(task.created_at, true) }}</time>
        </span>
      </button>
    </nav>

    <footer>
      <span id="connection-label">
        <i :class="{ connected, interrupted }" />
        {{ interrupted ? "正在重连" : connected ? "已连接" : "连接中" }}
      </span>
      <a href="/docs" target="_blank" rel="noopener">API 文档 <TopRight /></a>
    </footer>
  </div>
</template>

<style scoped>
.sidebar {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--rail);
  padding: 0 14px;
}
header,
.meta,
footer,
footer span,
footer a,
.search,
.list-title {
  display: flex;
  align-items: center;
}
header {
  gap: 10px;
  min-height: 72px;
  padding: 0 2px 0 6px;
}
.brand-mark {
  width: 29px;
  height: 29px;
}
strong {
  font-size: 20px;
  letter-spacing: -0.65px;
  font-weight: 700;
}
header button {
  margin-left: auto;
}
.sidebar > .btn {
  height: 39px;
  flex: none;
}
.search {
  gap: 8px;
  height: 36px;
  flex: none;
  margin-top: 12px;
  padding: 0 9px;
  color: var(--muted);
  border: 1px solid var(--line);
  background: white;
  border-radius: 8px;
}
.search:focus-within {
  border-color: var(--accent);
  box-shadow: var(--ring);
}
.search input {
  width: 0;
  flex: 1;
  padding: 0;
  border: none;
  outline: none;
  font-size: 13px;
}
.search button {
  width: 25px;
  height: 25px;
  margin-right: -5px;
}
kbd {
  font-size: 11px;
  color: var(--muted);
  font-family: inherit;
}
.list-title {
  font-size: 12px;
  font-weight: 550;
  color: var(--muted);
  padding: 26px 8px 9px;
  gap: 7px;
}
nav {
  flex: 1;
  overflow-y: auto;
  margin: 0 -8px;
  padding: 0 5px 12px;
}
.task-item {
  width: 100%;
  text-align: left;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 5px 9px;
  margin-bottom: 3px;
  padding: 11px 10px;
  border-radius: 9px;
}
.task-item:hover {
  background: var(--hover);
}
.task-item[aria-current] {
  background: var(--tint);
  color: var(--accent-dark);
}
.task-item[aria-current] .subject {
  font-weight: 600;
}
.status-icon {
  margin-top: 2px;
}
.subject {
  line-height: 21px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  overflow-wrap: anywhere;
}
.meta {
  grid-column: 2;
  justify-content: space-between;
  color: var(--muted);
  font-size: 12px;
}
.meta span {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.meta time {
  flex: none;
}
.meta {
  gap: 5px;
}
.sr-only {
  position: absolute;
  clip-path: inset(50%);
  width: 1px;
  height: 1px;
  overflow: hidden;
}
.empty {
  font-size: 13px;
  color: var(--muted);
  padding: 10px;
  text-align: center;
}
footer {
  flex: none;
  padding: 17px 6px;
  font-size: 12px;
  color: var(--muted);
  justify-content: space-between;
  border-top: 1px solid var(--line);
}
footer span,
footer a {
  gap: 7px;
}
footer svg {
  width: 13px;
  height: 13px;
}
footer i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--muted);
}
footer .connected {
  background: #239c72;
}
footer .interrupted {
  background: var(--amber);
}
</style>
