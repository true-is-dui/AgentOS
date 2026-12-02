<script setup lang="ts">
import { ref } from "vue";
import AppHeader from "@/components/AppHeader.vue";
import CreateTaskDialog from "@/components/CreateTaskDialog.vue";
import EmptyWorkspace from "@/components/EmptyWorkspace.vue";
import TaskSidebar from "@/components/TaskSidebar.vue";
import TaskWorkspace from "@/components/TaskWorkspace.vue";
import { useAgentOs } from "@/composables/useAgentOs";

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

function handleValidationError(message: string) {
  errorMessage.value = message;
}
</script>

<template>
  <AppHeader :config="config" />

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

  <div class="app-layout">
    <TaskSidebar
      :tasks="tasks"
      :selected-id="selectedId"
      :connected="connected"
      @create="openCreateDialog"
      @select="selectTask"
    />

    <main id="main-content" class="main-content">
      <EmptyWorkspace v-if="!currentTask" @create="openCreateDialog" />
      <TaskWorkspace
        v-else
        :task="currentTask"
        :busy="busy"
        @stop="stopCurrentTask"
        @continue="continueCurrentTask"
        @steer="submitSteer"
        @answer="submitAnswer($event.interruptId, $event.answer)"
        @validation-error="handleValidationError"
      />
    </main>

    <aside id="inspector" class="inspector" aria-label="任务结果与执行记录">
      <p class="muted">工作区文件与执行记录面板将在下一步接入。</p>
    </aside>
  </div>

  <CreateTaskDialog
    v-model:visible="createDialogVisible"
    :demo-prompt="config?.demo_prompt ?? ''"
    :configured="config?.configured ?? false"
    :busy="busy"
    :error="createError"
    @submit="handleCreateSubmit"
  />
</template>

<style scoped>
.top-banner {
  border-radius: 0;
}

.app-layout {
  display: grid;
  grid-template-columns: 238px minmax(380px, 1fr) 324px;
  min-height: calc(100vh - 70px);
  max-width: 1800px;
  margin: auto;
}

.main-content {
  min-width: 0;
  padding: 32px 34px 38px;
  background: var(--agentos-panel);
}

.inspector {
  border-left: 1px solid var(--agentos-line);
  padding: 27px 21px;
  min-width: 0;
  background: #fafbfd;
}

@media (min-width: 1500px) {
  .main-content {
    padding-left: 52px;
    padding-right: 52px;
  }
}

@media (max-width: 1150px) {
  .app-layout {
    grid-template-columns: 210px minmax(350px, 1fr) 270px;
  }

  .main-content {
    padding: 27px 23px;
  }

  .inspector {
    padding: 25px 16px;
  }
}

@media (max-width: 950px) {
  .app-layout {
    grid-template-columns: 210px minmax(0, 1fr);
  }

  .inspector {
    grid-column: 2;
    border-left: 0;
    border-top: 1px solid var(--agentos-line);
  }
}

@media (max-width: 620px) {
  .app-layout {
    display: flex;
    flex-direction: column;
  }

  .main-content {
    padding: 25px 18px;
  }

  .inspector {
    padding: 24px 18px;
  }
}
</style>
