<script setup lang="ts">
import { computed } from "vue";
import {
  FolderOpened,
  VideoPause,
  VideoPlay,
} from "@element-plus/icons-vue";
import type { TaskDetail } from "@/types/api";
import { STATUS_NAMES, STATUS_TAG_TYPES, formatTime } from "@/utils/format";

const props = defineProps<{
  task: TaskDetail | null;
  busy: boolean;
  inspectorOpen: boolean;
}>();

const emit = defineEmits<{
  toggleInspector: [];
  stop: [];
  continue: [];
}>();

const canStop = computed(
  () => props.task !== null && ["running", "stopping"].includes(props.task.status),
);

const canContinue = computed(
  () => props.task !== null && ["stopped", "failed"].includes(props.task.status),
);

const fileCount = computed(() => props.task?.files.length ?? 0);
</script>

<template>
  <header class="workspace-topbar">
    <div class="topbar-title-group">
      <template v-if="task">
        <span class="topbar-title" :title="task.goal">{{ task.goal }}</span>
        <el-tag
          id="task-status"
          size="small"
          effect="light"
          disable-transitions
          :type="STATUS_TAG_TYPES[task.status] ?? 'info'"
        >
          {{ STATUS_NAMES[task.status] ?? task.status }}
        </el-tag>
        <span id="task-created" class="topbar-time tabular-nums">
          {{ formatTime(task.created_at, true) }}
        </span>
      </template>
      <span v-else class="topbar-title muted-title">运行操作台</span>
    </div>

    <div class="topbar-actions">
      <el-button
        v-if="canStop"
        id="stop-task"
        size="default"
        :icon="VideoPause"
        :disabled="busy || task?.status === 'stopping'"
        @click="emit('stop')"
      >
        {{ task?.status === "stopping" ? "等待安全停止" : "停止运行" }}
      </el-button>
      <el-button
        v-if="canContinue"
        id="continue-task"
        type="primary"
        size="default"
        :icon="VideoPlay"
        :disabled="busy"
        @click="emit('continue')"
      >
        {{ task?.status === "failed" ? "重试继续" : "继续运行" }}
      </el-button>

      <el-button
        v-if="task"
        class="inspector-toggle"
        :class="{ active: inspectorOpen }"
        :icon="FolderOpened"
        :aria-expanded="inspectorOpen"
        @click="emit('toggleInspector')"
      >
        工作区<span v-if="fileCount" class="toggle-count tabular-nums">({{ fileCount }})</span>
      </el-button>
    </div>
  </header>
</template>

<style scoped>
.workspace-topbar {
  flex: none;
  height: 60px;
  padding: 0 24px;
  border-bottom: 1px solid var(--agentos-line);
  background: var(--agentos-bg);
  display: flex;
  align-items: center;
  gap: 12px;
}

.topbar-title-group {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 10px;
}

.topbar-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 15px;
  font-weight: 600;
  color: var(--agentos-ink);
}

.muted-title {
  color: var(--agentos-muted);
  font-weight: 500;
}

.topbar-time {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--agentos-subtle);
}

.topbar-actions {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 8px;
}

.inspector-toggle {
  border-color: var(--agentos-line-strong);
  color: var(--agentos-accent);
  background: #ffffff;
  font-weight: 550;
}

.inspector-toggle:hover,
.inspector-toggle.active {
  border-color: var(--agentos-accent);
  background: var(--agentos-accent-soft);
  color: var(--agentos-accent);
}

.toggle-count {
  margin-left: 3px;
  font-size: 12px;
  color: var(--agentos-muted);
}
</style>
