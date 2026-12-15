<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ElInput, ElOption, ElSelect, type InputInstance } from "element-plus";
import { FolderOpened, Loading, RefreshLeft } from "@element-plus/icons-vue";
import type { AppConfig, ModelChoice } from "@/types/api";

const props = defineProps<{
  config: AppConfig | null;
  busy: boolean;
  error: string | null;
  canCancel: boolean;
}>();

const emit = defineEmits<{ submit: [goal: string, selection: ModelChoice]; cancel: [] }>();
const selected = defineModel<string>("selection");
const goal = defineModel<string>({ required: true });
const input = ref<InputInstance>();
const choosing = ref(false);
const previous = ref<string>();
const readOnlyGoal =
  "仅检索包含‘预约’的文本，阅读 README.md，用一句中文总结。无需修改文件或生成报告。";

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

const choice = computed(() =>
  props.config?.choices.find((item) => modelId(item) === selected.value),
);
const ready = computed(() => Boolean(choice.value && goal.value.trim() && !props.busy));

function focus() {
  input.value?.focus();
}

function useExample(text: string) {
  previous.value ??= goal.value;
  goal.value = text;
  focus();
}

function undoExample() {
  goal.value = previous.value ?? "";
  previous.value = undefined;
  focus();
}

function submit() {
  if (ready.value && choice.value) emit("submit", goal.value.trim(), choice.value);
}

function handleKeydown(event: KeyboardEvent) {
  if (event.isComposing || choosing.value || event.defaultPrevented) return;
  if (event.key === "Escape" && props.canCancel && !props.busy) emit("cancel");
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    submit();
  }
}

defineExpose({ focus });
</script>

<template>
  <section id="new-task-view" aria-labelledby="create-title">
    <form @submit.prevent="submit" @keydown="handleKeydown">
      <h1 id="create-title">新建任务</h1>
      <p class="source">
        <FolderOpened />校园设备借用系统
        <span>使用独立的项目资料副本</span>
      </p>
      <div class="field-heading">
        <label for="goal-input">任务目标</label>
        <div class="examples">
          <button v-if="previous !== undefined" type="button" :disabled="busy" @click="undoExample">
            <RefreshLeft />撤销
          </button>
          <span v-else>示例</span>
          <button
            id="use-demo"
            type="button"
            :disabled="busy || !config"
            @click="config && useExample(config.demo_prompt)"
          >
            整理并生成报告
          </button>
          <button type="button" :disabled="busy" @click="useExample(readOnlyGoal)">只读检索</button>
        </div>
      </div>
      <ElInput
        id="goal-input"
        ref="input"
        v-model="goal"
        type="textarea"
        :autosize="{ minRows: 5, maxRows: 10 }"
        :maxlength="12000"
        resize="none"
        :disabled="busy"
        placeholder="写下任务范围和预期结果"
        @input="previous = undefined"
      />
      <div class="controls">
        <div class="model">
          <label for="model-choice">运行模型</label>
          <ElSelect
            id="model-choice"
            v-model="selected"
            aria-label="运行模型"
            :disabled="busy || !config?.choices.length"
            :placeholder="config ? '无可用模型' : '正在读取模型…'"
            @visible-change="choosing = $event"
          >
            <ElOption
              v-for="model in config?.choices"
              :key="modelId(model)"
              :label="modelId(model)"
              :value="modelId(model)"
            />
          </ElSelect>
        </div>
        <div class="actions">
          <button
            v-if="canCancel"
            type="button"
            class="cancel"
            :disabled="busy"
            @click="emit('cancel')"
          >
            返回原任务
          </button>
          <button
            id="create-submit"
            class="btn primary"
            type="submit"
            :disabled="!ready"
            title="Ctrl / ⌘ + Enter"
          >
            <Loading v-if="busy" class="spin" />
            {{ busy ? "正在创建" : "开始运行" }}
          </button>
        </div>
      </div>
      <p v-if="config && !config.choices.length" class="error" role="alert">
        没有可用模型。请在服务端配置 OpenAI 或 DeepSeek 密钥并重启服务。
      </p>
      <p v-else-if="selected && !choice" class="error" role="alert">原模型已不可用，请重新选择。</p>
      <p v-if="error" id="create-error" class="error" role="alert">{{ error }}</p>
    </form>
  </section>
</template>

<style scoped>
section {
  flex: 1;
  overflow: auto;
  padding: 36px 5% max(40px, 15dvh);
  display: flex;
}
form {
  margin: auto;
  width: min(100%, 680px);
  min-width: 0;
}
h1 {
  font-size: 27px;
  line-height: 1.4;
  letter-spacing: -0.6px;
  font-weight: 650;
}
.source,
.field-heading,
.examples,
.controls,
.model,
.actions {
  display: flex;
  align-items: center;
}
.source {
  gap: 7px;
  margin: 12px 0 32px;
  color: var(--muted);
  font-size: 13px;
}
.source span {
  border-left: 1px solid var(--line);
  padding-left: 12px;
  margin-left: 5px;
}
label {
  font-weight: 600;
  flex: none;
}
.field-heading,
.controls {
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.field-heading {
  margin-bottom: 8px;
}
.examples {
  gap: 12px;
  color: var(--muted);
  font-size: 13px;
}
.examples button {
  color: var(--accent-dark);
  padding-block: 6px;
}
.examples button:hover {
  text-decoration: underline;
  text-underline-offset: 4px;
}
.examples svg {
  width: 14px;
  margin-right: 3px;
}
form :deep(.el-textarea__inner) {
  padding: 14px 16px;
  font-size: 15px;
  line-height: 1.75;
  border-radius: 10px;
}
form :deep(.el-textarea__inner:focus) {
  box-shadow:
    inset 0 0 0 1px #9089db,
    var(--ring);
}
.controls {
  margin-top: 20px;
  gap: 22px;
}
.model {
  gap: 14px;
  min-width: 0;
}
.el-select {
  width: 230px;
  min-width: 0;
}
.model :deep(.el-select__wrapper) {
  min-height: 36px;
  font-size: 13px;
}
.actions {
  gap: 14px;
  margin-left: auto;
}
.cancel {
  color: var(--muted);
  padding: 8px;
  border-radius: 7px;
}
.cancel:hover {
  color: var(--ink);
  background: var(--rail);
}
.primary {
  min-width: 104px;
}
.error {
  margin-top: 16px;
  color: var(--danger);
  overflow-wrap: anywhere;
}
@media (max-width: 620px) {
  section {
    padding: 30px 20px;
  }
  form {
    margin-block: 0;
  }
  h1 {
    font-size: 23px;
  }
  .source {
    flex-wrap: wrap;
    font-size: 12px;
    gap: 5px;
    margin-bottom: 24px;
  }
  .source span {
    padding-left: 8px;
    margin-left: 3px;
  }
  .examples {
    gap: 9px;
    font-size: 12px;
  }
  .model,
  .actions {
    width: 100%;
  }
  .el-select {
    flex: 1;
  }
  .actions {
    justify-content: space-between;
  }
  .primary {
    min-height: 42px;
    flex: 1;
  }
  form :deep(.el-textarea__inner) {
    font-size: 16px;
  }
}
</style>
