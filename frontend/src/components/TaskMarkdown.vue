<script setup lang="ts">
import { computed } from "vue";
import { taskFileUrl } from "@/api/client";
import type { WorkspaceFile } from "@/types/api";
import { isPdfFile, isTextFile } from "@/utils/format";
import { renderMarkdown } from "@/utils/markdown";

const props = defineProps<{
  source: string;
  taskId: string;
  files: WorkspaceFile[];
  updates?: { file: WorkspaceFile; latest: number }[];
}>();
const emit = defineEmits<{ preview: [file: WorkspaceFile] }>();

const previewFiles = computed(() =>
  props.files.filter((file) => isTextFile(file.path) || isPdfFile(file.path)),
);

const content = computed(() => {
  const updates = new Map(props.updates?.map((item) => [item.file.path, item]));
  const template = document.createElement("template");
  template.innerHTML = renderMarkdown(props.source);
  for (const node of template.content.querySelectorAll("code, a[href]")) {
    if (node.closest("pre") || node.parentElement?.closest("a")) continue;
    const path = (node.getAttribute("href") ?? node.textContent ?? "").replace(/^\.\//, "");
    if (!previewFiles.value.some((file) => file.path === path)) continue;
    const link = document.createElement("a");
    link.href = taskFileUrl(props.taskId, path);
    link.textContent = node.textContent;
    link.title = "预览 " + path;
    node.replaceWith(link);
    const update = updates.get(path);
    if (update) {
      const note = document.createElement("small");
      note.className = "report-version";
      note.textContent = "已于第 " + update.latest + " 轮更新，打开查看当前版本";
      link.after(note);
      updates.delete(path);
    }
  }
  return { html: template.innerHTML, unlinked: [...updates.values()] };
});

function openReference(event: MouseEvent) {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const href =
    event.target instanceof Element ? event.target.closest("a")?.getAttribute("href") : null;
  const file =
    href && previewFiles.value.find((item) => taskFileUrl(props.taskId, item.path) === href);
  if (file) {
    event.preventDefault();
    emit("preview", file);
  }
}
</script>

<template>
  <div v-if="content.html" class="md-prose" @click="openReference" v-html="content.html" />
  <div v-if="content.unlinked.length" class="report-updates">
    <button
      v-for="{ file, latest } in content.unlinked"
      :key="file.path"
      @click="emit('preview', file)"
    >
      {{ file.path.slice("reports/".length) }} 已于第 {{ latest }} 轮更新
      <span>查看当前版本</span>
    </button>
  </div>
</template>

<style scoped>
.md-prose :deep(.report-version) {
  margin-left: 9px;
  font-size: 13px;
  color: var(--muted);
}
.report-updates {
  display: grid;
  justify-items: start;
  gap: 5px;
  font-size: 13px;
  color: var(--muted);
}
.report-updates button {
  text-align: left;
}
.report-updates span {
  color: var(--accent);
  margin-left: 6px;
}
.report-updates button:hover span {
  text-decoration: underline;
}
</style>
