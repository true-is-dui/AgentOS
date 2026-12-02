<script setup lang="ts">
import { ArrowRight } from "@element-plus/icons-vue";

const props = defineProps<{
  demoPrompt: string;
  configured: boolean;
  busy: boolean;
}>();

const emit = defineEmits<{
  create: [];
  quickRun: [goal: string];
}>();

const presets = [
  {
    tag: "完整演示",
    title: "整理项目资料、确认清理范围并生成 Markdown / PDF 报告",
    goal: () => props.demoPrompt,
  },
  {
    tag: "快速检索",
    title: "仅检索包含“预约”的文本并总结 README.md（不改动文件）",
    goal: () => "仅检索包含‘预约’的文本，阅读 README.md，用一句中文总结。无需修改文件或生成报告。",
  },
];

function runPreset(getGoal: () => string) {
  const goal = getGoal().trim();
  if (!goal || !props.configured || props.busy) {
    emit("create");
    return;
  }
  emit("quickRun", goal);
}
</script>

<template>
  <section id="empty-state" class="empty-state">
    <div class="empty-header">
      <h1>选择一个任务，或直接开始新的资料整理</h1>
      <p>
        Agent 会在隔离工作区中检索与整理文件。运行过程中你可以随时暂停、从检查点继续，或在关键歧义处作出决定。
      </p>
    </div>

    <div class="preset-grid">
      <button
        v-for="preset in presets"
        :key="preset.tag"
        type="button"
        class="preset-card"
        :disabled="busy"
        @click="runPreset(preset.goal)"
      >
        <span class="preset-tag">{{ preset.tag }}</span>
        <span class="preset-title">{{ preset.title }}</span>
        <span class="preset-action">
          <span>直接运行</span>
          <el-icon><ArrowRight /></el-icon>
        </span>
      </button>
    </div>

    <div class="empty-footer">
      <el-button id="empty-create" type="primary" @click="emit('create')">
        自定义新建任务
      </el-button>
    </div>
  </section>
</template>

<style scoped>
.empty-state {
  width: min(740px, 100%);
  margin: 48px auto;
  padding: 12px 0;
}

.empty-header h1 {
  margin: 0 0 12px;
  font-size: 24px;
  font-weight: 650;
  line-height: 1.4;
  color: var(--agentos-ink);
}

.empty-header p {
  margin: 0 0 28px;
  color: var(--agentos-muted);
  font-size: 14px;
  line-height: 1.75;
  max-width: 62ch;
}

.preset-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 24px;
}

.preset-card {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
  padding: 16px 18px;
  border: 1px solid var(--agentos-line);
  border-radius: 10px;
  background: var(--agentos-surface-alt);
  text-align: left;
  cursor: pointer;
  font: inherit;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.preset-card:hover:not(:disabled) {
  border-color: var(--agentos-accent);
  background: var(--agentos-accent-soft);
}

.preset-tag {
  padding: 2px 8px;
  border-radius: 999px;
  background: #e1edf4;
  color: var(--agentos-accent);
  font-size: 11px;
  font-weight: 600;
}

.preset-title {
  color: var(--agentos-ink);
  font-size: 13.5px;
  line-height: 1.55;
  font-weight: 500;
}

.preset-action {
  margin-top: auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--agentos-accent);
  font-weight: 550;
}

.empty-footer {
  display: flex;
  align-items: center;
  gap: 12px;
}

@media (max-width: 680px) {
  .empty-state {
    margin: 24px auto;
  }

  .preset-grid {
    grid-template-columns: 1fr;
  }
}
</style>
