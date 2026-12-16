<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { ElDialog } from "element-plus";
import { Close, Delete, Fold, EditPen, Search } from "@element-plus/icons-vue";
import type { TaskSummary } from "@/types/api";
import { STATUS_NAMES, formatTime } from "@/utils/format";
import TaskStatusIcon from "./TaskStatusIcon.vue";

const props = defineProps<{
  tasks: TaskSummary[];
  selectedId: string | null;
  drawer: boolean;
  collapsed?: boolean;
  busy: boolean;
  onDelete: (task: TaskSummary) => Promise<boolean>;
}>();

defineEmits<{ create: []; select: [taskId: string]; close: [] }>();
const searching = ref(false);
const target = ref<TaskSummary>();
const failure = ref("");

async function confirmDelete() {
  if (!target.value || props.busy) return;
  try {
    if (await props.onDelete(target.value)) target.value = undefined;
  } catch (error) {
    failure.value = error instanceof Error ? error.message : "删除失败，请重试";
  }
}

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
  const recent = [...matches.value].sort((a, b) => b.updated_at.localeCompare(a.updated_at));
  for (const task of recent) {
    const created = new Date(task.updated_at);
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

defineExpose({ focusSearch, clearFilter });
</script>

<template>
  <div class="sidebar">
    <header>
      <div v-if="searching" class="search">
        <Search />
        <input
          ref="search"
          v-model="query"
          type="text"
          placeholder="搜索会话"
          aria-label="搜索任务、模型或状态"
          @keydown.esc.stop="clearFilter"
        />
        <button class="icon-btn" aria-label="关闭搜索" @click="clearFilter">
          <Close />
        </button>
      </div>
      <template v-else>
        <img class="brand-mark" src="@/assets/agentos.svg" alt="" />
        <strong>AgentOS</strong>
        <button
          class="icon-btn"
          title="搜索会话 (Ctrl K)"
          aria-label="搜索会话"
          @click="focusSearch"
        >
          <Search />
        </button>
        <button
          class="icon-btn"
          title="收起任务列表"
          aria-label="收起任务列表"
          @click="$emit('close')"
        >
          <Close v-if="drawer" /><Fold v-else />
        </button>
      </template>
    </header>

    <button
      :id="drawer || collapsed ? undefined : 'new-task'"
      class="action"
      :aria-current="!selectedId ? 'page' : undefined"
      @click="$emit('create')"
    >
      <EditPen />新建会话
    </button>

    <nav id="task-list" aria-label="任务列表">
      <p v-if="!matches.length" class="empty">
        {{ query.trim() ? "没有匹配的任务" : "运行过的任务会出现在这里" }}
      </p>
      <section v-for="group in groups" :key="group.date">
        <h2 class="list-title">{{ group.date }}</h2>
        <div v-for="task in group.tasks" :key="task.id" class="row">
          <button
            class="task-item"
            :aria-current="task.id === selectedId ? 'true' : undefined"
            :title="
              [
                task.goal,
                STATUS_NAMES[task.status],
                task.model,
                formatTime(task.updated_at, true),
              ].join(' · ')
            "
            @click="$emit('select', task.id)"
          >
            <TaskStatusIcon v-if="task.status !== 'completed'" :status="task.status" />
            <span class="sr-only">{{ STATUS_NAMES[task.status] }}</span>
            <span class="subject">{{ task.goal }}</span>
            <time :datetime="task.updated_at">{{ time.format(new Date(task.updated_at)) }}</time>
          </button>
          <button
            class="icon-btn remove"
            aria-label="删除会话"
            :disabled="busy || task.status === 'running' || task.status === 'stopping'"
            :title="
              task.status === 'running' || task.status === 'stopping' ? '请先停止运行' : '删除会话'
            "
            @click="
              failure = '';
              target = task;
            "
          >
            <Delete />
          </button>
        </div>
      </section>
    </nav>
    <ElDialog
      append-to-body
      :model-value="!!target"
      title="删除会话？"
      width="410px"
      :close-on-click-modal="false"
      :close-on-press-escape="!busy"
      :show-close="!busy"
      @update:model-value="target = undefined"
    >
      <p class="delete-goal">{{ target?.goal }}</p>
      <p>此会话的全部消息、运行记录和工作区文件将永久删除。</p>
      <p v-if="failure" class="failure" role="alert">{{ failure }}</p>
      <template #footer>
        <button class="btn" :disabled="busy" @click="target = undefined">
          {{ failure ? "关闭" : "取消" }}
        </button>
        <button
          v-if="tasks.some((item) => item.id === target?.id)"
          class="btn confirm"
          :disabled="busy"
          @click="confirmDelete"
        >
          删除
        </button>
      </template>
    </ElDialog>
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
.task-item {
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
  margin-right: auto;
}
time {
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
.row:hover .task-item {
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
time {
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
.row {
  position: relative;
}
.remove {
  position: absolute;
  right: 5px;
  top: 3px;
}
.remove:enabled:hover {
  background: #fee9e8;
  color: var(--danger);
}
.row time {
  visibility: hidden;
}
@media (hover: hover) {
  .row:not(:hover, :focus-within) .remove {
    opacity: 0;
  }
  .row:not(:hover, :focus-within) time {
    visibility: visible;
  }
}
.delete-goal {
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
  overflow-wrap: anywhere;
  margin-bottom: 12px;
  font-weight: 600;
}
.failure {
  color: var(--danger);
  margin-top: 12px;
}
.btn.confirm {
  background: var(--danger);
  color: white;
  border: 0;
  margin-left: 9px;
}
.btn.confirm:enabled:hover {
  background: #a52525;
}
</style>
