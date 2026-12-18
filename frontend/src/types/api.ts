export type TaskStatus = "running" | "stopping" | "stopped" | "waiting" | "completed" | "failed";

export interface ModelChoice {
  provider: "deepseek" | "openai";
  model: string;
}

export interface AppConfig extends ModelChoice {
  choices: ModelChoice[];
  configured: boolean;
  demo_prompt: string;
}

export interface TaskMetrics {
  model_calls: number;
  input_tokens: number;
  output_tokens: number;
  model_seconds: number;
}

export interface TaskSummary {
  turn_no: number;
  provider: ModelChoice["provider"] | null;
  model: string | null;
  id: string;
  title: string | null;
  goal: string;
  status: TaskStatus;
  created_at: string;
  updated_at: string;
  stop_requested: number;
  error: string | null;
  metrics: TaskMetrics;
}

export interface TaskQuestion {
  kind: "ask_user";
  question: string;
  options: string[];
  recommended: string;
  interrupt_id: string;
}

export type MessageRole = "human" | "ai" | "user" | "assistant" | "tool" | "system";

export interface MessageTextPart {
  text?: string;
}

export interface ToolCallItem {
  id: string;
  name: string;
  args: Record<string, unknown>;
}

export interface TaskMessage {
  turn_no: number;
  id?: string;
  role: MessageRole;
  content: string | Array<string | MessageTextPart>;
  tool_calls?: ToolCallItem[];
  name?: string;
  tool_call_id?: string;
  status?: string;
}

export interface SteerRecord {
  turn_no: number;
  id: string;
  task_id: string;
  text: string;
  received_at: string;
  applied_at: string | null;
}

export interface TaskEvent {
  turn_no: number;
  id: number;
  task_id: string;
  kind: string;
  data: Record<string, unknown>;
  created_at: string;
}

export interface WorkspaceFile {
  path: string;
  size: number;
}

export interface TaskOperation {
  change?: "created" | "modified" | "moved";
  target_path?: string;
  turn_no: number;
  call_id: string;
  name: string;
  args: Record<string, unknown>;
  status: string;
  result: string | null;
}

export interface TaskTurn {
  turn_no: number;
  goal: string;
  status: TaskStatus;
  started_at: string;
  completed_at: string | null;
}

export interface TaskDetail extends TaskSummary {
  turns: TaskTurn[];
  question: TaskQuestion | null;
  messages: TaskMessage[];
  streaming_text?: string;
  steers: SteerRecord[];
  events: TaskEvent[];
  operations: TaskOperation[];
  files: WorkspaceFile[];
  checkpoint_id: string | null;
}

export interface CreateTaskRequest {
  selection?: ModelChoice;
  goal: string;
}

export interface SteerRequest {
  text: string;
}

export interface AnswerRequest {
  interrupt_id: string;
  answer: string;
}
