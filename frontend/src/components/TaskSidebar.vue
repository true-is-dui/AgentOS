<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { Close, Fold, EditPen, Search, TopRight } from "@element-plus/icons-vue";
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
const searching = ref(false);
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

const day = new Intl.DateTimeFormat("zh-CN", { month: "long", day: "numeric" });
const time = new Intl.DateTimeFormat("zh-CN", {
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});
const groups = computed(() => {
  const today = new Date();
  const groups: { date: string; tasks: TaskSummary[] }[] = [];
  for (const task of matches.value) {
    const created = new Date(task.created_at);
    const date =
      created.toDateString() === today.toDateString()
        ? "今天"
        : created.getFullYear() === today.getFullYear()
          ? day.format(created)
          : created.toLocaleDateString("zh-CN");
    const last = groups.at(-1);
    if (last?.date === date) last.tasks.push(task);
    else groups.push({ date, tasks: [task] });
  }
  return groups;
});

function focusSearch() {
  searching.value = true;
  nextTick(() => search.value?.select());
}

function clearFilter() {
  query.value = "";
  searching.value = false;
}

function resetSearch() {
  query.value = "";
  focusSearch();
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
      class="action"
      :aria-current="!selectedId ? 'page' : undefined"
      @click="$emit('create')"
    >
      <EditPen />新建任务
    </button>

    <button v-if="!searching" class="action" @click="focusSearch">
      <Search />搜索任务<kbd v-if="!drawer">Ctrl K</kbd>
    </button>
    <div v-else class="search">
      <Search />
      <input
        ref="search"
        v-model="query"
        type="text"
        placeholder="搜索任务"
        aria-label="搜索任务、模型或状态"
        @blur="!query && (searching = false)"
        @keydown.esc="escapeSearch"
      />
      <button v-if="query" class="icon-btn" aria-label="清空搜索" @click.prevent="resetSearch">
        <Close />
      </button>
    </div>

    <nav id="task-list" aria-label="任务列表">
      <p v-if="!matches.length" class="empty">
        {{ query.trim() ? "没有匹配的任务" : "运行过的任务会出现在这里" }}
      </p>
      <section v-for="group in groups" :key="group.date">
        <h2 class="list-title">{{ group.date }}</h2>
        <button
          v-for="task in group.tasks"
          :key="task.id"
          class="task-item"
          :aria-current="task.id === selectedId ? 'true' : undefined"
          :title="
            [
              task.goal,
              STATUS_NAMES[task.status],
              task.model,
              formatTime(task.created_at, true),
            ].join(' · ')
          "
          @click="$emit('select', task.id)"
        >
          <TaskStatusIcon v-if="task.status !== 'completed'" :status="task.status" />
          <span class="sr-only">{{ STATUS_NAMES[task.status] }}</span>
          <span class="subject">{{ task.goal }}</span>
          <time :datetime="task.created_at">{{ time.format(new Date(task.created_at)) }}</time>
        </button>
      </section>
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
  padding: 0 11px;
}
header,
.action,
.search,
.task-item,
footer,
footer span,
footer a {
  display: flex;
  align-items: center;
  gap: 9px;
}
header {
  min-height: var(--bar);
  padding-inline: 9px 2px;
  margin-bottom: 8px;
}
.brand-mark {
  width: 23px;
  filter: grayscale(1);
}
strong {
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.025em;
}
header button,
time,
kbd {
  margin-left: auto;
}
.action,
.search,
.task-item {
  padding-inline: 11px;
  border-radius: 9px;
  width: 100%;
  min-height: 38px;
}
.action,
.search {
  gap: 11px;
  margin-bottom: 2px;
}
.action svg,
.search > svg {
  width: 18px;
  height: 18px;
}
.action:hover,
.task-item:hover {
  background: var(--hover);
}
[aria-current] {
  background: #e8e8e8;
}
.search {
  background: white;
  box-shadow: inset 0 0 0 1px #ccc;
}
.search input {
  outline: 0;
  flex: 1;
  min-width: 0;
  border: none;
  background: none;
}
.list-title {
  color: var(--muted);
  padding: 14px 11px 6px;
  font-size: 12px;
  font-weight: 500;
}
nav {
  margin-top: 9px;
  overflow-y: auto;
  flex: 1;
  padding-bottom: 12px;
}
.task-item {
  gap: 7px;
  margin-bottom: 1px;
}
.subject {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
time,
kbd {
  font: inherit;
  font-size: 12px;
  color: var(--muted);
  flex: none;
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
