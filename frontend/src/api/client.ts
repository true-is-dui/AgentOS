import type {
  AnswerRequest,
  AppConfig,
  CreateTaskRequest,
  SteerRequest,
  TaskDetail,
  TaskSummary,
} from "@/types/api";

const REQUEST_TIMEOUT_MS = 15000;

async function parseErrorDetail(response: Response): Promise<string> {
  let detail = `请求失败（${response.status}）`;
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") {
      detail = body.detail;
    } else if (body.detail !== undefined) {
      detail = JSON.stringify(body.detail);
    } else {
      detail = JSON.stringify(body);
    }
  } catch {
    // Preserve status fallback when response has no JSON body.
  }
  return detail;
}

async function requestJson<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  if (!response.ok) {
    throw new Error(await parseErrorDetail(response));
  }
  return (await response.json()) as T;
}

export function taskFileUrl(taskId: string, filePath: string): string {
  const encodedPath = filePath.split("/").map(encodeURIComponent).join("/");
  return `/api/tasks/${encodeURIComponent(taskId)}/files/${encodedPath}`;
}

export const agentOsApi = {
  getConfig(): Promise<AppConfig> {
    return requestJson<AppConfig>("/api/config");
  },

  searchTasks(query: string): Promise<string[]> {
    return requestJson<string[]>("/api/tasks/search?q=" + encodeURIComponent(query));
  },

  renameTask(taskId: string, title: string): Promise<TaskSummary> {
    return requestJson<TaskSummary>("/api/tasks/" + encodeURIComponent(taskId), {
      method: "PATCH",
      body: JSON.stringify({ title }),
    });
  },

  async deleteTask(task: TaskSummary): Promise<void> {
    const response = await fetch(
      `/api/tasks/${encodeURIComponent(task.id)}?turn_no=${task.turn_no}`,
      {
        method: "DELETE",
        signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
      },
    );
    if (!response.ok) throw new Error(await parseErrorDetail(response));
    if (response.status === 202) {
      throw new Error("会话已移除，部分数据将在服务重启后继续清理。");
    }
  },

  listTasks(): Promise<TaskSummary[]> {
    return requestJson<TaskSummary[]>("/api/tasks");
  },

  createTask(payload: CreateTaskRequest): Promise<TaskSummary> {
    return requestJson<TaskSummary>("/api/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getTaskDetail(taskId: string): Promise<TaskDetail> {
    return requestJson<TaskDetail>(`/api/tasks/${encodeURIComponent(taskId)}`);
  },

  startTurn(taskId: string, afterTurn: number, text: string): Promise<TaskSummary> {
    return requestJson<TaskSummary>(`/api/tasks/${encodeURIComponent(taskId)}/turns`, {
      method: "POST",
      body: JSON.stringify({ after_turn: afterTurn, text }),
    });
  },

  stopTask(taskId: string, turnNo: number): Promise<TaskSummary> {
    return requestJson<TaskSummary>(
      `/api/tasks/${encodeURIComponent(taskId)}/stop?turn_no=${turnNo}`,
      {
        method: "POST",
      },
    );
  },

  continueTask(taskId: string, turnNo: number, text?: string): Promise<TaskSummary> {
    return requestJson<TaskSummary>(
      `/api/tasks/${encodeURIComponent(taskId)}/continue?turn_no=${turnNo}`,
      {
        method: "POST",
        body: text ? JSON.stringify({ text }) : undefined,
      },
    );
  },

  steerTask(taskId: string, turnNo: number, payload: SteerRequest): Promise<TaskSummary> {
    return requestJson<TaskSummary>(
      `/api/tasks/${encodeURIComponent(taskId)}/steer?turn_no=${turnNo}`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    );
  },

  answerTask(taskId: string, payload: AnswerRequest): Promise<TaskSummary> {
    return requestJson<TaskSummary>(`/api/tasks/${encodeURIComponent(taskId)}/answer`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async getTaskFileText(taskId: string, filePath: string, signal: AbortSignal): Promise<string> {
    const response = await fetch(taskFileUrl(taskId, filePath), {
      signal: AbortSignal.any([signal, AbortSignal.timeout(REQUEST_TIMEOUT_MS)]),
    });
    if (!response.ok) {
      throw new Error(`文件读取失败（${response.status}）`);
    }
    return response.text();
  },
};
