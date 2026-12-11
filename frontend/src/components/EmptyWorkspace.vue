<script setup lang="ts">
import { ArrowRight, DocumentChecked, Search } from "@element-plus/icons-vue";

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
    key: "full",
    tag: "完整演示",
    icon: DocumentChecked,
    title: "资料整理、范围确认与报告生成",
    desc: "演示检索资料、遇到清理歧义触发确认、运行中追加要求、安全停止与检查点恢复，并产出 Markdown 与 PDF 报告。",
    goal: () => props.demoPrompt,
  },
  {
    key: "readonly",
    tag: "只读检索",
    icon: Search,
    title: "快速检索并总结工作区说明",
    desc: "仅检索包含“预约”的内容并总结 README.md，不触发不必要提问，也不修改任何工作区文件。",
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
      <h1>可控 Agent 运行工作台</h1>
      <p>
        每个任务在独立工作区中运行。过程中可以实时观察执行步骤，并在安全边界暂停恢复、动态追加要求，或在关键歧义处作出决定。
      </p>
    </div>

    <div class="preset-grid">
      <button
        v-for="preset in presets"
        :key="preset.key"
        type="button"
        class="preset-card"
        :disabled="busy"
        @click="runPreset(preset.goal)"
      >
        <div class="preset-top">
          <span class="preset-icon">
            <el-icon><component :is="preset.icon" /></el-icon>
          </span>
          <span class="preset-tag">{{ preset.tag }}</span>
        </div>
        <strong class="preset-title">{{ preset.title }}</strong>
        <p class="preset-desc">{{ preset.desc }}</p>
        <span class="preset-action">
          <span>立即运行</span>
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
  width: min(760px, 100%);
  margin: 56px auto;
  padding: 0 8px;
}

.empty-header h1 {
  margin: 0 0 10px;
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.35;
  color: var(--agentos-ink);
}

.empty-header p {
  margin: 0 0 28px;
  color: var(--agentos-muted);
  font-size: 14.5px;
  line-height: 1.7;
  max-width: 64ch;
}

.preset-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 24px;
}

.preset-card {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
  padding: 18px 20px;
  border: 1px solid var(--agentos-line);
  border-radius: 12px;
  background: var(--agentos-panel);
  text-align: left;
  cursor: pointer;
  font: inherit;
  transition: border-color 0.16s ease, background-color 0.16s ease, box-shadow 0.16s ease;
}

.preset-card:hover:not(:disabled) {
  border-color: var(--agentos-accent);
  background: #ffffff;
  box-shadow: 0 4px 16px rgba(15, 76, 129, 0.08);
}

.preset-top {
  display: flex;
  align-items: center;
  gap: 8px;
}

.preset-icon {
  width: 28px;
  height: 28px;
  border-radius: 7px;
  display: grid;
  place-items: center;
  background: var(--agentos-accent-soft);
  color: var(--agentos-accent);
  font-size: 15px;
}

.preset-tag {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--agentos-accent);
}

.preset-title {
  color: var(--agentos-ink);
  font-size: 14.5px;
  font-weight: 650;
  line-height: 1.45;
}

.preset-desc {
  margin: 0;
  color: var(--agentos-muted);
  font-size: 13px;
  line-height: 1.65;
}

.preset-action {
  margin-top: auto;
  padding-top: 4px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12.5px;
  color: var(--agentos-accent);
  font-weight: 600;
}

.empty-footer {
  display: flex;
  align-items: center;
  gap: 12px;
}
</style>
