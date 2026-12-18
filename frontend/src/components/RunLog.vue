<script setup lang="ts">
import { computed, ref } from "vue";
import type { TaskDetail } from "@/types/api";
import {
  STATUS_NAMES,
  CONTROL_EVENT_KINDS,
  EVENT_NAMES,
  OPERATION_STATUS_LABELS,
  TOOL_LABELS,
  formatEventSummary,
  formatOperationTarget,
  formatTime,
  shortId,
} from "@/utils/format";

const props = defineProps<{ task: TaskDetail }>();
const all = ref(false);
const selected = ref(0);
const turn = computed(() => props.task.turns.find((t) => t.turn_no === selected.value));
const operations = computed(() =>
  props.task.operations.filter((op) => !selected.value || op.turn_no === selected.value),
);
const records = computed(() =>
  props.task.events.filter((event) => !selected.value || event.turn_no === selected.value),
);
const events = computed(() =>
  records.value.filter((event) => all.value || CONTROL_EVENT_KINDS.has(event.kind)).reverse(),
);
const reused = computed(
  () =>
    new Set(
      props.task.events
        .filter((event) => ["operation_recovered", "operation_reused"].includes(event.kind))
        .map((event) => event.turn_no + "/" + event.data.call_id),
    ),
);
</script>

<template>
  <section class="log">
    <strong class="totals">会话累计</strong>
    <dl id="metrics">
      <template v-if="!task.provider">
        <dt class="wide">模型</dt>
        <dd>未记录</dd>
      </template>
      <dt>模型调用</dt>
      <dd>{{ task.metrics.model_calls }} 次</dd>
      <dt>模型耗时</dt>
      <dd>{{ task.metrics.model_seconds.toFixed(1) }} 秒</dd>
      <dt>输入 Token</dt>
      <dd>{{ task.metrics.input_tokens.toLocaleString("zh-CN") }}</dd>
      <dt>输出 Token</dt>
      <dd>{{ task.metrics.output_tokens.toLocaleString("zh-CN") }}</dd>
      <template v-if="task.checkpoint_id">
        <dt class="wide">检查点</dt>
        <dd :title="task.checkpoint_id">{{ shortId(task.checkpoint_id, 12) }}</dd>
      </template>
    </dl>
    <template v-if="task.turn_no > 1">
      <select v-model="selected" aria-label="查看轮次">
        <option :value="0">全部轮次</option>
        <option v-for="item in task.turns" :key="item.turn_no" :value="item.turn_no">
          第 {{ item.turn_no }} 轮 · {{ STATUS_NAMES[item.status] }}
        </option>
      </select>
      <p v-if="turn">{{ turn.goal }}</p>
    </template>
    <h3>
      {{ all ? "全部事件" : "关键事件" }}
      <button :aria-pressed="all" @click="all = !all">
        {{ all ? "只看关键事件" : "全部事件 (" + records.length + ")" }}
      </button>
    </h3>
    <div id="event-list">
      <details v-for="event in events" :key="event.id">
        <summary>
          <strong>
            {{ EVENT_NAMES[event.kind] ?? event.kind }}
            <time :datetime="event.created_at">{{ formatTime(event.created_at) }}</time>
          </strong>
          <p v-if="formatEventSummary(event)">{{ formatEventSummary(event) }}</p>
        </summary>
        <pre>{{ JSON.stringify(event.data, null, 2) }}</pre>
      </details>
    </div>
    <h3>
      文件操作 <span>{{ operations.length }}</span>
    </h3>
    <p v-if="!operations.length">尚未修改文件</p>
    <div v-for="op in operations" :key="op.turn_no + '/' + op.call_id" class="op">
      <strong>
        {{ TOOL_LABELS[op.name] ?? op.name }}
        <span>{{
          reused.has(op.turn_no + "/" + op.call_id)
            ? "已复用"
            : (OPERATION_STATUS_LABELS[op.status] ?? op.status)
        }}</span>
      </strong>
      <p>{{ formatOperationTarget(op) }}</p>
    </div>
  </section>
</template>

<style scoped>
.log {
  overflow: auto;
  padding: 18px;
  font-size: 14px;
  overflow-wrap: anywhere;
}
select {
  margin: 18px 0 8px;
  width: 100%;
  font: inherit;
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 7px;
  color: var(--ink);
  background: var(--rail);
}
dl {
  display: grid;
  gap: 6px 8px;
  margin-top: 9px;
  font-size: 13px;
  grid-template-columns: auto 1fr auto 1fr;
}
.wide {
  grid-column: 1 / 3;
}
.wide + dd {
  grid-column: 3 / 5;
}
dd {
  white-space: nowrap;
}
dl dt:nth-of-type(even):not(.wide) {
  margin-left: 6px;
}
dt,
span,
time,
p {
  color: var(--muted);
  font-weight: 400;
}
time {
  font-variant-numeric: tabular-nums;
}
time,
span {
  font-size: 12px;
  flex: none;
}
dd {
  font-variant-numeric: tabular-nums;
  text-align: right;
}
h3,
strong {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 7px;
}
h3 {
  font-size: 14px;
  margin: 15px 0 11px;
  border-top: 1px solid var(--line);
  padding-top: 14px;
}
strong {
  font-weight: 550;
}
.op {
  margin: 10px 0;
}
button {
  color: var(--accent);
  font-size: 12px;
  font-weight: 500;
}
details {
  position: relative;
  border-left: 1px solid var(--line);
  padding: 0 0 13px 13px;
  margin-left: 3px;
}
details:last-child {
  border-color: transparent;
}
summary::before {
  position: absolute;
  left: -4px;
  top: 6px;
  width: 7px;
  height: 7px;
  background: #b2b8ca;
  content: "";
  border-radius: 50%;
}
summary:hover,
details[open] summary {
  color: var(--accent);
}
details[open] summary::before {
  background: var(--accent);
}
pre {
  white-space: pre-wrap;
  font-size: 12px;
  background: var(--rail);
  border-radius: 7px;
  padding: 10px;
  margin-top: 7px;
  max-height: 290px;
  overflow: auto;
}
</style>
