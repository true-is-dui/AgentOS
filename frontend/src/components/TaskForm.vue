<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { ElOption, ElSelect } from "element-plus";
import { Back, Document, FolderOpened, RefreshLeft, Search } from "@element-plus/icons-vue";
import MessageComposer from "./MessageComposer.vue";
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
const input = ref<InstanceType<typeof MessageComposer>>();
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
}

onMounted(focus);
defineExpose({ focus });
</script>

<template>
  <section id="new-task-view" aria-labelledby="create-title" @keydown="handleKeydown">
    <button
      v-if="canCancel"
      class="back"
      :disabled="busy"
      @click="emit('cancel')"
      title="返回原任务 (Esc)"
    >
      <Back />返回原任务
    </button>
    <div class="start">
      <h1 id="create-title">要处理什么任务？</h1>
      <MessageComposer
        ref="input"
        v-model="goal"
        input-id="goal-input"
        submit-id="create-submit"
        label="任务目标"
        submit-label="开始运行"
        placeholder="描述你想完成的任务"
        :ready="ready"
        :loading="busy"
        :disabled="busy"
        :rows="2"
        @update:model-value="previous = undefined"
        @send="submit"
      >
        <span class="project" title="每个任务使用独立的项目资料副本"
          ><FolderOpened />校园设备借用系统</span
        >
        <ElSelect
          id="model-choice"
          v-model="selected"
          aria-label="运行模型"
          :disabled="busy || !config?.choices.length"
          :placeholder="config ? '无可用模型' : '正在读取模型…'"
          @change="focus"
          @visible-change="choosing = $event"
        >
          <template #label="{ label }">{{ choice?.model ?? label }}</template>
          <ElOption
            v-for="model in config?.choices"
            :key="modelId(model)"
            :label="modelId(model)"
            :value="modelId(model)"
          />
        </ElSelect>
      </MessageComposer>
      <div class="examples">
        <button
          id="use-demo"
          :disabled="busy || !config"
          @click="config && useExample(config.demo_prompt)"
        >
          <Document />整理并生成报告
        </button>
        <button :disabled="busy" @click="useExample(readOnlyGoal)"><Search />只读检索</button>
        <button v-if="previous !== undefined" :disabled="busy" @click="undoExample">
          <RefreshLeft />撤销
        </button>
      </div>
      <p v-if="config && !config.choices.length" class="error" role="alert">
        没有可用模型。请在服务端配置 OpenAI 或 DeepSeek 密钥并重启服务。
      </p>
      <p v-else-if="selected && !choice" class="error" role="alert">原模型已不可用，请重新选择。</p>
      <p v-if="error" id="create-error" class="error" role="alert">{{ error }}</p>
    </div>
  </section>
</template>

<style scoped>
#new-task-view {
  flex: 1;
  overflow: auto;
  position: relative;
  display: flex;
  padding: 65px 24px max(60px, 15vh);
}
.start {
  width: min(100%, 750px);
  min-width: 0;
  margin: auto;
}
h1 {
  font-size: 28px;
  letter-spacing: -0.02em;
  font-weight: 600;
  text-align: center;
  margin-bottom: 25px;
}
.project,
button,
.examples {
  display: flex;
  align-items: center;
  gap: 7px;
}
.project {
  margin: 0 auto 0 5px;
  white-space: nowrap;
}

.el-select {
  width: auto;
  min-width: 0;
  max-width: 48%;
}
.el-select :deep(.el-select__wrapper) {
  padding: 0 8px;
  font-size: 13px;
  background: transparent;
  box-shadow: none;
  gap: 6px;
}
.el-select :deep(.el-select__placeholder) {
  position: static;
  transform: none;
  width: auto;
  color: var(--muted);
}
.el-select :deep(.el-select__input-wrapper) {
  position: absolute;
}
.el-select :deep(.el-select__wrapper:hover),
.el-select :deep(.is-focused),
button:enabled:hover {
  background: var(--rail);
  color: var(--ink);
}
.examples {
  justify-content: center;
  margin-top: 15px;
  flex-wrap: wrap;
}
button {
  padding: 7px 10px;
  border-radius: 9px;
  color: var(--muted);
  font-size: 14px;
}
.back {
  position: absolute;
  left: 16px;
  top: 14px;
}
.error {
  margin: 15px 0;
  color: var(--danger);
  text-align: center;
}
@media (max-width: 620px) {
  #new-task-view {
    padding-inline: 12px;
  }
  .project {
    display: none;
  }
  .el-select {
    margin-right: auto;
    max-width: 75%;
  }
}
</style>
