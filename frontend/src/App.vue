<script setup lang="ts">
import { ref } from "vue";
import CreateTaskDialog from "@/components/CreateTaskDialog.vue";
import EmptyWorkspace from "@/components/EmptyWorkspace.vue";
import FilePreviewDialog from "@/components/FilePreviewDialog.vue";
import TaskInspector from "@/components/TaskInspector.vue";
import TaskSidebar from "@/components/TaskSidebar.vue";
import TaskWorkspace from "@/components/TaskWorkspace.vue";
import WorkspaceTopbar from "@/components/WorkspaceTopbar.vue";
import { useAgentOs } from "@/composables/useAgentOs";
import type { WorkspaceFile } from "@/types/api";

const {
  config,
  tasks,
  selectedId,
  currentTask,
  connected,
  busy,
  errorMessage,
  clearError,
  selectTask,
  createTask,
  stopCurrentTask,
  continueCurrentTask,
  submitSteer,
  submitAnswer,
} = useAgentOs();

const createDialogVisible = ref(false);
const createError = ref<string | null>(null);
const previewVisible = ref(false);
const previewFile = ref<WorkspaceFile | null>(null);
const inspectorOpen = ref(true);

function openCreateDialog() {
  createError.value = null;
  clearError();
  createDialogVisible.value = true;
}

async function handleCreateSubmit(goal: string) {
  createError.value = null;
  const created = await createTask(goal);
  if (created) {
    createDialogVisible.value = false;
  } else {
    createError.value = errorMessage.value;
    clearError();
  }
}

async function handleQuickRun(goal: string) {
  await createTask(goal);
}

function openFilePreview(file: WorkspaceFile) {
  previewFile.value = file;
  previewVisible.value = true;
}

function handleValidationError(message: string) {
  errorMessage.value = message;
}
</script>

<template>
  <div class="app-shell">
    <aside class="desktop-sidebar" aria-label="任务导航">
      <TaskSidebar
        :tasks="tasks"
        :selected-id="selectedId"
        :connected="connected"
        :config="config"
        @create="openCreateDialog"
        @select="selectTask"
      />
    </aside>

    <div class="main-column">
      <WorkspaceTopbar
        :task="currentTask"
        :busy="busy"
        :inspector-open="inspectorOpen"
        @toggle-inspector="inspectorOpen = !inspectorOpen"
        @stop="stopCurrentTask"
        @continue="continueCurrentTask"
      />

      <el-alert
        v-if="!connected && config"
        id="connection-banner"
        class="top-banner"
        type="warning"
        title="暂时无法连接服务，正在自动重试。未发送的输入会保留。"
        :closable="false"
      />
      <el-alert
        v-if="errorMessage"
        id="error-banner"
        class="top-banner"
        type="error"
        :title="errorMessage"
        close-text="关闭"
        @close="clearError"
      />

      <main id="main-content" class="main-body">
        <div v-if="!currentTask" class="empty-scroll">
          <EmptyWorkspace
            :demo-prompt="config?.demo_prompt ?? ''"
            :configured="config?.configured ?? false"
            :busy="busy"
            @create="openCreateDialog"
            @quick-run="handleQuickRun"
          />
        </div>
        <TaskWorkspace
          v-else
          :task="currentTask"
          :busy="busy"
          @steer="submitSteer"
          @answer="submitAnswer($event.interruptId, $event.answer)"
          @validation-error="handleValidationError"
        />
      </main>
    </div>

    <div v-if="currentTask && inspectorOpen" class="desktop-inspector">
      <TaskInspector
        :task-id="selectedId"
        :task="currentTask"
        @preview="openFilePreview"
        @close="inspectorOpen = false"
      />
    </div>
  </div>

  <CreateTaskDialog
    v-model:visible="createDialogVisible"
    :demo-prompt="config?.demo_prompt ?? ''"
    :configured="config?.configured ?? false"
    :busy="busy"
    :error="createError"
    @submit="handleCreateSubmit"
  />

  <FilePreviewDialog
    v-model:visible="previewVisible"
    :task-id="selectedId"
    :file="previewFile"
  />
</template>

<style scoped>
.app-shell {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: var(--agentos-bg);
}

.desktop-sidebar {
  width: 248px;
  flex: 0 0 248px;
  border-right: 1px solid var(--agentos-line);
  height: 100%;
  overflow: hidden;
}

.main-column {
  flex: 1 1 auto;
  min-width: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--agentos-bg);
}

.top-banner {
  flex: none;
  border-radius: 0;
}

.main-body {
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.empty-scroll {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 24px 28px 36px;
}

.desktop-inspector {
  width: 340px;
  flex: 0 0 340px;
  height: 100%;
  overflow: hidden;
  border-left: 1px solid var(--agentos-line);
  background: var(--agentos-surface-alt);
}

@media (max-width: 1180px) {
  .desktop-inspector {
    width: 300px;
    flex-basis: 300px;
  }
}
</style>
