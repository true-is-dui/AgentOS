<script setup lang="ts">
import { computed } from "vue";
import { taskFileUrl } from "@/api/client";
import type { WorkspaceFile } from "@/types/api";
import { isPdfFile, isTextFile } from "@/utils/format";
import { renderMarkdown } from "@/utils/markdown";

const props = defineProps<{ source: string; taskId: string; files: WorkspaceFile[] }>();
const emit = defineEmits<{ preview: [file: WorkspaceFile] }>();

const previewFiles = computed(() =>
  props.files.filter((file) => isTextFile(file.path) || isPdfFile(file.path)),
);

const html = computed(() => {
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
  }
  return template.innerHTML;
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
  <div class="md-prose" @click="openReference" v-html="html" />
</template>
