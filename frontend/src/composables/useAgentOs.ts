import { onMounted, onUnmounted, ref } from "vue";
import { agentOsApi } from "@/api/client";
import type { AppConfig, TaskDetail, TaskSummary } from "@/types/api";

const STORAGE_KEY = "agentos.selected";
const POLL_INTERVAL_MS = 1000;

function toErrorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return String(error);
}

export function useAgentOs() {
  const config = ref<AppConfig | null>(null);
  const tasks = ref<TaskSummary[]>([]);
  const selectedId = ref<string | null>(localStorage.getItem(STORAGE_KEY));
  const currentTask = ref<TaskDetail | null>(null);
  const connected = ref(false);
  const busy = ref(false);
  const errorMessage = ref<string | null>(null);

  let polling = false;
  let timer: number | null = null;

  function persistSelection(id: string | null) {
    selectedId.value = id;
    if (id) {
      localStorage.setItem(STORAGE_KEY, id);
    } else {
      localStorage.removeItem(STORAGE_KEY);
    }
  }

  async function refresh() {
    if (polling) return;
    polling = true;
    try {
      if (!config.value) {
        config.value = await agentOsApi.getConfig();
      }
      const selectedBeforeFetch = selectedId.value;
      const fetchedTasks = await agentOsApi.listTasks();
      tasks.value = fetchedTasks;

      if (
        selectedId.value === selectedBeforeFetch &&
        (!selectedId.value || !fetchedTasks.some((task) => task.id === selectedId.value))
      ) {
        persistSelection(fetchedTasks[0]?.id ?? null);
        if (!selectedId.value) {
          currentTask.value = null;
        }
      }

      if (selectedId.value) {
        const targetId = selectedId.value;
        const detail = await agentOsApi.getTaskDetail(targetId);
        if (selectedId.value === targetId) {
          currentTask.value = detail;
          const idx = tasks.value.findIndex((t) => t.id === detail.id);
          if (idx !== -1 && tasks.value[idx].status !== detail.status) {
            tasks.value[idx] = { ...tasks.value[idx], status: detail.status, error: detail.error };
          }
        }
      }
      connected.value = true;
    } catch {
      connected.value = false;
    } finally {
      polling = false;
    }
  }

  async function selectTask(taskId: string) {
    persistSelection(taskId);
    currentTask.value = null;
    errorMessage.value = null;
    try {
      const detail = await agentOsApi.getTaskDetail(taskId);
      if (selectedId.value === taskId) {
        currentTask.value = detail;
      }
      await refresh();
    } catch (error) {
      errorMessage.value = toErrorMessage(error);
    }
  }

  async function runMutation<T>(action: () => Promise<T>): Promise<T | null> {
    if (busy.value) return null;
    busy.value = true;
    errorMessage.value = null;
    try {
      return await action();
    } catch (error) {
      errorMessage.value = toErrorMessage(error);
      return null;
    } finally {
      busy.value = false;
      await refresh();
    }
  }

  function createTask(goal: string): Promise<TaskSummary | null> {
    return runMutation(async () => {
      const created = await agentOsApi.createTask({ goal });
      persistSelection(created.id);
      currentTask.value = null;
      return created;
    });
  }

  function stopCurrentTask(): Promise<TaskSummary | null> {
    const id = selectedId.value;
    if (!id) return Promise.resolve(null);
    return runMutation(() => agentOsApi.stopTask(id));
  }

  function continueCurrentTask(): Promise<TaskSummary | null> {
    const id = selectedId.value;
    if (!id) return Promise.resolve(null);
    return runMutation(() => agentOsApi.continueTask(id));
  }

  function submitSteer(text: string): Promise<TaskSummary | null> {
    const id = selectedId.value;
    if (!id) return Promise.resolve(null);
    return runMutation(() => agentOsApi.steerTask(id, { text }));
  }

  function submitAnswer(interruptId: string, answer: string): Promise<TaskSummary | null> {
    const id = selectedId.value;
    if (!id) return Promise.resolve(null);
    return runMutation(() =>
      agentOsApi.answerTask(id, { interrupt_id: interruptId, answer }),
    );
  }

  function clearError() {
    errorMessage.value = null;
  }

  onMounted(() => {
    void refresh();
    timer = window.setInterval(() => {
      void refresh();
    }, POLL_INTERVAL_MS);
  });

  onUnmounted(() => {
    if (timer !== null) {
      window.clearInterval(timer);
      timer = null;
    }
  });

  return {
    config,
    tasks,
    selectedId,
    currentTask,
    connected,
    busy,
    errorMessage,
    clearError,
    refresh,
    selectTask,
    createTask,
    stopCurrentTask,
    continueCurrentTask,
    submitSteer,
    submitAnswer,
  };
}
