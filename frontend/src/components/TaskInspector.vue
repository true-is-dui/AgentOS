<script setup lang="ts">
import { computed, ref } from "vue";
import {
  ArrowRight,
  Close,
  DataLine,
  FolderOpened,
  Files,
  ArrowDown,
  ArrowUp,
} from "@element-plus/icons-vue";
import type { TaskDetail, TaskOperation, WorkspaceFile } from "@/types/api";
import FileRow from "./FileRow.vue";
import RunLog from "./RunLog.vue";

const props = defineProps<{ task: TaskDetail }>();
defineEmits<{ preview: [file: WorkspaceFile]; close: [] }>();

const tab = ref<"files" | "log">("files");
const collapsed = ref(new Set<string>());
const changes = computed(() => {
  const result = new Map<string, TaskOperation["change"]>();
  for (const op of props.task.operations) {
    if (op.target_path) result.set(op.target_path, op.change);
  }
  return result;
});
const files = computed(() => {
  const folders = new Map<string, WorkspaceFile[]>();
  for (const file of props.task.files) {
    const folder = file.path.slice(0, file.path.lastIndexOf("/") + 1);
    const group = folders.get(folder);
    if (group) group.push(file);
    else folders.set(folder, [file]);
  }
  const root = folders.get("") ?? [];
  folders.delete("");
  const order = (path: string) => (path === "reports/" ? -1 : path === ".trash/" ? 1 : 0);
  return { root, folders: [...folders].sort(([a], [b]) => order(a) - order(b)) };
});
const allClosed = computed(() => files.value.folders.every(([path]) => collapsed.value.has(path)));

function toggleAll() {
  collapsed.value = new Set(allClosed.value ? [] : files.value.folders.map(([path]) => path));
}

function toggleFolder(path: string) {
  if (collapsed.value.has(path)) collapsed.value.delete(path);
  else collapsed.value.add(path);
}
</script>

<template>
  <aside id="inspector" aria-label="工作区">
    <header>
      <button :aria-pressed="tab === 'files'" @click="tab = 'files'">
        <Files />文件 <span>{{ task.files.length }}</span>
      </button>
      <button :aria-pressed="tab === 'log'" @click="tab = 'log'"><DataLine />运行记录</button>
      <button
        class="icon-btn"
        aria-label="收起工作区面板"
        title="收起工作区面板"
        @click="$emit('close')"
      >
        <Close />
      </button>
    </header>
    <section v-show="tab === 'files'" id="file-list">
      <h3>
        工作区文件
        <button v-if="files.folders.length" class="collapse" @click="toggleAll">
          {{ allClosed ? "全部展开" : "全部收起" }}
          <ArrowDown v-if="allClosed" /><ArrowUp v-else />
        </button>
      </h3>
      <p v-if="!task.files.length">工作区暂无文件</p>
      <div v-for="[path, group] in files.folders" :key="path">
        <button
          class="folder-toggle"
          :aria-expanded="!collapsed.has(path)"
          @click="toggleFolder(path)"
        >
          <ArrowRight class="arrow" /><FolderOpened class="folder" />
          <span>{{ path.slice(0, -1) }}</span>
        </button>
        <div v-show="!collapsed.has(path)" class="tree">
          <FileRow
            v-for="file in group"
            :key="file.path"
            :task-id="task.id"
            :file="file"
            :change="changes.get(file.path)"
            @preview="$emit('preview', $event)"
          />
        </div>
      </div>
      <div class="root">
        <FileRow
          v-for="file in files.root"
          :key="file.path"
          :task-id="task.id"
          :file="file"
          :change="changes.get(file.path)"
          @preview="$emit('preview', $event)"
        />
      </div>
    </section>
    <RunLog v-if="tab === 'log'" :task="task" />
  </aside>
</template>

<style scoped>
aside {
  height: 100%;
  display: flex;
  flex-direction: column;
}
header {
  min-height: var(--bar);
  display: flex;
  align-items: center;
  gap: 19px;
  padding: 0 14px 0 20px;
  border-bottom: 1px solid var(--line);
}
header button:not(.icon-btn) {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--muted);
  align-self: stretch;
  position: relative;
  font-size: 14px;
  font-weight: 550;
}
header button[aria-pressed="true"],
header button:hover {
  color: var(--accent);
}
header button[aria-pressed="true"]::after {
  content: "";
  position: absolute;
  inset: auto 0 -1px;
  height: 2px;
  background: currentColor;
}
header span {
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  font-weight: 400;
}
.icon-btn {
  margin-left: auto;
}
.collapse {
  font-size: 12px;
  color: var(--muted);
  line-height: 26px;
  font-weight: 400;
  padding-inline: 6px;
}
.collapse:hover {
  color: var(--accent);
}
.collapse svg {
  width: 12px;
  height: 12px;
}
section {
  overflow: auto;
  padding: 17px 15px;
}
h3 {
  font-size: 13px;
  font-weight: 550;
  color: var(--muted);
  margin: 0 0 9px 5px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.folder-toggle {
  width: 100%;
  text-align: left;
  display: flex;
  gap: 7px;
  padding: 8px 5px;
  align-items: center;
  border-radius: 6px;
  font-weight: 550;
  font-size: 14px;
  overflow-wrap: anywhere;
}
.folder-toggle:hover {
  background: var(--rail);
}
.arrow {
  width: 12px;
  height: 12px;
  color: var(--muted);
  transition: transform 0.15s;
}
.folder-toggle[aria-expanded="true"] .arrow {
  transform: rotate(90deg);
}
.folder {
  color: var(--muted);
  width: 18px;
  height: 18px;
}
.tree {
  padding-left: 8px;
  margin: 0 0 4px 19px;
  border-left: 1px solid var(--line);
}
.root {
  margin-left: 16px;
}
p {
  font-size: 13px;
  color: var(--muted);
  padding: 8px 5px;
}
</style>
