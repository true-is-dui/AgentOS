<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Close, Document, TopRight } from "@element-plus/icons-vue";
import { taskFileUrl } from "@/api/client";
import type { TaskDetail, WorkspaceFile } from "@/types/api";
import {
  CONTROL_EVENT_KINDS,
  EVENT_NAMES,
  OPERATION_STATUS_LABELS,
  TOOL_LABELS,
  fileExtension,
  formatEventSummary,
  formatOperationTarget,
  formatSize,
  formatTime,
  isPdfFile,
  isTextFile,
  shortId,
} from "@/utils/format";

type InspectorTab = "files" | "mechanism";

const props = defineProps<{
  taskId: string | null;
  task: TaskDetail | null;
}>();

const emit = defineEmits<{
  preview: [file: WorkspaceFile];
  close: [];
}>();

const activeTab = ref<InspectorTab>("files");
const showAllEvents = ref(false);
const expandedEventIds = ref<Set<number>>(new Set());

watch(
  () => props.taskId,
  () => {
    expandedEventIds.value = new Set();
    showAllEvents.value = false;
  },
);

const reportFiles = computed(() =>
  [...(props.task?.files ?? [])]
    .filter((f) => f.path.startsWith("reports/"))
    .sort((a, b) => a.path.localeCompare(b.path)),
);

const workspaceFiles = computed(() =>
  [...(props.task?.files ?? [])]
    .filter((f) => !f.path.startsWith("reports/"))
    .sort((a, b) => a.path.localeCompare(b.path)),
);

const reusedCallIds = computed(() => {
  const set = new Set<string>();
  for (const ev of props.task?.events ?? []) {
    if (ev.kind === "operation_reused" || ev.kind === "operation_recovered") {
      const id = ev.data?.call_id;
      if (typeof id === "string" && id) set.add(id);
    }
  }
  return set;
});

const operations = computed(() => props.task?.operations ?? []);

const controlEvents = computed(() =>
  (props.task?.events ?? []).filter((ev) => CONTROL_EVENT_KINDS.has(ev.kind)).reverse(),
);

const visibleEvents = computed(() => {
  if (showAllEvents.value) {
    return (props.task?.events ?? []).slice(-120).reverse();
  }
  return controlEvents.value;
});

const metricRows = computed(() => {
  const metrics = props.task?.metrics;
  return [
    { label: "模型决策", value: `${metrics?.model_calls ?? 0} 次` },
    { label: "模型耗时", value: `${Number(metrics?.model_seconds ?? 0).toFixed(1)} s` },
    { label: "输入 Token", value: (metrics?.input_tokens ?? 0).toLocaleString("zh-CN") },
    { label: "输出 Token", value: (metrics?.output_tokens ?? 0).toLocaleString("zh-CN") },
  ];
});

function fileKindLabel(filePath: string): string {
  const ext = fileExtension(filePath);
  return ext && ext.length < 5 ? ext.toUpperCase() : "FILE";
}

function canInlinePreview(filePath: string): boolean {
  return isTextFile(filePath) || isPdfFile(filePath);
}

function eventDotClass(kind: string): string {
  if (kind === "stop_requested" || kind === "ask_user" || kind === "tool_skipped") {
    return "dot-warn";
  }
  if (kind === "steer_received" || kind === "steer_applied" || kind === "answer") {
    return "dot-accent";
  }
  if (kind === "operation_reused" || kind === "operation_recovered" || kind === "service_recovered") {
    return "dot-success";
  }
  return "dot-muted";
}

function toggleEvent(eventId: number, event: Event) {
  const target = event.target as HTMLDetailsElement | null;
  if (!target) return;
  const next = new Set(expandedEventIds.value);
  if (target.open) {
    next.add(eventId);
  } else {
    next.delete(eventId);
  }
  expandedEventIds.value = next;
}
</script>

<template>
  <aside id="inspector" class="inspector-shell" aria-label="工作区与运行机制">
    <div class="inspector-header">
      <h2>工作区与机制</h2>
      <el-button
        text
        size="small"
        :icon="Close"
        aria-label="收起工作区面板"
        @click="emit('close')"
      />
    </div>

    <div class="inspector-tabs" role="tablist" aria-label="右侧视图切换">
      <button
        type="button"
        role="tab"
        class="tab-btn"
        :class="{ active: activeTab === 'files' }"
        :aria-selected="activeTab === 'files'"
        @click="activeTab = 'files'"
      >
        <span>工作区</span>
        <span class="tab-count tabular-nums">{{ task?.files.length ?? 0 }}</span>
      </button>
      <button
        type="button"
        role="tab"
        class="tab-btn"
        :class="{ active: activeTab === 'mechanism' }"
        :aria-selected="activeTab === 'mechanism'"
        @click="activeTab = 'mechanism'"
      >
        <span>运行机制</span>
        <span class="tab-count tabular-nums">{{ operations.length }}</span>
      </button>
    </div>

    <div v-show="activeTab === 'files'" id="file-list" class="inspector-body">
      <p v-if="!task" class="empty-text">创建任务后查看隔离工作区文件与报告。</p>

      <template v-else>
        <section v-if="reportFiles.length" class="panel-section">
          <div class="section-label">生成产物</div>
          <div class="report-cards">
            <div v-for="file in reportFiles" :key="file.path" class="report-card">
              <div class="report-card-main" @click="emit('preview', file)">
                <span class="file-kind report" :class="{ pdf: isPdfFile(file.path) }">
                  {{ fileKindLabel(file.path) }}
                </span>
                <div class="report-meta">
                  <button
                    type="button"
                    class="file-link report-name"
                    @click.stop="emit('preview', file)"
                  >
                    {{ file.path }}
                  </button>
                  <span class="report-sub tabular-nums">
                    {{ formatSize(file.size) }} · 点击在线预览
                  </span>
                </div>
              </div>
              <a
                v-if="taskId"
                class="open-external"
                :href="taskFileUrl(taskId, file.path)"
                target="_blank"
                rel="noopener"
                title="在新标签页打开"
                aria-label="在新标签页打开"
              >
                <el-icon><TopRight /></el-icon>
              </a>
            </div>
          </div>
        </section>

        <section class="panel-section">
          <div class="section-label">
            <span>工作区文件</span>
            <span class="section-meta tabular-nums">{{ workspaceFiles.length }}</span>
          </div>
          <p v-if="!workspaceFiles.length && !reportFiles.length" class="empty-text">
            工作区暂无文件。
          </p>
          <div class="file-rows">
            <div v-for="file in workspaceFiles" :key="file.path" class="file-row">
              <span class="file-kind">{{ fileKindLabel(file.path) }}</span>
              <button
                v-if="canInlinePreview(file.path)"
                type="button"
                class="file-link"
                @click="emit('preview', file)"
              >
                {{ file.path }}
              </button>
              <a
                v-else-if="taskId"
                class="file-link"
                :href="taskFileUrl(taskId, file.path)"
                target="_blank"
                rel="noopener"
              >
                {{ file.path }}
              </a>
              <span class="file-size tabular-nums">{{ formatSize(file.size) }}</span>
            </div>
          </div>
        </section>
      </template>
    </div>

    <div v-show="activeTab === 'mechanism'" class="inspector-body">
      <section class="panel-section">
        <dl id="metrics" class="metrics-grid">
          <div v-for="row in metricRows" :key="row.label" class="metric-cell">
            <dt>{{ row.label }}</dt>
            <dd class="tabular-nums">{{ task ? row.value : "—" }}</dd>
          </div>
        </dl>
        <div v-if="task?.checkpoint_id" class="checkpoint-row">
          <span class="checkpoint-label">最新检查点</span>
          <code class="mono" :title="task.checkpoint_id">{{ shortId(task.checkpoint_id, 8) }}</code>
        </div>
      </section>

      <section class="panel-section">
        <div class="section-label">
          <span>受控文件操作</span>
          <span class="section-meta tabular-nums">{{ operations.length }}</span>
        </div>
        <p v-if="!operations.length" class="empty-text">本次任务尚未修改工作区文件。</p>
        <div v-else class="op-list">
          <div v-for="op in operations" :key="op.call_id" class="op-row">
            <div class="op-head">
              <span class="op-name">
                <el-icon><Document /></el-icon>
                <span>{{ TOOL_LABELS[op.name] ?? op.name }}</span>
              </span>
              <span
                class="op-badge"
                :class="reusedCallIds.has(op.call_id) ? 'op-reused' : `op-${op.status}`"
              >
                {{
                  reusedCallIds.has(op.call_id)
                    ? "已复用"
                    : (OPERATION_STATUS_LABELS[op.status] ?? op.status)
                }}
              </span>
            </div>
            <div class="op-target mono" :title="formatOperationTarget(op)">
              {{ formatOperationTarget(op) }}
            </div>
          </div>
        </div>
      </section>

      <section class="panel-section">
        <div class="section-label">
          <span>控制轨迹</span>
          <button
            type="button"
            class="log-toggle"
            @click="showAllEvents = !showAllEvents"
          >
            {{
              showAllEvents
                ? `仅看关键控制 (${controlEvents.length})`
                : `全部日志 (${task?.events.length ?? 0})`
            }}
          </button>
        </div>

        <div id="event-list" class="event-list">
          <p v-if="!visibleEvents.length" class="empty-text">暂无控制事件。</p>
          <details
            v-for="event in visibleEvents"
            :key="event.id"
            class="event-row"
            :open="expandedEventIds.has(event.id)"
            @toggle="toggleEvent(event.id, $event)"
          >
            <summary>
              <span class="event-dot" :class="eventDotClass(event.kind)" />
              <span class="event-main">
                <span class="event-title">{{ EVENT_NAMES[event.kind] ?? event.kind }}</span>
                <span v-if="formatEventSummary(event)" class="event-summary">
                  {{ formatEventSummary(event) }}
                </span>
              </span>
              <time class="tabular-nums">{{ formatTime(event.created_at) }}</time>
            </summary>
            <pre>{{ JSON.stringify(event.data ?? {}, null, 2) }}</pre>
          </details>
        </div>
      </section>
    </div>
  </aside>
</template>

<style scoped>
.inspector-shell {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--agentos-panel);
}

.inspector-header {
  flex: none;
  height: 58px;
  padding: 0 16px;
  border-bottom: 1px solid var(--agentos-line);
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.inspector-header h2 {
  margin: 0;
  font-size: 13.5px;
  font-weight: 650;
  color: var(--agentos-ink);
}

.inspector-tabs {
  flex: none;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px;
  margin: 12px 16px 0;
  padding: 3px;
  border-radius: 9px;
  background: #ebeff5;
}

.tab-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 31px;
  padding: 0 10px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--agentos-muted);
  font: inherit;
  font-size: 12.5px;
  font-weight: 550;
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.tab-btn:hover {
  color: var(--agentos-ink);
}

.tab-btn.active {
  background: #ffffff;
  color: var(--agentos-ink);
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(17, 24, 39, 0.08);
}

.tab-count {
  font-size: 11px;
  color: var(--agentos-subtle);
}

.tab-btn.active .tab-count {
  color: var(--agentos-accent);
}

.inspector-body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 16px;
  scrollbar-width: thin;
  scrollbar-color: #cfd6e0 transparent;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.panel-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.section-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11.5px;
  font-weight: 650;
  color: var(--agentos-muted);
}

.section-meta {
  font-size: 11px;
  color: var(--agentos-subtle);
}

.empty-text {
  margin: 2px 0;
  font-size: 12.5px;
  color: var(--agentos-subtle);
}

.report-cards {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.report-card {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 11px;
  border: 1px solid #d4e2ef;
  border-radius: 10px;
  background: #ffffff;
  transition: border-color 0.14s ease, box-shadow 0.14s ease;
}

.report-card:hover {
  border-color: var(--agentos-accent);
  box-shadow: 0 2px 10px rgba(15, 76, 129, 0.07);
}

.report-card-main {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
}

.report-meta {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.report-name {
  font-weight: 600;
  color: var(--agentos-ink);
}

.report-sub {
  font-size: 11px;
  color: var(--agentos-subtle);
}

.open-external {
  width: 26px;
  height: 26px;
  border-radius: 6px;
  display: grid;
  place-items: center;
  color: var(--agentos-muted);
  text-decoration: none;
  flex-shrink: 0;
}

.open-external:hover {
  background: var(--agentos-surface);
  color: var(--agentos-accent);
}

.file-rows {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--agentos-line);
  border-radius: 10px;
  background: #ffffff;
  overflow: hidden;
}

.file-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-bottom: 1px solid #f0f2f6;
}

.file-row:last-child {
  border-bottom: 0;
}

.file-row:hover {
  background: var(--agentos-panel);
}

.file-kind {
  flex-shrink: 0;
  width: 34px;
  padding: 2px 0;
  text-align: center;
  font-size: 10px;
  font-weight: 650;
  color: var(--agentos-muted);
  background: #edf1f6;
  border-radius: 4px;
}

.file-kind.report {
  background: var(--agentos-accent-soft);
  color: var(--agentos-accent);
}

.file-kind.report.pdf {
  background: #fef2f2;
  color: #b91c1c;
}

.file-link {
  min-width: 0;
  padding: 0;
  border: 0;
  background: none;
  text-align: left;
  font: inherit;
  font-size: 12.5px;
  line-height: 1.4;
  color: var(--agentos-ink-2);
  overflow-wrap: anywhere;
  cursor: pointer;
  text-decoration: none;
}

.file-link:hover {
  color: var(--agentos-accent);
  text-decoration: underline;
  text-underline-offset: 3px;
}

.file-size {
  margin-left: auto;
  flex-shrink: 0;
  font-size: 11px;
  color: var(--agentos-subtle);
}

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin: 0;
  padding: 12px;
  border: 1px solid var(--agentos-line);
  border-radius: 10px;
  background: #ffffff;
}

.metric-cell dt {
  font-size: 11px;
  color: var(--agentos-muted);
}

.metric-cell dd {
  margin: 2px 0 0;
  font-size: 14.5px;
  font-weight: 650;
  color: var(--agentos-ink);
}

.checkpoint-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 7px 11px;
  border: 1px solid var(--agentos-line);
  border-radius: 8px;
  background: #ffffff;
  font-size: 11.5px;
}

.checkpoint-label {
  color: var(--agentos-muted);
}

.checkpoint-row code {
  font-size: 11.5px;
  color: var(--agentos-accent);
}

.op-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.op-row {
  padding: 9px 11px;
  border: 1px solid var(--agentos-line);
  border-radius: 9px;
  background: #ffffff;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.op-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.op-name {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--agentos-ink);
}

.op-badge {
  font-size: 10.5px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 999px;
}

.op-completed {
  background: var(--agentos-success-soft);
  color: var(--agentos-success);
}

.op-reused {
  background: var(--agentos-accent-soft);
  color: var(--agentos-accent);
}

.op-prepared {
  background: #fef3c7;
  color: var(--agentos-waiting);
}

.op-failed {
  background: var(--agentos-danger-soft);
  color: var(--agentos-danger);
}

.op-target {
  font-size: 11.5px;
  color: var(--agentos-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.log-toggle {
  border: 0;
  padding: 0;
  background: none;
  font: inherit;
  font-size: 11.5px;
  font-weight: 550;
  color: var(--agentos-accent);
  cursor: pointer;
}

.log-toggle:hover {
  text-decoration: underline;
  text-underline-offset: 2px;
}

.event-list {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--agentos-line);
  border-radius: 10px;
  background: #ffffff;
  overflow: hidden;
}

.event-row {
  padding: 8px 11px;
  border-bottom: 1px solid #f0f2f6;
}

.event-row:last-child {
  border-bottom: 0;
}

.event-row summary {
  cursor: pointer;
  list-style: none;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 12px;
  line-height: 1.45;
  color: var(--agentos-ink);
}

.event-row summary::-webkit-details-marker {
  display: none;
}

.event-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  margin-top: 6px;
  flex-shrink: 0;
}

.dot-warn {
  background: #d97706;
}

.dot-accent {
  background: var(--agentos-accent);
}

.dot-success {
  background: var(--agentos-success);
}

.dot-muted {
  background: #cbd5e1;
}

.event-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.event-title {
  font-weight: 550;
  color: var(--agentos-ink);
}

.event-summary {
  font-size: 11.5px;
  color: var(--agentos-muted);
  overflow-wrap: anywhere;
}

.event-row time {
  flex-shrink: 0;
  font-size: 10.5px;
  color: var(--agentos-subtle);
  margin-top: 2px;
}

.event-row pre {
  margin: 8px 0 2px;
  padding: 8px 10px;
  border-radius: 6px;
  background: var(--agentos-surface);
  color: var(--agentos-ink-2);
  font: 11px / 1.55 var(--font-mono);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 200px;
  overflow-y: auto;
}
</style>
