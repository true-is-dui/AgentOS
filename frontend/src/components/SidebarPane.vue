<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";

defineProps<{ collapsed: boolean }>();

const storageKey = "agentos.sidebar.width";
const minWidth = 220;
const viewport = ref(window.innerWidth);
const maxWidth = computed(() => Math.min(480, Math.floor(viewport.value * 0.36)));
const preferred = ref(Number(localStorage.getItem(storageKey)) || null);
const dragOffset = ref<number | null>(null);

function clamp(value: number) {
  return Math.max(minWidth, Math.min(maxWidth.value, Math.round(value)));
}

const width = computed(() =>
  clamp(preferred.value ?? Math.min(288, Math.max(236, viewport.value * 0.186))),
);

function startDrag(event: PointerEvent) {
  if (event.button !== 0 || !event.isPrimary) return;
  (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
  dragOffset.value = event.clientX - width.value;
}

function drag(event: PointerEvent) {
  if (event.isPrimary && dragOffset.value !== null) {
    preferred.value = clamp(event.clientX - dragOffset.value);
  }
}

function saveWidth() {
  dragOffset.value = null;
  if (preferred.value === null) localStorage.removeItem(storageKey);
  else localStorage.setItem(storageKey, String(preferred.value));
}

function resizeBy(delta: number) {
  preferred.value = clamp(width.value + delta);
  saveWidth();
}

function updateViewport() {
  viewport.value = window.innerWidth;
}

onMounted(() => window.addEventListener("resize", updateViewport));
onUnmounted(() => window.removeEventListener("resize", updateViewport));
</script>

<template>
  <aside
    class="navigation"
    aria-label="任务导航"
    :inert="collapsed"
    :class="{ collapsed, dragging: dragOffset !== null }"
    :style="{ '--sidebar-width': width + 'px' }"
  >
    <slot />
    <div
      class="divider"
      role="separator"
      tabindex="0"
      aria-label="调整侧栏宽度"
      aria-orientation="vertical"
      :aria-valuemin="minWidth"
      :aria-valuemax="maxWidth"
      :aria-valuenow="width"
      title="拖动调整宽度，双击恢复默认"
      @pointerdown="startDrag"
      @pointermove="drag"
      @lostpointercapture="saveWidth"
      @dblclick="
        preferred = null;
        saveWidth();
      "
      @keydown.left.prevent="resizeBy(-12)"
      @keydown.right.prevent="resizeBy(12)"
    />
  </aside>
</template>

<style scoped>
.navigation {
  position: relative;
  z-index: 2;
  flex: none;
  width: var(--sidebar-width);
  border-right: 1px solid var(--line);
  transition:
    margin-left 180ms cubic-bezier(0.2, 0.7, 0.2, 1),
    visibility 0s;
}
.collapsed {
  margin-left: calc(-1 * var(--sidebar-width));
  visibility: hidden;
  transition-delay: 0s, 180ms;
}
.divider {
  position: absolute;
  inset: 0 -5px 0 auto;
  width: 10px;
  cursor: col-resize;
  touch-action: none;
  user-select: none;
}
.divider::after {
  content: "";
  position: absolute;
  inset: 0 4px;
  background: var(--muted);
  opacity: 0;
  transition: opacity 120ms;
}
.divider:hover::after,
.dragging .divider::after,
.divider:focus-visible::after {
  opacity: 0.55;
}
.dragging {
  user-select: none;
}
</style>
