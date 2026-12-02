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
  <section id="question-panel" class="question-panel" aria-labelledby="question-title">
    <div class="section-title">
      <h2 id="question-title">需要你确认</h2>
      <el-tag type="warning" effect="light" size="small">等待回答</el-tag>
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
          placeholder="说明你希望采用的范围或方案"
          @keydown="handleKeydown"
        />
      </el-form-item>

      <el-button
        id="answer-submit"
        type="primary"
        :disabled="busy"
        :loading="busy"
        @click="handleSubmit"
      >
        确认并继续
      </el-button>
    </el-form>
  </section>
</template>

<style scoped>
.question-panel {
  border: 1px solid #e2c58d;
  border-left: 4px solid #d6a345;
  background: #fffaf0;
  padding: 20px;
  margin: 0 0 28px;
  border-radius: 6px;
}

.section-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 15px;
}

.section-title h2 {
  margin: 0;
  font-size: 14px;
  font-weight: 650;
}

.question-text {
  margin: 0 0 16px;
  line-height: 1.8;
  white-space: pre-wrap;
}

.question-options {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 8px;
  width: 100%;
  margin-bottom: 15px;
}

.question-option {
  height: auto !important;
  margin-right: 0 !important;
  padding: 10px 12px !important;
  background: #ffffff;
  white-space: normal;
  line-height: 1.6;
}

:deep(.el-radio__label) {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  white-space: normal;
  line-height: 1.6;
}

.recommended-tag {
  margin-left: 2px;
}

@media (max-width: 620px) {
  .question-panel {
    padding: 16px;
  }
}
</style>
