<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";
import { ElDialog } from "element-plus";
import { Download, TopRight } from "@element-plus/icons-vue";
import { agentOsApi, taskFileUrl } from "@/api/client";
import type { WorkspaceFile } from "@/types/api";
import { formatSize, isMarkdownFile, isPdfFile } from "@/utils/format";
import { renderMarkdown } from "@/utils/markdown";

const props = defineProps<{ taskId: string; file: WorkspaceFile }>();
defineEmits<{ close: [] }>();

const content = ref("");
const loading = ref(false);
const error = ref("");
const raw = ref(false);
const isMd = isMarkdownFile(props.file.path);
const isPdf = isPdfFile(props.file.path);
const url = taskFileUrl(props.taskId, props.file.path);
const html = computed(() => renderMarkdown(content.value));
const controller = new AbortController();

async function read() {
  if (isPdf) return;
  loading.value = true;
  error.value = "";
  try {
    content.value = await agentOsApi.getTaskFileText(
      props.taskId,
      props.file.path,
      controller.signal,
    );
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : "文件读取失败";
  } finally {
    loading.value = false;
  }
}

onMounted(read);
onUnmounted(() => controller.abort());
</script>

<template>
  <ElDialog
    :model-value="true"
    :title="file.path"
    class="preview"
    width="940px"
    align-center
    append-to-body
    :show-close="false"
    @close="$emit('close')"
  >
    <template #header>
      <header>
        <strong>{{ file.path }}</strong>
        <span>{{ formatSize(file.size) }}</span>
        <div v-if="isMd" class="switch">
          <button :aria-pressed="!raw" @click="raw = false">预览</button>
          <button :aria-pressed="raw" @click="raw = true">源码</button>
        </div>
      </header>
    </template>
    <iframe v-if="isPdf" :src="url" title="PDF 报告预览" />
    <div v-else-if="loading" role="status">正在读取文件…</div>
    <div v-else-if="error" role="alert">
      {{ error }} <button class="btn" @click="read">重新读取</button>
    </div>
    <div v-else-if="isMd && !raw" id="preview-content" class="md-prose" v-html="html" />
    <pre v-else id="preview-content">{{ content }}</pre>
    <template #footer>
      <footer>
        <a
          class="icon-btn"
          :href="url"
          title="在新标签页打开"
          aria-label="在新标签页打开"
          target="_blank"
          rel="noopener"
        >
          <TopRight />
        </a>
        <a id="preview-download" class="btn" :href="url" :download="file.path.split('/').pop()">
          <Download />下载
        </a>
        <button class="btn primary" @click="$emit('close')">关闭预览</button>
      </footer>
    </template>
  </ElDialog>
</template>

<style scoped>
:global(.el-dialog.preview) {
  padding: 0;
  overflow: hidden;
}
:global(.preview .el-dialog__header),
:global(.preview .el-dialog__footer) {
  padding: 0;
}
header,
footer,
.switch {
  display: flex;
  align-items: center;
}
header,
footer {
  padding: 13px 21px;
  gap: 12px;
}
header {
  border-bottom: 1px solid var(--line);
}
strong {
  font-size: 15px;
  overflow-wrap: anywhere;
}
header span {
  font-size: 12px;
  color: var(--muted);
  white-space: nowrap;
}
.switch {
  margin-left: auto;
  padding: 3px;
  border-radius: 8px;
  background: var(--rail);
}
.switch button {
  padding: 4px 11px;
  border-radius: 6px;
  font-size: 13px;
  white-space: nowrap;
}
.switch button[aria-pressed="true"] {
  color: var(--accent);
  background: white;
  box-shadow: 0 1px 3px #12183320;
}
iframe,
#preview-content {
  display: block;
  width: 100%;
  height: min(70dvh, 800px);
  overflow: auto;
  border: 0;
}
#preview-content {
  padding: 32px 5%;
}
pre {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  background: var(--rail);
  font-size: 13px;
}
footer {
  border-top: 1px solid var(--line);
}
footer button {
  margin-left: auto;
}
[role="status"],
[role="alert"] {
  padding: 30px;
}
@media (max-width: 620px) {
  header,
  footer {
    padding: 11px 12px;
    gap: 7px;
  }
  header span {
    display: none;
  }
  strong {
    font-size: 13px;
  }
  #preview-content {
    padding: 16px;
  }
  .switch button {
    padding: 4px 8px;
  }
  iframe,
  #preview-content {
    height: max(110px, 100dvh - 195px);
  }
}
</style>
