<script setup lang="ts">
import type { TaskStatus } from "@/types/api";

defineProps<{ status: TaskStatus }>();
</script>

<template>
  <svg
    class="status-icon"
    :class="status"
    viewBox="0 0 20 20"
    aria-hidden="true"
    fill="none"
    stroke="currentColor"
    stroke-linejoin="round"
    stroke-linecap="round"
    stroke-width="1.75"
  >
    <template v-if="status === 'running' || status === 'stopping'">
      <circle cx="10" cy="10" r="8" opacity=".24" />
      <path class="spin" d="M10 2a8 8 0 0 1 8 8" />
    </template>
    <template v-else>
      <circle cx="10" cy="10" r="8" />
      <path v-if="status === 'completed'" d="m6.5 10 2.3 2.4 4.8-5" />
      <path v-else-if="status === 'stopped'" d="M8 7v6m4-6v6" />
      <path
        v-else-if="status === 'waiting'"
        d="M7.6 7.7C8 4.8 13 5 12.5 8c-.2 1.3-2.5 1.3-2.5 3.1m0 2.8v.1"
      />
      <path v-else d="M10 6v5m0 2.7v.1" />
    </template>
  </svg>
</template>

<style scoped>
.status-icon {
  width: 17px;
  height: 17px;
}
.completed {
  color: var(--success);
}
.waiting,
.stopping {
  color: var(--amber);
}
.stopped {
  color: var(--muted);
}
.failed {
  color: var(--danger);
}
.running {
  color: var(--accent);
}
</style>
