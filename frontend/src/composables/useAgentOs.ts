import { computed, onMounted, onUnmounted, ref } from "vue";
import { agentOsApi } from "@/api/client";
import type { AppConfig, ModelChoice, TaskDetail, TaskSummary } from "@/types/api";

const STORAGE_KEY = "agentos.selected";

function toErrorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return String(error);
}

export function useAgentOs() {
  const config = ref<AppConfig | null>(null);
  const tasks = ref<TaskSummary[]>([]);
  const selectedId = ref<string | null>(localStorage.getItem(STORAGE_KEY));
  const currentTask = ref<TaskDetail | null>(null);
  const streamingText = ref("");
  const tasksConnected = ref(false);
  const taskConnected = ref(false);
  const connected = computed(() => tasksConnected.value && (!selectedId.value || taskConnected.value));
  const busy = ref(false);
  const errorMessage = ref<string | null>(null);

  let tasksSource: EventSource | null = null;
  let taskSource: EventSource | null = null;
  let activeStreamTaskId: string | null = null;

  function persistSelection(id: string | null) {
    selectedId.value = id;
    if (id) {
      localStorage.setItem(STORAGE_KEY, id);
    } else {
      localStorage.removeItem(STORAGE_KEY);
    }
  }

  function closeTaskStream() {
    if (taskSource) {
      taskSource.close();
      taskSource = null;
    }
    activeStreamTaskId = null;
    taskConnected.value = false;
  }

  function connectTaskStream(taskId: string) {
    if (activeStreamTaskId === taskId && taskSource) return;
    closeTaskStream();
    activeStreamTaskId = taskId;
    streamingText.value = "";
    currentTask.value = null;

    const source = new EventSource(`/api/tasks/${encodeURIComponent(taskId)}/stream`);
    taskSource = source;

    source.addEventListener("snapshot", (event) => {
      if (selectedId.value !== taskId || taskSource !== source) return;
      try {
        const detail = JSON.parse((event as MessageEvent).data) as TaskDetail;
        currentTask.value = detail;
        streamingText.value = detail.streaming_text ?? "";
        taskConnected.value = true;
        const idx = tasks.value.findIndex((t) => t.id === detail.id);
        if (idx !== -1) {
          const prev = tasks.value[idx];
          if (
            prev.status !== detail.status ||
            prev.error !== detail.error ||
            prev.metrics.model_calls !== detail.metrics.model_calls
          ) {
            tasks.value[idx] = {
              ...prev,
              status: detail.status,
              error: detail.error,
              metrics: detail.metrics,
            };
          }
        }
      } catch {
        // Ignore malformed SSE payload
      }
    });

    source.addEventListener("token", (event) => {
      if (selectedId.value !== taskId || taskSource !== source) return;
      try {
        const payload = JSON.parse((event as MessageEvent).data) as { text?: string };
        if (payload.text) {
          streamingText.value += payload.text;
        }
      } catch {
        // Ignore malformed token chunk
      }
    });

    source.addEventListener("token_end", () => {
      // Keep buffered streaming text visible until the paired snapshot lands to prevent flicker.
    });

    source.onerror = () => {
      if (taskSource === source) taskConnected.value = false;
      // Native EventSource automatically reconnects and receives a fresh snapshot.
    };
  }

  function syncSelectionWithTasks(fetchedTasks: TaskSummary[]) {
    if (!fetchedTasks.length) {
      persistSelection(null);
      closeTaskStream();
      currentTask.value = null;
      streamingText.value = "";
      return;
    }
    if (!selectedId.value || !fetchedTasks.some((task) => task.id === selectedId.value)) {
      const nextId = fetchedTasks[0].id;
      persistSelection(nextId);
      connectTaskStream(nextId);
      return;
    }
    if (selectedId.value && activeStreamTaskId !== selectedId.value) {
      connectTaskStream(selectedId.value);
    }
  }

  async function loadConfig() {
    try {
      config.value = await agentOsApi.getConfig();
    } catch {
      // Retried when SSE reconnects
    }
  }

  function connectTasksStream() {
    if (tasksSource) {
      tasksSource.close();
      tasksSource = null;
    }
    const source = new EventSource("/api/stream");
    tasksSource = source;

    source.onopen = () => {
      tasksConnected.value = true;
      if (!config.value) {
        void loadConfig();
      }
    };

    source.addEventListener("tasks", (event) => {
      try {
        const fetchedTasks = JSON.parse((event as MessageEvent).data) as TaskSummary[];
        tasks.value = fetchedTasks;
        tasksConnected.value = true;
        syncSelectionWithTasks(fetchedTasks);
      } catch {
        // Ignore malformed SSE payload
      }
    });

    source.onerror = () => {
      tasksConnected.value = false;
    };
  }

  function selectTask(taskId: string) {
    if (selectedId.value === taskId && currentTask.value?.id === taskId) return;
    errorMessage.value = null;
    persistSelection(taskId);
    connectTaskStream(taskId);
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
    }
  }

  function createTask(goal: string, selection?: ModelChoice): Promise<TaskSummary | null> {
    return runMutation(async () => {
      const created = await agentOsApi.createTask({ goal, selection });
      persistSelection(created.id);
      connectTaskStream(created.id);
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
    void loadConfig();
    connectTasksStream();
  });

  onUnmounted(() => {
    closeTaskStream();
    if (tasksSource) {
      tasksSource.close();
      tasksSource = null;
    }
  });

  return {
    config,
    tasks,
    selectedId,
    currentTask,
    streamingText,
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
  };
}
