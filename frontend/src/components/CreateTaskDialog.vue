<script setup lang="ts">
import { nextTick, ref, watch } from "vue";
import type { InputInstance } from "element-plus";

const props = defineProps<{
  visible: boolean;
  demoPrompt: string;
  configured: boolean;
  busy: boolean;
  error: string | null;
}>();

const emit = defineEmits<{
  "update:visible": [value: boolean];
  submit: [goal: string];
}>();

const goal = ref("");
const inputRef = ref<InputInstance>();

watch(
  () => props.visible,
  async (open) => {
    if (open) {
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
  if (!trimmed || !props.configured || props.busy) return;
  emit("submit", trimmed);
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
    width="min(600px, calc(100vw - 30px))"
    destroy-on-close
    @update:model-value="emit('update:visible', $event)"
  >
    <p class="dialog-note">使用全新的隔离资料副本开始，可反复演示。</p>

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
      <el-form-item label="希望 Agent 完成什么？">
        <el-input
          id="goal-input"
          ref="inputRef"
          v-model="goal"
          type="textarea"
          :rows="7"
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
          :disabled="!configured || busy || !goal.trim()"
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
  margin: 0 0 16px;
  font-size: 12px;
  color: var(--agentos-muted);
}

.dialog-error {
  margin-bottom: 16px;
}

.dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>
