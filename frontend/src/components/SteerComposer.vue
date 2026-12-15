<script setup lang="ts">
import { computed } from "vue";
import { useSteerDraft } from "@/composables/useSteerDraft";
import { Top } from "@element-plus/icons-vue";
import { ElInput } from "element-plus";
import type { TaskStatus } from "@/types/api";

const props = defineProps<{
  taskId: string;
  status: TaskStatus;
  busy: boolean;
  onSteer: (text: string) => Promise<boolean>;
}>();
const emit = defineEmits<{ sent: [] }>();
const text = useSteerDraft(props.taskId);

const hint = computed(() => {
  switch (props.status) {
    case "running":
      return "下一次模型决策前生效";
    case "waiting":
      return "回答上方问题后生效";
    case "failed":
      return "重试后生效";
    default:
      return "继续运行后生效";
  }
});

async function send() {
  const draft = text.value;
  if (!draft.trim() || props.busy || props.status === "completed") return;
  if (await props.onSteer(draft.trim())) {
    if (text.value === draft) text.value = "";
    emit("sent");
  }
}
</script>

<template>
  <form
    class="composer"
    @submit.prevent="send"
    @keydown.ctrl.enter.prevent="send"
    @keydown.meta.enter.prevent="send"
  >
    <div class="field">
      <ElInput
        id="steer-text"
        v-model="text"
        type="textarea"
        aria-label="追加要求"
        aria-describedby="steer-hint"
        :autosize="{ minRows: 1, maxRows: 5 }"
        :maxlength="12000"
        resize="none"
        placeholder="追加要求或修改任务范围…"
      />
      <button
        id="steer-submit"
        class="btn primary"
        type="submit"
        :disabled="busy || !text.trim()"
        aria-label="发送要求"
        title="发送要求"
      >
        <Top />
      </button>
    </div>
    <div id="steer-hint">
      <span>{{ hint }}</span>
      <span>Ctrl / ⌘ + Enter 发送</span>
    </div>
  </form>
</template>

<style scoped>
.composer {
  padding-block: 12px max(17px, env(safe-area-inset-bottom));
}
.field {
  border-radius: 15px;
  padding: 10px 11px 10px 16px;
  border: 1px solid #d6d9e2;
  display: flex;
  align-items: flex-end;
  gap: 10px;
  box-shadow: 0 3px 12px #1c21410a;
  transition:
    border-color 0.15s,
    box-shadow 0.15s;
}
.field:focus-within {
  border-color: #948bec;
  box-shadow: var(--ring);
}
.field :deep(.el-textarea__inner) {
  padding: 6px 0;
  font-size: 15px;
  line-height: 22px;
  box-shadow: none;
  background: none;
}
button.btn {
  width: 34px;
  min-height: 34px;
  padding: 0;
  border-radius: 10px;
}
button svg {
  width: 20px;
  height: 20px;
}
button:disabled {
  background: var(--hover);
  color: var(--muted);
  opacity: 1;
  box-shadow: none;
}
#steer-hint {
  display: flex;
  justify-content: space-between;
  color: var(--muted);
  margin: 7px 5px 0;
  font-size: 12px;
}
@media (max-width: 620px) {
  .composer {
    padding-block: 8px max(10px, env(safe-area-inset-bottom));
  }
  .field {
    padding: 7px 8px 7px 12px;
  }
  .field :deep(.el-textarea__inner) {
    font-size: 16px;
  }
  #steer-hint span + span {
    display: none;
  }
}
</style>
