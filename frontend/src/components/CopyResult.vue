<script setup lang="ts">
import { onUnmounted, ref } from "vue";
import { Check, CopyDocument } from "@element-plus/icons-vue";

const props = defineProps<{ text: string }>();
const state = ref<"idle" | "copied" | "failed">("idle");
let timer: number;
async function copy() {
  try {
    await navigator.clipboard.writeText(props.text);
    state.value = "copied";
  } catch {
    state.value = "failed";
  }
  clearTimeout(timer);
  timer = window.setTimeout(() => {
    state.value = "idle";
  }, 2500);
}
onUnmounted(() => clearTimeout(timer));
</script>

<template>
  <button title="复制 Markdown 文本" aria-live="polite" @click="copy">
    <Check v-if="state === 'copied'" /><CopyDocument v-else />
    {{ state === "copied" ? "已复制" : state === "failed" ? "请手动复制" : "复制结果" }}
  </button>
</template>

<style scoped>
button {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-left: auto;
  font-size: 13px;
  font-weight: 400;
  color: var(--muted);
}
button:hover {
  color: var(--accent);
}
button svg {
  width: 15px;
  height: 15px;
}
</style>
