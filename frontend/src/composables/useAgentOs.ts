import { computed, onMounted, onUnmounted, ref, shallowRef } from "vue";
import { useSteerDraft } from "./useSteerDraft";
import { agentOsApi } from "@/api/client";
import type { AppConfig, ModelChoice, TaskDetail, TaskSummary } from "@/types/api";

const STORAGE_KEY = "agentos.selected";
type Connection = "connecting" | "online" | "interrupted";

function toErrorMessage(error: unknown): string {
  if (error instanceof TypeError) return "无法连接服务，请检查网络后重试。";
  if (error instanceof DOMException && error.name === "TimeoutError") {
    return "请求超时，请先查看任务的最新状态。";
  }
  return error instanceof Error ? error.message : String(error);
}

export function useAgentOs() {
  const config = shallowRef<AppConfig | null>(null);
  const configError = ref(false);
  const tasks = shallowRef<TaskSummary[]>([]);
  const selectedId = ref<string | null>(localStorage.getItem(STORAGE_KEY));
  const currentTask = shallowRef<TaskDetail | null>(null);
  const streamingText = ref("");
  const listConnection = ref<Connection>("connecting");
  const taskConnection = ref<Connection>("connecting");
  const interrupted = computed(
    () => listConnection.value === "interrupted" || taskConnection.value === "interrupted",
  );
  const loading = ref(true);
  const busy = ref(false);
  const errorMessage = ref<string | null>(null);

  let tasksSource: EventSource | null = null;
  let taskSource: EventSource | null = null;
  let frame = 0;

  function closeTaskStream() {
    taskSource?.close();
    taskSource = null;
    cancelAnimationFrame(frame);
    frame = 0;
    taskConnection.value = "connecting";
    currentTask.value = null;
    streamingText.value = "";
  }

  function selectTask(taskId: string | null) {
    if (selectedId.value === taskId && (taskSource || taskId === null)) return;
    closeTaskStream();
    errorMessage.value = null;
    selectedId.value = taskId;
    if (!taskId) {
      localStorage.removeItem(STORAGE_KEY);
      return;
    }

    localStorage.setItem(STORAGE_KEY, taskId);
    const source = new EventSource(`/api/tasks/${encodeURIComponent(taskId)}/stream`);
    taskSource = source;
    let output = "";

    source.addEventListener("snapshot", (event) => {
      if (taskSource !== source) return;
      const detail: TaskDetail = JSON.parse(event.data);
      currentTask.value = detail;
      output = detail.streaming_text ?? "";
      streamingText.value = output;
      taskConnection.value = "online";
    });

    source.addEventListener("token", (event) => {
      if (taskSource !== source) return;
      const payload: { text: string } = JSON.parse(event.data);
      output += payload.text;
      // 同一帧内的片段只更新一次视图，完整快照始终覆盖先前的片段。
      if (!frame) {
        frame = requestAnimationFrame(() => {
          frame = 0;
          streamingText.value = output;
        });
      }
    });
    source.onerror = () => {
      if (taskSource === source) taskConnection.value = "interrupted";
    };
  }

  async function loadConfig() {
    configError.value = false;
    try {
      config.value = await agentOsApi.getConfig();
    } catch {
      configError.value = true;
    }
  }

  function connectTasksStream() {
    const source = new EventSource("/api/stream");
    tasksSource = source;
    source.onopen = () => {
      if (listConnection.value === "interrupted") void loadConfig();
    };
    source.addEventListener("tasks", (event) => {
      const list: TaskSummary[] = JSON.parse(event.data);
      const ids = new Set(list.map((task) => task.id));
      for (const task of tasks.value) {
        if (!ids.has(task.id)) useSteerDraft(task.id).value = "";
      }
      tasks.value = list;
      listConnection.value = "online";
      loading.value = false;
      const selected = list.find((task) => task.id === selectedId.value);
      const latest =
        selected ??
        list.reduce<TaskSummary | undefined>(
          (last, task) => (!last || task.updated_at > last.updated_at ? task : last),
          undefined,
        );
      selectTask(latest?.id ?? null);
    });
    source.onerror = () => {
      listConnection.value = "interrupted";
    };
  }

  async function runMutation(action: () => Promise<TaskSummary>): Promise<TaskSummary | null> {
    if (busy.value) return null;
    const origin = selectedId.value;
    busy.value = true;
    errorMessage.value = null;
    try {
      return await action();
    } catch (error) {
      if (selectedId.value === origin) errorMessage.value = toErrorMessage(error);
      return null;
    } finally {
      busy.value = false;
    }
  }

  async function deleteTask(task: TaskSummary) {
    if (busy.value) return false;
    busy.value = true;
    try {
      await agentOsApi.deleteTask(task);
      return true;
    } catch (error) {
      throw new Error(toErrorMessage(error));
    } finally {
      busy.value = false;
    }
  }

  async function createTask(goal: string, selection?: ModelChoice) {
    const created = await runMutation(() => agentOsApi.createTask({ goal, selection }));
    if (created) selectTask(created.id);
    return created;
  }

  function stopCurrentTask() {
    const task = currentTask.value;
    if (task) return runMutation(() => agentOsApi.stopTask(task.id, task.turn_no));
  }

  function continueCurrentTask() {
    const task = currentTask.value;
    if (task) return runMutation(() => agentOsApi.continueTask(task.id, task.turn_no));
  }

  async function submitMessage(text: string) {
    const task = currentTask.value;
    if (!task) return false;
    const sent = await runMutation(() =>
      task.status === "completed"
        ? agentOsApi.startTurn(task.id, task.turn_no, text)
        : agentOsApi.steerTask(task.id, task.turn_no, { text }),
    );
    return Boolean(sent);
  }

  function submitAnswer(interruptId: string, answer: string) {
    const id = currentTask.value?.id;
    if (id) {
      return runMutation(() => agentOsApi.answerTask(id, { interrupt_id: interruptId, answer }));
    }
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
    tasksSource?.close();
  });

  return {
    config,
    configError,
    loadConfig,
    tasks,
    selectedId,
    currentTask,
    streamingText,
    interrupted,
    loading,
    busy,
    errorMessage,
    clearError,
    selectTask,
    createTask,
    deleteTask,
    stopCurrentTask,
    continueCurrentTask,
    submitMessage,
    submitAnswer,
  };
}
