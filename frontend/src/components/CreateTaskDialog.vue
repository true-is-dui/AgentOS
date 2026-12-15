<script setup lang="ts">
import type { ModelChoice } from "@/types/api";
import { nextTick, ref, watch } from "vue";
import type { InputInstance } from "element-plus";

const props = defineProps<{
  visible: boolean;
  demoPrompt: string;
  choices: ModelChoice[];
  busy: boolean;
  error: string | null;
}>();

const emit = defineEmits<{
  "update:visible": [value: boolean];
  submit: [goal: string, selection: ModelChoice];
}>();

const selected = ref(0);
const goal = ref("");
const inputRef = ref<InputInstance>();

watch(
  () => props.visible,
  async (open) => {
    if (open) {
      selected.value = 0;
      if (!goal.value && props.demoPrompt) {
        goal.value = props.demoPrompt;
      }
      await nextTick();
      inputRef.value?.focus();
    }
  },
);

watch(
  () => props.demoPrompt,
  (prompt) => {
    if (!goal.value && prompt) {
      goal.value = prompt;
    }
  },
  { immediate: true },
);

function fillDemo() {
  goal.value = props.demoPrompt;
  inputRef.value?.focus();
}

function handleSubmit() {
  const trimmed = goal.value.trim();
  const choice = props.choices[selected.value];
  if (!trimmed || !choice || props.busy) return;
  emit("submit", trimmed, choice);
}

function handleKeydown(event: Event | KeyboardEvent) {
  if (event instanceof KeyboardEvent && event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    handleSubmit();
  }
}
</script>

<template>
  <el-dialog
    :model-value="visible"
    title="新建任务"
    width="min(580px, calc(100vw - 32px))"
    destroy-on-close
    @update:model-value="emit('update:visible', $event)"
  >
    <p class="dialog-note">任务将在全新的隔离资料副本中运行，不影响其他历史记录。</p>

    <el-alert
      v-if="error"
      id="create-error"
      class="dialog-error"
      type="error"
      :title="error"
      show-icon
      :closable="false"
    />

    <el-form label-position="top" @submit.prevent="handleSubmit">
      <el-form-item label="供应商与模型（继续运行时沿用）">
        <el-select
          id="model-choice"
          v-model="selected"
          :disabled="busy || !choices.length"
          placeholder="请先在服务端配置模型密钥"
        >
          <el-option
            v-for="(choice, index) in choices"
            :key="index"
            :label="choice.provider + ' / ' + choice.model"
            :value="index"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="任务目标">
        <el-input
          id="goal-input"
          ref="inputRef"
          v-model="goal"
          type="textarea"
          :rows="6"
          :maxlength="8000"
          placeholder="描述资料整理范围和需要生成的报告"
          @keydown="handleKeydown"
        />
      </el-form-item>
    </el-form>

    <template #footer>
      <div class="dialog-actions">
        <el-button id="use-demo" @click="fillDemo">填入演示任务</el-button>
        <el-button
          id="create-submit"
          type="primary"
          :disabled="!choices[selected] || busy || !goal.trim()"
          :loading="busy"
          @click="handleSubmit"
        >
          创建并运行
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
.dialog-note {
  margin: 0 0 14px;
  font-size: 12.5px;
  color: var(--agentos-muted);
}

.dialog-error {
  margin-bottom: 14px;
}

.dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>
