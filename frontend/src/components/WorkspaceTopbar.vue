<script setup lang="ts">
import { Expand, FolderOpened, Plus } from "@element-plus/icons-vue";
import type { TaskDetail } from "@/types/api";
import { STATUS_NAMES } from "@/utils/format";
import TaskStatusIcon from "./TaskStatusIcon.vue";

defineProps<{
  task: TaskDetail | null;
  showNavigation: boolean;
  showInspector: boolean;
  creating: boolean;
}>();

defineEmits<{
  navigate: [];
  create: [];
  inspect: [];
}>();
</script>

<template>
  <header class="topbar" :class="{ creating }">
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
      <span v-if="task.turn_no > 1" class="turn">第 {{ task.turn_no }} 轮</span>
      <span v-if="task.provider" id="task-model" :title="task.model ?? ''">
        {{ task.provider }} / {{ task.model }}
      </span>
    </template>
    <div class="actions">
      <button
        v-if="showNavigation && !creating"
        id="new-task"
        class="icon-btn"
        aria-label="新建会话"
        title="新建会话"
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
  padding: 0 22px;
  gap: 14px;
}
.topbar.creating {
  position: absolute;
  top: 0;
  left: 0;
  z-index: 1;
}
#task-status {
  gap: 7px;
  flex: none;
  font-weight: 500;
}
.turn {
  color: var(--muted);
  white-space: nowrap;
  font-size: 13px;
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
  border-color: transparent;
  box-shadow: none;
  font-weight: 500;
  font-size: 14px;
  min-height: 32px;
  padding: 0 11px;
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
