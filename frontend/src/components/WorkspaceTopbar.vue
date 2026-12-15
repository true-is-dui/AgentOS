<script setup lang="ts">
import { Expand, FolderOpened, Plus, VideoPlay } from "@element-plus/icons-vue";
import type { TaskDetail } from "@/types/api";
import { STATUS_NAMES } from "@/utils/format";
import TaskStatusIcon from "./TaskStatusIcon.vue";

defineProps<{
  task: TaskDetail | null;
  busy: boolean;
  showNavigation: boolean;
  showInspector: boolean;
  creating: boolean;
}>();

defineEmits<{
  navigate: [];
  create: [];
  inspect: [];
  stop: [];
  continue: [];
}>();
</script>

<template>
  <header class="topbar">
    <button
      v-if="showNavigation"
      class="icon-btn"
      title="任务列表"
      aria-label="任务列表"
      @click="$emit('navigate')"
    >
      <Expand />
    </button>
    <template v-if="task">
      <span id="task-status" role="status">
        <TaskStatusIcon :status="task.status" />
        {{ STATUS_NAMES[task.status] }}
      </span>
      <span v-if="task.provider" id="task-model" :title="task.model ?? ''">
        {{ task.provider }} / {{ task.model }}
      </span>
    </template>
    <strong v-else-if="showNavigation">AgentOS</strong>
    <div class="actions">
      <button
        v-if="task && ['running', 'stopping'].includes(task.status)"
        id="stop-task"
        class="btn"
        :disabled="busy || task.status === 'stopping'"
        @click="$emit('stop')"
      >
        <i />停止运行
      </button>
      <button
        v-if="task && ['stopped', 'failed'].includes(task.status)"
        id="continue-task"
        class="btn primary"
        :disabled="busy"
        @click="$emit('continue')"
      >
        <VideoPlay />{{ task.status === "failed" ? "重试" : "继续运行" }}
      </button>
      <button
        v-if="showNavigation && !creating"
        id="new-task"
        class="icon-btn"
        aria-label="新建任务"
        title="新建任务"
        @click="$emit('create')"
      >
        <Plus />
      </button>
      <button
        v-if="task && showInspector"
        class="btn panel"
        title="工作区文件和运行记录"
        aria-label="打开工作区面板"
        @click="$emit('inspect')"
      >
        <FolderOpened /><span>工作区</span>
      </button>
    </div>
  </header>
</template>

<style scoped>
.topbar,
#task-status,
.actions {
  display: flex;
  align-items: center;
}
.topbar {
  min-height: var(--bar);
  border-bottom: 1px solid var(--line);
  padding: 0 22px;
  gap: 14px;
}
#task-status {
  gap: 7px;
  flex: none;
  font-weight: 600;
}
#task-model {
  font-size: 13px;
  border-left: 1px solid var(--line);
  padding-left: 14px;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.actions {
  margin-left: auto;
  gap: 8px;
  flex: none;
}
.btn {
  font-size: 13px;
  min-height: 32px;
  padding: 0 11px;
}
#stop-task i {
  width: 10px;
  height: 10px;
  background: var(--danger);
  border-radius: 2px;
}
@media (max-width: 620px) {
  .topbar {
    padding: 0 10px;
    gap: 6px;
  }
  .actions {
    gap: 2px;
  }
  .panel span,
  #task-model {
    display: none;
  }
  .panel {
    padding: 0 8px;
    border: 0;
    box-shadow: none;
  }
  .panel svg {
    width: 20px;
    height: 20px;
  }
  #task-status {
    gap: 5px;
    font-size: 13px;
  }
  .btn {
    padding: 0 8px;
    gap: 5px;
  }
}
</style>
