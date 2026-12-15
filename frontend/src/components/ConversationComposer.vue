<script setup lang="ts">
import { computed } from "vue";
import { useSteerDraft } from "@/composables/useSteerDraft";
import { VideoPlay } from "@element-plus/icons-vue";
import MessageComposer from "./MessageComposer.vue";
import type { TaskStatus } from "@/types/api";

const props = defineProps<{
  taskId: string;
  status: TaskStatus;
  busy: boolean;
  onSend: (text: string) => Promise<boolean>;
}>();
const emit = defineEmits<{ sent: []; stop: []; continue: [] }>();
const text = useSteerDraft(props.taskId);

const completed = computed(() => props.status === "completed");
const canStop = computed(() => ["running", "stopping"].includes(props.status));
const canResume = computed(() => ["stopped", "failed"].includes(props.status));
const hint = computed(() => {
  switch (props.status) {
    case "completed":
      return "Shift + Enter 换行";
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
  if (!draft.trim() || props.busy) return;
  if (await props.onSend(draft.trim())) {
    if (text.value === draft) text.value = "";
    emit("sent");
  }
}
</script>

<template>
  <MessageComposer
    v-model="text"
    :input-id="completed ? 'follow-up-text' : 'steer-text'"
    :submit-id="completed ? 'follow-up-submit' : 'steer-submit'"
    :label="completed ? '继续对话' : '追加要求'"
    :placeholder="completed ? '继续追问，或交代下一个任务' : '追加要求或调整任务范围'"
    :submit-label="completed ? '发送' : '发送要求'"
    :ready="!busy && !!text.trim()"
    :hide-send="(canStop || canResume) && !text.trim()"
    @send="send"
  >
    <span id="steer-hint">{{ hint }}</span>
    <template #actions>
      <button
        v-if="canStop"
        id="stop-task"
        class="stop"
        :class="{ secondary: text.trim() }"
        type="button"
        title="停止运行"
        aria-label="停止运行"
        :disabled="busy || status === 'stopping'"
        @click="emit('stop')"
      >
        <i />
      </button>
      <button
        v-if="canResume"
        id="continue-task"
        class="btn"
        :class="{ primary: !text.trim() }"
        type="button"
        :disabled="busy"
        @click="emit('continue')"
      >
        <VideoPlay />{{ status === "failed" ? "重试" : "继续运行" }}
      </button>
    </template>
  </MessageComposer>
</template>

<style scoped>
#steer-hint {
  margin: 0 auto 0 6px;
}
.stop.secondary {
  color: var(--ink);
  background: var(--hover);
}
.stop.secondary:enabled:hover {
  color: white;
}
#stop-task i {
  width: 11px;
  height: 11px;
  background: currentColor;
  border-radius: 2px;
}
#continue-task {
  border-radius: 20px;
  min-height: 34px;
  padding-inline: 13px;
}
</style>
