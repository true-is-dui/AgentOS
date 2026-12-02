<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { agentOsApi, taskFileUrl } from "@/api/client";
import type { WorkspaceFile } from "@/types/api";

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

const downloadUrl = computed(() => {
  if (!props.taskId || !props.file) return "#";
  return taskFileUrl(props.taskId, props.file.path);
});

watch(
  () => [props.visible, props.taskId, props.file?.path] as const,
  async ([open, taskId, filePath]) => {
    if (!open || !taskId || !filePath) return;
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
    width="min(940px, calc(100vw - 30px))"
    @update:model-value="emit('update:visible', $event)"
  >
    <p class="preview-note">文本原文</p>
    <pre id="preview-content" v-loading="loading" class="preview-content">{{ content }}</pre>

    <template #footer>
      <div class="dialog-actions">
        <a
          id="preview-download"
          class="el-button"
          :href="downloadUrl"
          target="_blank"
          rel="noopener"
        >
          打开文件
        </a>
        <el-button type="primary" @click="close">关闭预览</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
.preview-note {
  margin: 0 0 10px;
  font-size: 12px;
  color: var(--agentos-muted);
}

.preview-content {
  margin: 0;
  min-height: 150px;
  max-height: 60vh;
  overflow: auto;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  padding: 18px;
  background: #f5f7fa;
  border: 1px solid var(--agentos-line);
  border-radius: 6px;
  font: 13px / 1.85 "Cascadia Code", Consolas, "Microsoft YaHei", monospace;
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
