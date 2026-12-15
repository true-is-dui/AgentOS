<script setup lang="ts">
import { computed } from "vue";
import {
  ArrowRight,
  ChatLineSquare,
  Document,
  EditPen,
  FolderOpened,
  Printer,
  Search,
  Switch,
} from "@element-plus/icons-vue";
import type { ToolStep } from "@/utils/timeline";

const props = defineProps<{ steps: ToolStep[] }>();
defineEmits<{ inspect: [] }>();
const first = computed(() => props.steps[0]);
const icons: Record<string, typeof Document> = {
  list_files: FolderOpened,
  read_file: Document,
  search_files: Search,
  move_file: Switch,
  write_file: EditPen,
  render_pdf: Printer,
  ask_user: ChatLineSquare,
};
const labels = {
  running: "执行中",
  done: "",
  pending: "待执行",
  reused: "已复用",
  skipped: "已跳过",
  error: "失败",
};
const answered = computed(() => first.value.name === "ask_user" && first.value.state === "done");
const groupLabel = computed(() => {
  if (first.value.name === "read_file") return `读取了 ${props.steps.length} 个文件`;
  if (first.value.name === "move_file") return `移动了 ${props.steps.length} 个文件`;
  return `${first.value.label} ${props.steps.length} 次`;
});
</script>

<template>
  <details class="step" :class="first.state">
    <summary @click="$emit('inspect')">
      <component :is="icons[first.name] ?? Document" />
      <span v-if="steps.length > 1">{{ groupLabel }}</span>
      <template v-else>
        <span class="verb">{{ answered ? "已回答" : first.label }}</span>
        <span v-if="first.state !== 'done'" class="state">{{ labels[first.state] }}</span>
        <span class="target" :title="answered ? first.result : first.target">
          {{ answered ? first.result : first.target }}
        </span>
      </template>
      <ArrowRight class="arrow" />
    </summary>
    <div class="details">
      <div v-for="item in steps" :key="item.id">
        <template v-if="answered">
          <p>{{ item.target }}</p>
          <p>{{ item.result }}</p>
        </template>
        <template v-else>
          <strong v-if="steps.length > 1">{{ item.target }}</strong>
          <pre
            v-if="
              Object.keys(item.args).length && (steps.length === 1 || item.name !== 'read_file')
            "
            >{{ JSON.stringify(item.args, null, 2) }}</pre
          >
          <pre v-if="item.result">{{ item.result }}</pre>
        </template>
      </div>
    </div>
  </details>
</template>

<style scoped>
.step {
  font-size: 14px;
  color: var(--muted);
}
summary {
  display: flex;
  align-items: center;
  gap: 9px;
  min-height: 34px;
  border-radius: 6px;
  padding: 5px 7px;
  margin-left: -7px;
  width: fit-content;
  max-width: 100%;
}
summary:hover {
  background: var(--rail);
  color: var(--ink);
}
summary svg {
  width: 16px;
  height: 16px;
}
.verb,
.state {
  flex: none;
}
.target {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--ink);
}
.arrow {
  width: 12px;
  height: 12px;
  transition: transform 0.14s;
}
details[open] .arrow {
  transform: rotate(90deg);
}
.state {
  color: var(--accent);
}
.skipped .state,
.pending .state {
  color: var(--amber);
}
.error .state {
  color: var(--danger);
}
.details {
  padding: 12px 15px;
  margin: 5px 0 10px;
  background: var(--rail);
  border-radius: 8px;
  max-height: min(48vh, 420px);
  overflow: auto;
  color: var(--ink);
}
.details div + div,
pre + pre,
p + p {
  border-top: 1px solid var(--line);
  margin-top: 10px;
  padding-top: 10px;
}
pre,
p {
  white-space: pre-wrap;
}
pre {
  font-size: 12px;
  line-height: 1.65;
}
strong {
  display: block;
  margin-bottom: 6px;
}
</style>
