<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { agentOsApi, taskFileUrl } from "@/api/client";
import type { WorkspaceFile } from "@/types/api";
import { isMarkdownFile, isPdfFile } from "@/utils/format";
import { renderMarkdown } from "@/utils/markdown";

const props = defineProps<{
  visible: boolean;
  taskId: string | null;
  file: WorkspaceFile | null;
}>();

const emit = defineEmits<{
  "update:visible": [value: boolean];
}>();

const content = ref("正在读取文件…");
const loading = ref(false);
const viewMode = ref<"rendered" | "raw">("rendered");

const isMd = computed(() => Boolean(props.file && isMarkdownFile(props.file.path)));
const isPdf = computed(() => Boolean(props.file && isPdfFile(props.file.path)));

const downloadUrl = computed(() => {
  if (!props.taskId || !props.file) return "#";
  return taskFileUrl(props.taskId, props.file.path);
});

const renderedHtml = computed(() => (isMd.value ? renderMarkdown(content.value) : ""));

watch(
  () => [props.visible, props.taskId, props.file?.path] as const,
  async ([open, taskId, filePath]) => {
    if (!open || !taskId || !filePath) return;
    viewMode.value = "rendered";
    if (isPdfFile(filePath)) {
      loading.value = false;
      content.value = "";
      return;
    }
    const activeUrl = taskFileUrl(taskId, filePath);
    loading.value = true;
    content.value = "正在读取文件…";
    try {
      const text = await agentOsApi.getTaskFileText(taskId, filePath);
      if (downloadUrl.value === activeUrl) {
        content.value = text;
      }
    } catch (error) {
      if (downloadUrl.value === activeUrl) {
        content.value = error instanceof Error ? error.message : String(error);
      }
    } finally {
      if (downloadUrl.value === activeUrl) {
        loading.value = false;
      }
    }
  },
  { immediate: true },
);

function close() {
  emit("update:visible", false);
}
</script>

<template>
  <el-dialog
    :model-value="visible"
    :title="file?.path || '文件预览'"
    width="min(940px, calc(100vw - 48px))"
    top="5vh"
    destroy-on-close
    @update:model-value="emit('update:visible', $event)"
  >
    <div v-if="isMd" class="preview-toolbar">
      <span class="preview-note">Markdown 文档预览</span>
      <div class="mode-switch" role="tablist" aria-label="预览模式">
        <button
          type="button"
          class="mode-btn"
          :class="{ active: viewMode === 'rendered' }"
          @click="viewMode = 'rendered'"
        >
          渲染视图
        </button>
        <button
          type="button"
          class="mode-btn"
          :class="{ active: viewMode === 'raw' }"
          @click="viewMode = 'raw'"
        >
          源码
        </button>
      </div>
    </div>

    <div v-if="isPdf" class="pdf-wrap">
      <iframe :src="downloadUrl" class="pdf-frame" title="PDF 报告预览" />
    </div>

    <!-- eslint-disable-next-line vue/no-v-html -->
    <div
      v-else-if="isMd && viewMode === 'rendered'"
      id="preview-content"
      v-loading="loading"
      class="preview-rendered md-prose"
      v-html="renderedHtml"
    />

    <pre
      v-else
      id="preview-content"
      v-loading="loading"
      class="preview-raw"
    >{{ content }}</pre>

    <template #footer>
      <div class="dialog-actions">
        <a
          id="preview-download"
          class="el-button"
          :href="downloadUrl"
          target="_blank"
          rel="noopener"
        >
          新标签页打开
        </a>
        <el-button type="primary" @click="close">关闭预览</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
.preview-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.preview-note {
  font-size: 12px;
  color: var(--agentos-muted);
}

.mode-switch {
  display: inline-flex;
  padding: 2px;
  border-radius: 7px;
  background: var(--agentos-surface);
  border: 1px solid var(--agentos-line);
}

.mode-btn {
  border: 0;
  background: transparent;
  padding: 4px 10px;
  border-radius: 5px;
  font: inherit;
  font-size: 12px;
  font-weight: 550;
  color: var(--agentos-muted);
  cursor: pointer;
}

.mode-btn.active {
  background: #ffffff;
  color: var(--agentos-ink);
  box-shadow: 0 1px 2px rgba(17, 24, 39, 0.08);
}

.preview-rendered {
  min-height: 180px;
  max-height: 66vh;
  overflow-y: auto;
  padding: 20px 24px;
  background: #ffffff;
  border: 1px solid var(--agentos-line);
  border-radius: 10px;
}

.preview-raw {
  margin: 0;
  min-height: 180px;
  max-height: 66vh;
  overflow: auto;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  padding: 18px 20px;
  background: var(--agentos-surface);
  border: 1px solid var(--agentos-line);
  border-radius: 10px;
  font: 13px / 1.75 var(--font-mono);
  color: var(--agentos-ink-2);
}

.pdf-wrap {
  border: 1px solid var(--agentos-line);
  border-radius: 10px;
  overflow: hidden;
  background: #525659;
}

.pdf-frame {
  display: block;
  width: 100%;
  height: 70vh;
  border: 0;
}

.dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.dialog-actions a {
  text-decoration: none;
}
</style>
