<script setup lang="ts">
import { computed } from "vue";
import type { AppConfig } from "@/types/api";

const props = defineProps<{
  config: AppConfig | null;
}>();

const modelText = computed(() => {
  if (!props.config) return "正在连接服务";
  return props.config.configured ? props.config.model : "模型尚未配置";
});

const modelTitle = computed(() => {
  if (!props.config) return "";
  return props.config.configured
    ? `当前模型：${props.config.model}`
    : "请配置服务端 DeepSeek API 密钥后创建任务。";
});
</script>

<template>
  <header class="app-header">
    <a class="brand" href="/" aria-label="AgentOS 首页">
      <span class="brand-mark" aria-hidden="true">a</span>
      <span>AgentOS</span>
    </a>
    <span class="header-title">运行操作台</span>
    <span id="model-label" class="model-label" :title="modelTitle">
      {{ modelText }}
    </span>
  </header>
</template>

<style scoped>
.app-header {
  height: 70px;
  display: flex;
  gap: 24px;
  align-items: center;
  padding: 0 26px;
  border-bottom: 1px solid var(--agentos-line);
  background: var(--agentos-panel);
}

.brand {
  display: flex;
  gap: 11px;
  align-items: center;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.6px;
  color: #1b3558;
  text-decoration: none;
}

.brand-mark {
  width: 32px;
  height: 32px;
  border-radius: 9px 9px 9px 2px;
  display: grid;
  place-items: center;
  color: #ffffff;
  background: var(--agentos-accent);
  font: 700 29px / 1 Georgia, serif;
  padding-bottom: 5px;
}

.header-title {
  border-left: 1px solid var(--agentos-line);
  padding-left: 24px;
  color: #55677e;
}

.model-label {
  margin-left: auto;
  font-size: 12px;
  color: var(--agentos-muted);
}

@media (max-width: 620px) {
  .app-header {
    height: 60px;
    padding: 0 17px;
    gap: 15px;
  }

  .brand {
    font-size: 20px;
  }

  .header-title {
    display: none;
  }

  .model-label {
    max-width: 150px;
    text-overflow: ellipsis;
    overflow: hidden;
    white-space: nowrap;
  }
}
</style>
