<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { taskFileUrl } from "@/api/client";
import type { TaskDetail, WorkspaceFile } from "@/types/api";
import {
  EVENT_NAMES,
  fileExtension,
  formatSize,
  formatTime,
  isTextFile,
} from "@/utils/format";

const props = defineProps<{
  taskId: string | null;
  task: TaskDetail | null;
}>();

const emit = defineEmits<{
  preview: [file: WorkspaceFile];
}>();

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
  <aside id="inspector" class="inspector" aria-label="任务结果与执行记录">
    <section class="files-section">
      <div class="section-title">
        <h2>工作区文件</h2>
        <span id="file-count" class="count">{{ sortedFiles.length }}</span>
      </div>
      <p class="muted inspector-note">选择文本文件预览，或打开生成的报告。</p>

      <div id="file-list" class="file-list">
        <p v-if="!task" class="muted empty-text">创建任务后查看资料与结果。</p>
        <p v-else-if="!sortedFiles.length" class="muted empty-text">工作区暂无文件。</p>
        <div v-for="file in sortedFiles" :key="file.path" class="file-row">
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
          <span class="file-size">{{ formatSize(file.size) }}</span>
        </div>
      </div>
    </section>

    <section class="usage-section">
      <h2>本次运行用量</h2>
      <dl id="metrics" class="metrics">
        <div v-for="row in metricRows" :key="row.label">
          <dt>{{ row.label }}</dt>
          <dd>{{ task ? row.value : "—" }}</dd>
        </div>
      </dl>
    </section>

    <section class="events-section">
      <div class="section-title">
        <h2>执行记录</h2>
        <span id="event-count" class="count">{{ task?.events.length ?? 0 }}</span>
      </div>
      <p class="muted inspector-note">最新事件显示在前，可展开查看详情。</p>

      <div id="event-list" class="event-list">
        <p v-if="!recentEvents.length" class="muted empty-text">运行事件将显示在这里。</p>
        <details
          v-for="event in recentEvents"
          :key="event.id"
          class="event"
          :open="expandedEventIds.has(event.id)"
          @toggle="toggleEvent(event.id, $event)"
        >
          <summary>
            <span class="event-title">{{ eventTitle(event.kind, event.data ?? {}) }}</span>
            <time>{{ formatTime(event.created_at) }}</time>
          </summary>
          <pre>{{ JSON.stringify(event.data ?? {}, null, 2) }}</pre>
        </details>
      </div>
    </section>
  </aside>
</template>

<style scoped>
.inspector {
  border-left: 1px solid var(--agentos-line);
  padding: 27px 21px;
  min-width: 0;
  background: #fafbfd;
}

.inspector section + section {
  border-top: 1px solid var(--agentos-line);
  margin-top: 25px;
  padding-top: 22px;
}

.section-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 7px;
}

.inspector h2 {
  margin: 0;
  font-size: 14px;
  font-weight: 650;
}

.inspector-note {
  margin: 0 0 15px;
  line-height: 1.7;
}

.empty-text {
  margin: 0;
}

.count {
  font-size: 11px;
  color: var(--agentos-muted);
  background: #e9eef5;
  border-radius: 4px;
  min-width: 22px;
  padding: 0 6px;
  text-align: center;
}

.file-list {
  max-height: 360px;
  overflow-y: auto;
}

.file-row {
  display: flex;
  gap: 8px;
  align-items: center;
  border-bottom: 1px solid #e9edf3;
  padding: 9px 0;
}

.file-row:last-child {
  border-bottom: 0;
}

.file-kind {
  flex-shrink: 0;
  width: 31px;
  padding: 3px 0;
  text-align: center;
  font-size: 9px;
  color: #536d8b;
  background: #e9eff7;
  border-radius: 3px;
  font-weight: 650;
}

.file-link {
  min-width: 0;
  text-align: left;
  background: none;
  border: 0;
  color: #315c91;
  padding: 0;
  font: inherit;
  font-size: 12px;
  overflow-wrap: anywhere;
  line-height: 1.5;
  cursor: pointer;
  text-decoration: none;
}

.file-link:hover {
  text-decoration: underline;
}

.file-size {
  margin-left: auto;
  color: #7c8a9d;
  font-size: 10px;
  white-space: nowrap;
}

.metrics {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px 10px;
  margin: 13px 0 0;
}

.metrics dt {
  color: var(--agentos-muted);
  font-size: 11px;
}

.metrics dd {
  margin: 2px 0 0;
  font-size: 17px;
  font-weight: 550;
  font-variant-numeric: tabular-nums;
}

.event-list {
  max-height: 600px;
  overflow-y: auto;
}

.event {
  padding: 9px 0 10px 12px;
  border-left: 1px solid #cfdcec;
  position: relative;
}

.event::before {
  content: "";
  position: absolute;
  left: -3px;
  top: 17px;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #8fa9ca;
}

.event summary {
  cursor: pointer;
  list-style: none;
  font-size: 12px;
  line-height: 1.6;
}

.event summary::-webkit-details-marker {
  display: none;
}

.event-title {
  display: block;
  overflow-wrap: anywhere;
}

.event time {
  display: block;
  color: #7c8a9b;
  font-size: 10px;
  margin-top: 2px;
}

.event pre {
  font: 11px / 1.65 "Cascadia Code", Consolas, monospace;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  background: #eef2f7;
  padding: 9px;
  border-radius: 4px;
  max-height: 230px;
  overflow-y: auto;
}

@media (max-width: 1150px) {
  .inspector {
    padding: 25px 16px;
  }
}

@media (max-width: 950px) {
  .inspector {
    grid-column: 2;
    border-left: 0;
    border-top: 1px solid var(--agentos-line);
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 24px;
  }

  .inspector section + section {
    margin-top: 0;
    padding-top: 0;
    border-top: 0;
  }

  .inspector .events-section {
    grid-column: 1 / -1;
    border-top: 1px solid var(--agentos-line);
    padding-top: 22px;
  }

  .event-list {
    max-height: 300px;
  }
}

@media (max-width: 620px) {
  .inspector {
    display: block;
    padding: 24px 18px;
  }

  .inspector section + section {
    margin-top: 24px;
    padding-top: 20px;
    border-top: 1px solid var(--agentos-line);
  }
}
</style>
