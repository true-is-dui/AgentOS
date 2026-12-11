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
      <span class="question-badge">执行已暂停 · 等待回答</span>
    </div>

    <p id="question-text" class="question-text">{{ question.question }}</p>

    <div class="option-list" role="radiogroup" aria-labelledby="question-title">
      <label
        v-for="option in question.options"
        :key="option"
        class="option-row"
        :class="{ checked: selectedOption === option && !customAnswer.trim() }"
      >
        <input
          v-model="selectedOption"
          type="radio"
          name="ask-user-option"
          :value="option"
          class="option-radio"
          @change="customAnswer = ''"
        />
        <span class="option-copy">{{ option }}</span>
        <span v-if="option === question.recommended" class="recommended-pill">推荐</span>
      </label>
    </div>

    <div class="custom-box">
      <label for="custom-answer" class="custom-label">或输入自定义决定</label>
      <el-input
        id="custom-answer"
        v-model="customAnswer"
        type="textarea"
        :rows="2"
        :maxlength="8000"
        resize="none"
        placeholder="填写自定义清理范围或执行要求（Ctrl/⌘ + Enter 提交）"
        @keydown="handleKeydown"
      />
    </div>

    <div class="question-actions">
      <span class="question-tip">提交后将从当前检查点继续执行</span>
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
  </section>
</template>

<style scoped>
.question-card {
  border: 1px solid var(--agentos-waiting-border);
  border-radius: 12px;
  background: var(--agentos-waiting-soft);
  padding: 18px 20px;
  box-shadow: 0 6px 20px rgba(180, 83, 9, 0.08);
}

.question-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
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
  background: #d97706;
}

.question-head h2 {
  margin: 0;
  font-size: 14px;
  font-weight: 650;
  color: #78350f;
}

.question-badge {
  font-size: 11.5px;
  font-weight: 550;
  padding: 2px 8px;
  border-radius: 999px;
  background: #fef3c7;
  color: #92400e;
}

.question-text {
  margin: 0 0 14px;
  font-size: 14.5px;
  line-height: 1.7;
  color: var(--agentos-ink);
  white-space: pre-wrap;
}

.option-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 14px;
}

.option-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 13px;
  border: 1px solid #ead4aa;
  border-radius: 9px;
  background: #ffffff;
  cursor: pointer;
  transition: border-color 0.14s ease, background-color 0.14s ease;
}

.option-row:hover {
  border-color: var(--agentos-accent);
}

.option-row.checked {
  border-color: var(--agentos-accent);
  background: var(--agentos-accent-soft);
}

.option-radio {
  margin: 3px 0 0;
  accent-color: var(--agentos-accent);
  flex-shrink: 0;
}

.option-copy {
  flex: 1;
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--agentos-ink);
}

.recommended-pill {
  flex-shrink: 0;
  font-size: 11px;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: 999px;
  background: #fef3c7;
  color: #92400e;
}

.custom-box {
  margin-bottom: 14px;
}

.custom-label {
  display: block;
  margin-bottom: 6px;
  font-size: 12px;
  font-weight: 550;
  color: #78350f;
}

.question-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.question-tip {
  font-size: 12px;
  color: #92400e;
}
</style>
