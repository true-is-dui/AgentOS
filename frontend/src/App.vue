<script setup lang="ts">
import { ref, watch } from "vue";
import CreateTaskDialog from "@/components/CreateTaskDialog.vue";
import EmptyWorkspace from "@/components/EmptyWorkspace.vue";
import FilePreviewDialog from "@/components/FilePreviewDialog.vue";
import TaskInspector from "@/components/TaskInspector.vue";
import TaskSidebar from "@/components/TaskSidebar.vue";
import TaskWorkspace from "@/components/TaskWorkspace.vue";
import WorkspaceTopbar from "@/components/WorkspaceTopbar.vue";
import { useAgentOs } from "@/composables/useAgentOs";
import type { ModelChoice, WorkspaceFile } from "@/types/api";

const {
  config,
  tasks,
  selectedId,
  currentTask,
  streamingText,
  connected,
  interrupted,
  loading,
  configError,
  loadConfig,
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
const inspectorOpen = ref(window.innerWidth > 900);
watch(selectedId, () => {
  previewVisible.value = false;
  previewFile.value = null;
});

function openCreateDialog() {
  createError.value = null;
  clearError();
  createDialogVisible.value = true;
}

async function handleCreateSubmit(goal: string, selection: ModelChoice) {
  createError.value = null;
  const created = await createTask(goal, selection);
  if (created) {
    createDialogVisible.value = false;
  } else {
    createError.value = errorMessage.value;
    clearError();
  }
}

async function handleQuickRun(goal: string) {
  if (config.value) {
    const { provider, model } = config.value;
    await createTask(goal, { provider, model });
  }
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
        v-if="interrupted"
        id="connection-banner"
        class="top-banner"
        type="warning"
        title="连接中断，正在重连…"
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

      <div v-if="configError" role="alert">
        无法读取模型配置
        <button type="button" @click="loadConfig">重新加载</button>
      </div>
      <main id="main-content" class="main-body">
        <div v-if="loading || (!currentTask && selectedId)" class="empty-scroll" role="status">正在加载任务…</div>
        <div v-else-if="!currentTask" class="empty-scroll">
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
          :key="currentTask.id"
          :task="currentTask"
          :streaming-text="streamingText"
          :busy="busy"
          :on-steer="submitSteer"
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
    :choices="config?.choices ?? []"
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
  width: 264px;
  flex: 0 0 264px;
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
  padding: 24px 32px 36px;
}

.desktop-inspector {
  width: 348px;
  flex: 0 0 348px;
  height: 100%;
  overflow: hidden;
  border-left: 1px solid var(--agentos-line);
  background: var(--agentos-panel);
}

@media (max-width: 900px) {
  .app-shell { flex-direction: column; }
  .desktop-sidebar { width: 100%; height: 156px; flex: 0 0 156px; border-right: 0; }
  .main-column { min-height: 0; width: 100%; }
  .desktop-inspector { position: fixed; right: 0; top: 0; z-index: 30; width: min(348px, 100vw); }
  .empty-scroll { padding: 16px; }
}
</style>
