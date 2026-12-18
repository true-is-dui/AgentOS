<script setup lang="ts">
import { computed } from "vue";
import { Download } from "@element-plus/icons-vue";
import { taskFileUrl } from "@/api/client";
import type { TaskOperation, WorkspaceFile } from "@/types/api";
import { fileExtension, formatSize, isPdfFile, isTextFile } from "@/utils/format";

const props = defineProps<{
  taskId: string;
  file: WorkspaceFile;
  report?: boolean;
  change?: TaskOperation["change"];
}>();
const changes = { created: "新增", modified: "修改", moved: "移动" };
defineEmits<{ preview: [file: WorkspaceFile] }>();
const url = computed(() => taskFileUrl(props.taskId, props.file.path));
const canPreview = computed(() => isTextFile(props.file.path) || isPdfFile(props.file.path));
const directory = computed(() => props.file.path.slice(0, props.file.path.lastIndexOf("/") + 1));
const name = computed(() => props.file.path.slice(directory.value.length));
const ext = computed(() => fileExtension(name.value));
</script>

<template>
  <div class="file" :class="{ report }">
    <svg viewBox="0 0 24 28" fill="none" aria-hidden="true" :class="ext">
      <path
        d="M3 4q0-2 2-2h9l7 7v15q0 2-2 2H5q-2 0-2-2Z"
        fill="currentColor"
        fill-opacity=".09"
        stroke="currentColor"
        stroke-width="1.5"
      />
      <path d="M14 2v7h7" stroke="currentColor" stroke-linejoin="round" stroke-width="1.5" />
      <text
        v-if="report"
        x="12"
        y="20"
        font-size="7.5"
        font-weight="700"
        text-anchor="middle"
        fill="currentColor"
      >
        {{ ext.toUpperCase().slice(0, 3) }}
      </text>
      <path
        v-else
        d="M7 14h10m-10 5h7"
        stroke="currentColor"
        stroke-width="1.7"
        stroke-linecap="round"
      />
    </svg>
    <div class="info">
      <button
        v-if="canPreview"
        class="file-link"
        :title="file.path"
        @click="$emit('preview', file)"
      >
        <span class="directory">{{ directory }}</span
        >{{ name }}
      </button>
      <a v-else class="file-link" :title="file.path" :href="url" target="_blank" rel="noopener">
        <span class="directory">{{ directory }}</span
        >{{ name }}
      </a>
      <span v-if="change" class="size change" :class="change" :title="formatSize(file.size)">
        {{ changes[change] }}
      </span>
      <span v-else class="size">{{ formatSize(file.size) }}</span>
    </div>
    <a class="icon-btn" :href="url" :download="name" :aria-label="'下载 ' + name" title="下载">
      <Download />
    </a>
  </div>
</template>

<style scoped>
.file {
  min-height: 33px;
  display: flex;
  align-items: center;
  gap: 9px;
  position: relative;
  padding: 1px 4px 1px 9px;
  border-radius: 7px;
}
.file:hover,
.file:focus-within {
  background: var(--rail);
}
.file > svg {
  color: #81899b;
  width: 16px;
  height: 19px;
}
.file .md {
  color: #4d76c6;
}
.file .json {
  color: #9564cc;
}
.file .pdf {
  color: #d7524e;
}
.info {
  display: flex;
  align-items: center;
  flex: 1;
  min-width: 0;
  gap: 5px;
}
.file-link {
  text-align: left;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13.5px;
  flex: 1;
}
.file-link::after {
  content: "";
  position: absolute;
  inset: 0;
  border-radius: 8px;
}
.file-link:hover {
  color: var(--accent);
}
.directory {
  position: absolute;
  width: 1px;
  height: 1px;
  clip-path: inset(50%);
  overflow: hidden;
}
.size {
  font-size: 12px;
  color: var(--muted);
  white-space: nowrap;
  margin-right: 5px;
}
.change {
  font-weight: 500;
}
.created {
  color: #147449;
}
.modified {
  color: #99600d;
}
.moved {
  color: #4266a4;
}
.icon-btn {
  position: relative;
  width: 30px;
  height: 30px;
}
.icon-btn svg {
  width: 16px;
  height: 16px;
}
.report {
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 13px 11px 13px 14px;
  gap: 10px;
}
.report > svg {
  width: 27px;
  height: 32px;
}
.report .info {
  display: grid;
  gap: 1px;
}
.report .file-link {
  font-size: 14px;
  font-weight: 550;
}
@media (hover: hover) {
  .file:not(.report) .icon-btn {
    opacity: 0;
    position: absolute;
    right: 3px;
    pointer-events: none;
  }
  .file:is(:hover, :focus-within):not(.report) .size {
    visibility: hidden;
  }
  .file:is(:hover, :focus-within):not(.report) .icon-btn {
    opacity: 1;
    pointer-events: auto;
  }
}
@media (hover: none) {
  .file:not(.report) {
    min-height: 40px;
  }
}
</style>
