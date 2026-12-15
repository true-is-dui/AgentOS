<script setup lang="ts">
import { computed, ref } from "vue";
import { ElInput } from "element-plus";
import { Check } from "@element-plus/icons-vue";
import type { TaskQuestion } from "@/types/api";

const props = defineProps<{ question: TaskQuestion; busy: boolean }>();
const emit = defineEmits<{ submit: [payload: { interruptId: string; answer: string }] }>();
const selected = ref(props.question.recommended);
const custom = ref("");
const answer = computed(() => selected.value || custom.value.trim());

function confirmAnswer() {
  if (!answer.value || props.busy) return;
  emit("submit", { interruptId: props.question.interrupt_id, answer: answer.value });
}
</script>

<template>
  <form
    id="question-panel"
    @submit.prevent="confirmAnswer"
    @keydown.ctrl.enter.prevent="confirmAnswer"
    @keydown.meta.enter.prevent="confirmAnswer"
  >
    <h2 id="question-text">{{ question.question }}</h2>
    <div class="options" role="radiogroup" aria-labelledby="question-text">
      <label v-for="option in question.options" :key="option">
        <input v-model="selected" type="radio" name="answer" :value="option" :disabled="busy" />
        <span>{{ option }}</span>
        <span v-if="option === question.recommended" class="recommended">推荐</span>
      </label>
      <div class="custom" :class="{ selected: !selected }">
        <input
          v-model="selected"
          type="radio"
          name="answer"
          value=""
          aria-label="使用自定义回答"
          :disabled="busy"
        />
        <ElInput
          id="custom-answer"
          v-model="custom"
          type="textarea"
          aria-label="自定义回答"
          :autosize="{ minRows: 1, maxRows: 6 }"
          :disabled="busy"
          :maxlength="12000"
          resize="none"
          placeholder="或输入自己的回答…"
          @focus="selected = ''"
          @input="selected = ''"
        />
      </div>
    </div>
    <button id="answer-submit" type="submit" class="btn primary" :disabled="!answer || busy">
      <Check />确认并继续
    </button>
  </form>
</template>

<style scoped>
form {
  margin-top: 10px;
  padding: 19px 20px;
  border: 1px solid #d9dae7;
  border-radius: 14px;
  box-shadow: 0 3px 12px #2c275007;
}
h2 {
  font-size: 16px;
  line-height: 1.65;
  font-weight: 600;
  white-space: pre-wrap;
}
.options {
  display: grid;
  gap: 5px;
  margin: 14px 0 16px;
}
label,
.custom {
  border: 1px solid transparent;
  border-radius: 8px;
  display: flex;
  align-items: flex-start;
  padding: 10px 12px;
  gap: 10px;
  font-size: 14px;
  cursor: pointer;
  line-height: 22px;
}
label:hover {
  background: var(--rail);
}
input {
  cursor: pointer;
  accent-color: var(--accent);
  width: 16px;
  height: 16px;
  margin: 3px 0;
  flex: none;
}
label:has(input:checked),
.custom.selected {
  background: #f3f2ff;
  border-color: #c6c2f8;
}
.recommended {
  margin-left: auto;
  color: var(--accent);
  font-size: 12px;
  white-space: nowrap;
}
.custom {
  border-color: var(--line);
}
.custom:focus-within {
  box-shadow: var(--ring);
  border-color: var(--accent);
}
.custom :deep(.el-textarea__inner) {
  background: transparent;
  padding: 0;
  box-shadow: none;
  line-height: 22px;
}
button {
  display: flex;
  margin-left: auto;
}
@media (max-width: 620px) {
  form {
    padding: 14px;
    margin-left: -29px;
  }
  label,
  .custom {
    padding: 9px;
    gap: 7px;
  }
  button {
    width: 100%;
  }
}
</style>
