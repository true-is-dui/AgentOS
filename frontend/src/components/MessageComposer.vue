<script setup lang="ts">
import { ref } from "vue";
import { ElInput, type InputInstance } from "element-plus";
import { Loading, Top } from "@element-plus/icons-vue";

defineProps<{
  inputId: string;
  submitId: string;
  label: string;
  placeholder: string;
  submitLabel: string;
  disabled?: boolean;
  ready: boolean;
  loading?: boolean;
  hideSend?: boolean;
  rows?: number;
}>();
const emit = defineEmits<{ send: [] }>();
const text = defineModel<string>({ required: true });
const input = ref<InputInstance>();

function onKey(event: Event) {
  if (!(event instanceof KeyboardEvent)) return;
  if (event.key !== "Enter" || event.shiftKey || event.isComposing || event.keyCode === 229) return;
  event.preventDefault();
  if (!event.repeat) emit("send");
}

defineExpose({ focus: () => input.value?.focus() });
</script>

<template>
  <form class="composer" @submit.prevent="emit('send')">
    <ElInput
      :id="inputId"
      ref="input"
      v-model="text"
      type="textarea"
      :aria-label="label"
      :placeholder="placeholder"
      :autosize="{ minRows: rows ?? 1, maxRows: 8 }"
      :maxlength="12000"
      :disabled="disabled"
      resize="none"
      @keydown="onKey"
    />
    <div class="toolbar">
      <slot />
      <div class="actions">
        <slot name="actions" />
        <button
          v-if="!hideSend"
          :id="submitId"
          class="send"
          type="submit"
          :disabled="!ready"
          :aria-label="submitLabel"
          :title="submitLabel + ' (Enter)，Shift + Enter 换行'"
        >
          <Loading v-if="loading" class="spin" /><Top v-else />
        </button>
      </div>
    </div>
  </form>
</template>

<style scoped>
.composer {
  padding: 15px 13px 11px;
  border: 1px solid #dedede;
  border-radius: 21px;
  background: white;
  box-shadow:
    0 2px 5px #00000006,
    0 5px 20px #00000006;
  transition:
    border-color 0.16s,
    box-shadow 0.16s;
}
.composer:focus-within {
  border-color: #bfbfbf;
  box-shadow:
    0 2px 6px #00000008,
    0 6px 24px #00000008;
}
.composer :deep(.el-textarea__inner) {
  background: transparent;
  box-shadow: none;
  padding: 0 6px;
  font-size: 16px;
  line-height: 1.65;
}
.toolbar,
.actions {
  display: flex;
  align-items: center;
  gap: 10px;
}
.toolbar {
  margin-top: 13px;
  font-size: 14px;
  color: var(--muted);
}
.actions {
  flex: none;
}
.send,
.actions :deep(.stop) {
  display: grid;
  place-items: center;
  color: white;
  background: var(--ink);
  width: 34px;
  height: 34px;
  border-radius: 50%;
}
.send:enabled:hover,
.actions :deep(.stop:enabled:hover) {
  background: #434343;
}
.send:disabled {
  opacity: 0.26;
}
.send svg {
  width: 20px;
  height: 20px;
  stroke: currentColor;
  stroke-width: 42;
}
</style>
