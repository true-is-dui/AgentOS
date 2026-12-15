<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ElInput, ElOption, ElSelect, type InputInstance } from "element-plus";
import { ArrowRight, Cpu, Document, Loading, Search, VideoPlay } from "@element-plus/icons-vue";
import type { AppConfig, ModelChoice } from "@/types/api";

const props = defineProps<{
  config: AppConfig | null;
  busy: boolean;
  error: string | null;
  inline?: boolean;
}>();

const emit = defineEmits<{ submit: [goal: string, selection: ModelChoice] }>();
const readOnlyGoal =
  "仅检索包含‘预约’的文本，阅读 README.md，用一句中文总结。无需修改文件或生成报告。";
const selected = defineModel<string>("selection");
const goal = defineModel<string>({ required: true });
const input = ref<InputInstance>();

function modelId(choice: ModelChoice) {
  return choice.provider + " / " + choice.model;
}

watch(
  () => props.config?.choices,
  (choices) => {
    if (selected.value === undefined && choices?.length) selected.value = modelId(choices[0]);
  },
  { immediate: true },
);

watch(
  () => props.config?.demo_prompt,
  (prompt) => {
    if (!props.inline && prompt && !goal.value) goal.value = prompt;
  },
  { immediate: true },
);

function focus() {
  input.value?.focus();
}

function fillDemo() {
  goal.value = props.config?.demo_prompt ?? "";
  focus();
}

const choice = computed(() =>
  props.config?.choices.find((item) => modelId(item) === selected.value),
);

function submit(text: string) {
  if (text.trim() && choice.value && !props.busy) emit("submit", text.trim(), choice.value);
}

function handleKeydown(event: Event) {
  if (
    event instanceof KeyboardEvent &&
    !event.isComposing &&
    event.key === "Enter" &&
    (event.ctrlKey || event.metaKey)
  ) {
    event.preventDefault();
    submit(goal.value);
  }
}

defineExpose({ focus });
</script>

<template>
  <form @submit.prevent="submit(goal)">
    <p class="note">每个任务使用独立的项目资料副本，文件修改只在本次任务内生效。</p>
    <div class="editor">
      <ElInput
        id="goal-input"
        ref="input"
        v-model="goal"
        type="textarea"
        aria-label="任务目标"
        :autosize="{ minRows: 4, maxRows: 8 }"
        :maxlength="12000"
        resize="none"
        :disabled="busy"
        placeholder="输入任务目标，例如检索预约需求，整理成一份 PDF 报告…"
        @keydown="handleKeydown"
      />
      <div class="form-actions">
        <ElSelect
          id="model-choice"
          v-model="selected"
          aria-label="任务模型"
          :disabled="busy || !config?.choices.length"
          :placeholder="config ? '无可用模型' : '正在读取模型…'"
        >
          <template #prefix><Cpu /></template>
          <ElOption
            v-for="model in config?.choices"
            :key="modelId(model)"
            :label="modelId(model)"
            :value="modelId(model)"
          />
        </ElSelect>
        <button
          id="create-submit"
          class="btn primary"
          type="submit"
          :disabled="!choice || busy || !goal.trim()"
          title="Ctrl / ⌘ + Enter"
        >
          {{ busy ? "正在创建" : "开始运行" }}<Loading v-if="busy" class="spin" /><ArrowRight
            v-else
          />
        </button>
      </div>
    </div>
    <p v-if="config && !config.choices.length" class="error" role="alert">
      没有可用模型。请在服务端配置 OpenAI 或 DeepSeek 密钥并重启服务。
    </p>
    <p v-else-if="selected && !choice" class="error" role="alert">原模型已不可用，请重新选择。</p>
    <p v-if="error" id="create-error" class="error" role="alert">{{ error }}</p>
    <div class="examples">
      <button id="use-demo" type="button" :disabled="busy || !config" @click="fillDemo">
        <Document />填入演示任务
      </button>
      <template v-if="inline">
        <span>直接运行</span>
        <button
          type="button"
          :disabled="busy || !choice"
          @click="submit(config?.demo_prompt ?? '')"
        >
          <VideoPlay />整理资料并生成报告
        </button>
        <button type="button" :disabled="busy || !choice" @click="submit(readOnlyGoal)">
          <Search />只读检索
        </button>
      </template>
      <button
        v-else
        type="button"
        :disabled="busy"
        @click="
          goal = readOnlyGoal;
          focus();
        "
      >
        <Search />填入只读检索任务
      </button>
    </div>
  </form>
</template>

<style scoped>
.note {
  color: var(--muted);
  margin-bottom: 20px;
}
.editor {
  border: 1px solid #d7d9e4;
  border-radius: 15px;
  box-shadow:
    0 5px 18px #29295b09,
    0 1px 3px #29295b06;
  padding: 14px;
  transition:
    box-shadow 0.15s,
    border-color 0.15s;
}
.editor:focus-within {
  border-color: #9289e9;
  box-shadow: var(--ring);
}
.editor :deep(.el-textarea__inner) {
  border: none;
  padding: 3px;
  font-size: 15px;
  line-height: 1.75;
  box-shadow: none;
  background: transparent;
}
.form-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 18px;
}
.el-select {
  min-width: 0;
  width: auto;
  max-width: 330px;
}
.el-select :deep(.el-select__wrapper) {
  box-shadow: none;
  font-size: 13px;
  padding: 4px 8px;
  background: var(--rail);
}
.el-select :deep(.el-select__wrapper:hover) {
  background: var(--hover);
}
.el-select :deep(.el-select__placeholder) {
  position: static;
  transform: none;
}
.el-select :deep(.el-select__selection) {
  flex-wrap: nowrap;
}
.el-select :deep(.el-select__input-wrapper) {
  position: absolute;
}
.error {
  margin-top: 14px;
  color: var(--danger);
  overflow-wrap: anywhere;
}
.examples,
.examples button {
  display: flex;
  align-items: center;
}
.examples {
  margin-top: 14px;
  gap: 6px 16px;
  flex-wrap: wrap;
  color: var(--muted);
  font-size: 13px;
}
.examples span {
  margin-left: auto;
}
.examples button {
  gap: 5px;
  min-height: 32px;
  color: var(--ink);
}
.examples button:hover {
  color: var(--accent);
}
.examples svg {
  color: var(--accent);
}
@media (max-width: 620px) {
  .examples {
    gap: 4px 12px;
  }
  .examples span {
    border-top: 1px solid var(--line);
    padding-top: 10px;
    width: 100%;
    margin: 5px 0 0;
  }
  .editor {
    padding: 10px;
  }
  .editor :deep(.el-textarea__inner) {
    font-size: 16px;
  }
  .form-actions {
    flex-wrap: wrap;
  }
  .form-actions .el-select {
    flex: 1 1 185px;
    max-width: 100%;
  }
  .el-select :deep(.el-select__prefix) {
    display: none;
  }
  .form-actions button {
    margin-left: auto;
    padding: 0 10px;
    font-size: 13px;
  }
}
</style>
