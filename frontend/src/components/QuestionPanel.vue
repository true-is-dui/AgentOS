<script setup lang="ts">
import { ref, watch } from "vue";
import type { TaskQuestion } from "@/types/api";

const props = defineProps<{
  question: TaskQuestion;
  busy: boolean;
}>();

const emit = defineEmits<{
  submit: [payload: { interruptId: string; answer: string }];
  validationError: [message: string];
}>();

const selectedOption = ref("");
const customAnswer = ref("");

watch(
  () => props.question.interrupt_id,
  () => {
    selectedOption.value = props.question.recommended || props.question.options[0] || "";
    customAnswer.value = "";
  },
  { immediate: true },
);

function handleSubmit() {
  const answer = customAnswer.value.trim() || selectedOption.value;
  if (!answer) {
    emit("validationError", "请选择候选方案，或输入自己的决定。");
    return;
  }
  emit("submit", { interruptId: props.question.interrupt_id, answer });
}

function handleKeydown(event: Event | KeyboardEvent) {
  if (event instanceof KeyboardEvent && event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    handleSubmit();
  }
}
</script>

<template>
  <section id="question-panel" class="question-card" aria-labelledby="question-title">
    <div class="question-head">
      <div class="question-title-wrap">
        <span class="question-dot" aria-hidden="true" />
        <h2 id="question-title">需要你确认执行范围</h2>
      </div>
      <el-tag type="warning" effect="light" size="small" disable-transitions>等待回答</el-tag>
    </div>

    <p id="question-text" class="question-text">{{ question.question }}</p>

    <el-form label-position="top" @submit.prevent="handleSubmit">
      <el-radio-group v-model="selectedOption" class="question-options">
        <el-radio
          v-for="option in question.options"
          :key="option"
          :value="option"
          border
          class="question-option"
        >
          <span>{{ option }}</span>
          <el-tag
            v-if="option === question.recommended"
            size="small"
            type="warning"
            effect="plain"
            disable-transitions
            class="recommended-tag"
          >
            推荐
          </el-tag>
        </el-radio>
      </el-radio-group>

      <el-form-item label="或输入自己的决定">
        <el-input
          id="custom-answer"
          v-model="customAnswer"
          type="textarea"
          :rows="2"
          :maxlength="8000"
          placeholder="说明你希望采用的范围或方案（Ctrl/⌘ + Enter 提交）"
          @keydown="handleKeydown"
        />
      </el-form-item>

      <div class="question-actions">
        <el-button
          id="answer-submit"
          type="primary"
          :disabled="busy"
          :loading="busy"
          @click="handleSubmit"
        >
          确认并继续
        </el-button>
      </div>
    </el-form>
  </section>
</template>

<style scoped>
.question-card {
  border: 1px solid #e2c792;
  border-radius: 12px;
  background: #fffcf5;
  padding: 18px 20px;
  box-shadow: 0 4px 18px rgba(145, 98, 22, 0.06);
}

.question-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.question-title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
}

.question-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #c5821c;
}

.question-head h2 {
  margin: 0;
  font-size: 14px;
  font-weight: 650;
  color: #5b3e11;
}

.question-text {
  margin: 0 0 14px;
  font-size: 14px;
  line-height: 1.75;
  color: var(--agentos-ink);
  white-space: pre-wrap;
}

.question-options {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 8px;
  width: 100%;
  margin-bottom: 14px;
}

.question-option {
  height: auto !important;
  margin-right: 0 !important;
  padding: 10px 12px !important;
  background: #ffffff;
  border-color: #dfd3bd !important;
  border-radius: 8px !important;
  white-space: normal;
  line-height: 1.55;
}

.question-option.is-checked {
  border-color: var(--agentos-accent) !important;
  background: #f5f9fc;
}

:deep(.el-radio__label) {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  white-space: normal;
  line-height: 1.55;
}

.question-actions {
  display: flex;
  justify-content: flex-end;
}
</style>
