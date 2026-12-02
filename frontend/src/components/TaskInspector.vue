<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Close } from "@element-plus/icons-vue";
import { taskFileUrl } from "@/api/client";
import type { TaskDetail, WorkspaceFile } from "@/types/api";
import {
  EVENT_NAMES,
  fileExtension,
  formatSize,
  formatTime,
  isTextFile,
} from "@/utils/format";

type InspectorTab = "files" | "events";

const props = defineProps<{
  taskId: string | null;
  task: TaskDetail | null;
}>();

const emit = defineEmits<{
  preview: [file: WorkspaceFile];
  close: [];
}>();

const activeTab = ref<InspectorTab>("files");
const expandedEventIds = ref<Set<number>>(new Set());

watch(
  () => props.taskId,
  () => {
    expandedEventIds.value = new Set();
  },
);

const sortedFiles = computed(() => {
  const files = props.task?.files ?? [];
  return [...files].sort(
    (a, b) =>
      Number(b.path.startsWith("reports/")) - Number(a.path.startsWith("reports/")) ||
      a.path.localeCompare(b.path),
  );
});

const metricRows = computed(() => {
  const metrics = props.task?.metrics;
  return [
    { label: "模型调用", value: (metrics?.model_calls ?? 0).toLocaleString("zh-CN") },
    { label: "输入 Token", value: (metrics?.input_tokens ?? 0).toLocaleString("zh-CN") },
    { label: "输出 Token", value: (metrics?.output_tokens ?? 0).toLocaleString("zh-CN") },
    { label: "模型耗时", value: `${Number(metrics?.model_seconds ?? 0).toFixed(1)} s` },
  ];
});

const recentEvents = computed(() => {
  const events = props.task?.events ?? [];
  return events.slice(-100).reverse();
});

function fileKindLabel(filePath: string): string {
  const ext = fileExtension(filePath);
  return ext && ext.length < 5 ? ext.toUpperCase() : "FILE";
}

function isReportFile(filePath: string): boolean {
  return filePath.startsWith("reports/");
}

function eventTitle(kind: string, data: Record<string, unknown>): string {
  const base = EVENT_NAMES[kind] ?? kind;
  const name = data.tool ?? data.name;
  return typeof name === "string" && name ? `${base}：${name}` : base;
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
  <aside id="inspector" class="inspector-shell" aria-label="工作区与执行记录">
    <div class="inspector-header">
      <h2>工作区与记录</h2>
      <el-button
        text
        size="small"
        :icon="Close"
        aria-label="收起工作区面板"
        @click="emit('close')"
      />
    </div>

    <div class="inspector-tabs" role="tablist" aria-label="工作区视图切换">
      <button
        type="button"
        role="tab"
        class="tab-btn"
        :class="{ active: activeTab === 'files' }"
        :aria-selected="activeTab === 'files'"
        @click="activeTab = 'files'"
      >
        <span>文件</span>
        <span class="tab-count tabular-nums">{{ sortedFiles.length }}</span>
      </button>
      <button
        type="button"
        role="tab"
        class="tab-btn"
        :class="{ active: activeTab === 'events' }"
        :aria-selected="activeTab === 'events'"
        @click="activeTab = 'events'"
      >
        <span>执行记录</span>
        <span class="tab-count tabular-nums">{{ task?.events.length ?? 0 }}</span>
      </button>
    </div>

    <div v-show="activeTab === 'files'" class="inspector-body">
      <p class="tab-note">点击文本文件在线预览，PDF 或其他产物可直接在新标签页打开。</p>
      <div id="file-list" class="file-list">
        <p v-if="!task" class="empty-text">创建任务后查看资料与结果。</p>
        <p v-else-if="!sortedFiles.length" class="empty-text">工作区暂无文件。</p>
        <div
          v-for="file in sortedFiles"
          :key="file.path"
          class="file-row"
          :class="{ report: isReportFile(file.path) }"
        >
          <span class="file-kind">{{ fileKindLabel(file.path) }}</span>
          <button
            v-if="isTextFile(file.path)"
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
    </div>

    <div v-show="activeTab === 'events'" class="inspector-body">
      <dl id="metrics" class="metrics-grid">
        <div v-for="row in metricRows" :key="row.label" class="metric-cell">
          <dt>{{ row.label }}</dt>
          <dd class="tabular-nums">{{ task ? row.value : "—" }}</dd>
        </div>
      </dl>

      <div id="event-list" class="event-list">
        <p v-if="!recentEvents.length" class="empty-text">运行事件将显示在这里。</p>
        <details
          v-for="event in recentEvents"
          :key="event.id"
          class="event-row"
          :open="expandedEventIds.has(event.id)"
          @toggle="toggleEvent(event.id, $event)"
        >
          <summary>
            <span class="event-title">{{ eventTitle(event.kind, event.data ?? {}) }}</span>
            <time class="tabular-nums">{{ formatTime(event.created_at) }}</time>
          </summary>
          <pre>{{ JSON.stringify(event.data ?? {}, null, 2) }}</pre>
        </details>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.inspector-shell {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--agentos-surface-alt);
}

.inspector-header {
  flex: none;
  height: 60px;
  padding: 0 16px;
  border-bottom: 1px solid var(--agentos-line);
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.inspector-header h2 {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--agentos-ink);
}

.inspector-tabs {
  flex: none;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px;
  margin: 12px 16px 0;
  padding: 3px;
  border-radius: 8px;
  background: #ebeff4;
}

.tab-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 32px;
  padding: 0 10px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--agentos-muted);
  font: inherit;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.tab-btn:hover {
  color: var(--agentos-ink);
}

.tab-btn.active {
  background: #ffffff;
  color: var(--agentos-accent);
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(15, 35, 55, 0.08);
}

.tab-count {
  font-size: 11.5px;
  color: var(--agentos-subtle);
}

.tab-btn.active .tab-count {
  color: var(--agentos-accent);
}

.inspector-body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 14px 16px 20px;
  scrollbar-width: thin;
  scrollbar-color: #c5d1dc transparent;
}

.tab-note {
  margin: 0 0 12px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--agentos-muted);
}

.empty-text {
  margin: 12px 0;
  font-size: 12.5px;
  color: var(--agentos-subtle);
}

.file-list {
  display: flex;
  flex-direction: column;
}

.file-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 0;
  border-bottom: 1px dashed #e4ebf2;
}

.file-row:last-child {
  border-bottom: 0;
}

.file-kind {
  flex-shrink: 0;
  width: 34px;
  padding: 2px 0;
  text-align: center;
  font-size: 10px;
  font-weight: 650;
  color: var(--agentos-muted);
  background: #e9eff5;
  border-radius: 4px;
}

.file-row.report .file-kind {
  background: #dcebf3;
  color: var(--agentos-accent);
}

.file-link {
  min-width: 0;
  padding: 0;
  border: 0;
  background: none;
  text-align: left;
  font: inherit;
  font-size: 12.5px;
  line-height: 1.45;
  color: var(--agentos-accent);
  overflow-wrap: anywhere;
  cursor: pointer;
  text-decoration: none;
}

.file-link:hover {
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
  margin: 0 0 16px;
  padding: 12px;
  border: 1px solid var(--agentos-line);
  border-radius: 8px;
  background: #ffffff;
}

.metric-cell dt {
  font-size: 11px;
  color: var(--agentos-muted);
}

.metric-cell dd {
  margin: 2px 0 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--agentos-ink);
}

.event-list {
  display: flex;
  flex-direction: column;
}

.event-row {
  padding: 9px 0;
  border-bottom: 1px dashed #e4ebf2;
}

.event-row:last-child {
  border-bottom: 0;
}

.event-row summary {
  cursor: pointer;
  list-style: none;
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--agentos-ink);
}

.event-row summary::-webkit-details-marker {
  display: none;
}

.event-title {
  min-width: 0;
  overflow-wrap: anywhere;
}

.event-row time {
  flex-shrink: 0;
  font-size: 11px;
  color: var(--agentos-subtle);
}

.event-row pre {
  margin: 8px 0 2px;
  padding: 9px 10px;
  border-radius: 6px;
  background: #eef3f7;
  color: #4b5f73;
  font: 11px / 1.6 "Cascadia Code", Consolas, monospace;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 220px;
  overflow-y: auto;
}
</style>
