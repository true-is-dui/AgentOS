<script setup lang="ts">
import { computed } from "vue";
import { FolderOpened, VideoPause, VideoPlay } from "@element-plus/icons-vue";
import type { TaskDetail } from "@/types/api";
import { STATUS_NAMES, STATUS_TAG_TYPES, shortId } from "@/utils/format";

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
const reportCount = computed(
  () => props.task?.files.filter((f) => f.path.startsWith("reports/")).length ?? 0,
);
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
        <span
          v-if="task.checkpoint_id"
          class="checkpoint-chip mono"
          :title="`当前检查点：${task.checkpoint_id}`"
        >
          CP {{ shortId(task.checkpoint_id, 6) }}
        </span>
      </template>
      <span v-else class="topbar-title muted-title">运行操作台</span>
    </div>

    <div class="topbar-actions">
      <el-button
        v-if="canStop"
        id="stop-task"
        type="warning"
        plain
        size="default"
        :icon="VideoPause"
        :disabled="busy || task?.status === 'stopping'"
        @click="emit('stop')"
      >
        {{ task?.status === "stopping" ? "等待安全停止…" : "停止运行" }}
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
        <span>工作区</span>
        <span v-if="reportCount" class="report-badge tabular-nums">{{ reportCount }} 报告</span>
        <span v-else-if="fileCount" class="toggle-count tabular-nums">{{ fileCount }}</span>
      </el-button>
    </div>
  </header>
</template>

<style scoped>
.workspace-topbar {
  flex: none;
  height: 58px;
  padding: 0 24px;
  border-bottom: 1px solid var(--agentos-line);
  background: var(--agentos-bg);
  display: flex;
  align-items: center;
  gap: 14px;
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
  font-size: 14.5px;
  font-weight: 600;
  color: var(--agentos-ink);
}

.muted-title {
  color: var(--agentos-muted);
  font-weight: 500;
}

.checkpoint-chip {
  flex-shrink: 0;
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 5px;
  background: var(--agentos-surface);
  color: var(--agentos-muted);
  border: 1px solid var(--agentos-line);
}

.topbar-actions {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 8px;
}

.inspector-toggle {
  border-color: var(--agentos-line-strong);
  color: var(--agentos-ink-2);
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
  margin-left: 5px;
  font-size: 11.5px;
  color: var(--agentos-muted);
}

.report-badge {
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--agentos-accent);
  color: #ffffff;
  font-size: 11px;
  font-weight: 600;
}
@media (max-width: 600px) {
  .workspace-topbar { height: auto; min-height: 58px; padding: 10px 12px; flex-wrap: wrap; gap: 8px; }
  .topbar-title-group { flex-basis: 100%; }
  .checkpoint-chip { display: none; }
  .topbar-actions { flex-wrap: wrap; }
}
</style>
