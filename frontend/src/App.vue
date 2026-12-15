<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import { ElConfigProvider, ElDialog, ElDrawer } from "element-plus";
import zhCn from "element-plus/es/locale/lang/zh-cn";
import { Close, Loading } from "@element-plus/icons-vue";
import TaskForm from "@/components/TaskForm.vue";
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
  configError,
  loadConfig,
  tasks,
  selectedId,
  currentTask,
  streamingText,
  connected,
  interrupted,
  loading,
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

const sidebar = ref<InstanceType<typeof TaskSidebar>>();
const form = ref<InstanceType<typeof TaskForm>>();
const createOpen = ref(false);
const goalDraft = ref("");
const modelDraft = ref<string>();
const preview = ref<WorkspaceFile | null>(null);
const drawer = ref<"tasks" | "files" | null>(null);
const small = window.matchMedia("(max-width: 820px)");
const compact = window.matchMedia("(max-width: 1100px)");
const mobile = ref(small.matches);
const narrow = ref(compact.matches);
const hideSidebar = ref(false);
const hideInspector = ref(false);
const showSidebar = computed(() => !mobile.value && !hideSidebar.value);
const showInspector = computed(() => !narrow.value && !hideInspector.value);
const empty = computed(() => !loading.value && !selectedId.value);

function updateLayout() {
  mobile.value = small.matches;
  narrow.value = compact.matches;
  drawer.value = null;
}

function navigate() {
  if (mobile.value) drawer.value = "tasks";
  else hideSidebar.value = false;
}

function openCreate() {
  drawer.value = null;
  clearError();
  if (empty.value) {
    if (!goalDraft.value) goalDraft.value = config.value?.demo_prompt ?? "";
    form.value?.focus();
  } else createOpen.value = true;
}

async function submitGoal(goal: string, model: ModelChoice) {
  if (await createTask(goal, model)) {
    createOpen.value = false;
    goalDraft.value = "";
    modelDraft.value = undefined;
    sidebar.value?.clearFilter();
  }
}

function chooseTask(id: string) {
  drawer.value = null;
  selectTask(id);
}

function handleShortcut(event: KeyboardEvent) {
  if (event.isComposing || createOpen.value || preview.value) return;
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    navigate();
    nextTick(() => sidebar.value?.focusSearch());
  }
}

watch(selectedId, () => {
  preview.value = null;
});

onMounted(() => {
  small.addEventListener("change", updateLayout);
  compact.addEventListener("change", updateLayout);
  window.addEventListener("keydown", handleShortcut);
});
onUnmounted(() => {
  small.removeEventListener("change", updateLayout);
  compact.removeEventListener("change", updateLayout);
  window.removeEventListener("keydown", handleShortcut);
});
</script>

<template>
  <ElConfigProvider :locale="zhCn">
    <div class="app-shell">
      <aside v-if="showSidebar" class="navigation" aria-label="任务导航">
        <TaskSidebar
          ref="sidebar"
          v-bind="{ tasks, selectedId, connected, interrupted }"
          :drawer="false"
          @create="openCreate"
          @select="chooseTask"
          @close="hideSidebar = true"
        />
      </aside>
      <main id="main-content">
        <WorkspaceTopbar
          v-if="!empty || !showSidebar"
          :task="currentTask"
          :busy="busy"
          :show-navigation="!showSidebar"
          :show-inspector="!showInspector"
          @navigate="navigate"
          @create="openCreate"
          @inspect="narrow ? (drawer = 'files') : (hideInspector = false)"
          @stop="stopCurrentTask"
          @continue="continueCurrentTask"
        />

        <div v-if="interrupted" id="connection-banner" class="banner" role="status">
          <Loading class="spin" />连接中断，正在重连…
        </div>
        <div v-if="configError" class="banner" role="alert">
          无法读取模型配置 <button @click="loadConfig">重新加载</button>
        </div>
        <div
          v-if="errorMessage && !createOpen && !empty"
          id="error-banner"
          class="banner error"
          role="alert"
        >
          {{ errorMessage }}
          <button class="icon-btn" aria-label="关闭提示" @click="clearError">
            <Close />
          </button>
        </div>

        <EmptyWorkspace v-if="empty && !createOpen">
          <TaskForm
            ref="form"
            v-model="goalDraft"
            v-model:selection="modelDraft"
            inline
            :config="config"
            :busy="busy"
            :error="errorMessage"
            @submit="submitGoal"
          />
        </EmptyWorkspace>
        <TaskWorkspace
          v-else-if="currentTask"
          :key="currentTask.id"
          :task="currentTask"
          :streaming-text="streamingText"
          :busy="busy"
          :on-steer="submitSteer"
          @answer="submitAnswer($event.interruptId, $event.answer)"
          @preview="preview = $event"
        />
        <div v-else class="loading" role="status"><Loading class="spin" />正在加载任务…</div>
      </main>

      <div v-if="selectedId && showInspector" class="workspace">
        <TaskInspector
          v-if="currentTask"
          :key="currentTask.id"
          :task="currentTask"
          @preview="preview = $event"
          @close="hideInspector = true"
        />
      </div>
    </div>

    <ElDrawer
      v-if="mobile"
      title="任务列表"
      direction="ltr"
      size="min(310px, 88vw)"
      :model-value="drawer === 'tasks'"
      :with-header="false"
      @update:model-value="drawer = null"
    >
      <TaskSidebar
        ref="sidebar"
        v-bind="{ tasks, selectedId, connected, interrupted }"
        drawer
        @create="openCreate"
        @select="chooseTask"
        @close="drawer = null"
      />
    </ElDrawer>
    <ElDrawer
      v-if="currentTask && narrow"
      title="工作区"
      size="min(360px, 94vw)"
      :model-value="drawer === 'files'"
      :with-header="false"
      @update:model-value="drawer = null"
    >
      <TaskInspector
        :key="currentTask.id"
        :task="currentTask"
        @preview="preview = $event"
        @close="drawer = null"
      />
    </ElDrawer>

    <ElDialog
      v-model="createOpen"
      title="新建任务"
      width="620px"
      align-center
      destroy-on-close
      :close-on-click-modal="false"
      :show-close="!busy"
      :close-on-press-escape="!busy"
      @opened="form?.focus()"
      @close="clearError"
    >
      <TaskForm
        ref="form"
        v-model="goalDraft"
        v-model:selection="modelDraft"
        :config="config"
        :busy="busy"
        :error="errorMessage"
        @submit="submitGoal"
      />
    </ElDialog>
    <FilePreviewDialog
      v-if="currentTask && preview"
      :task-id="currentTask.id"
      :file="preview"
      @close="preview = null"
    />
  </ElConfigProvider>
</template>

<style scoped>
.app-shell {
  display: flex;
  height: 100dvh;
  overflow: hidden;
}
.navigation {
  width: clamp(236px, 18.6vw, 288px);
  flex: none;
  border-right: 1px solid var(--line);
}
.workspace {
  width: clamp(296px, 23vw, 365px);
  flex: none;
  border-left: 1px solid var(--line);
}
main {
  min-width: 0;
  flex: 1;
  display: flex;
  flex-direction: column;
}
.banner,
.loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 9px;
}
.loading {
  margin: auto;
  color: var(--muted);
  animation: appear 0.14s 0.12s backwards;
}
@keyframes appear {
  from {
    opacity: 0;
  }
}
.banner {
  color: #845408;
  background: #fff7e8;
  padding: 7px 15px;
  font-size: 13px;
}
.banner button {
  text-decoration: underline;
}
.banner.error {
  color: var(--danger);
  background: #fff3f3;
  overflow-wrap: anywhere;
}
</style>
