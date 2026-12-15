<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import {
  ArrowRight,
  Bottom,
  Flag,
  Operation,
  Loading,
  VideoPause,
  Warning,
} from "@element-plus/icons-vue";
import TaskMarkdown from "./TaskMarkdown.vue";
import CopyResult from "./CopyResult.vue";
import QuestionPanel from "./QuestionPanel.vue";
import SteerComposer from "./SteerComposer.vue";
import ToolSteps from "./ToolSteps.vue";
import FileRow from "./FileRow.vue";
import type { TaskDetail, WorkspaceFile } from "@/types/api";
import { describeActiveWork, formatTime, shortId } from "@/utils/format";
import { renderMarkdown } from "@/utils/markdown";
import { buildTimeline } from "@/utils/timeline";

const props = defineProps<{
  task: TaskDetail;
  streamingText: string;
  busy: boolean;
  onSteer: (text: string) => Promise<boolean>;
}>();

const emit = defineEmits<{
  answer: [payload: { interruptId: string; answer: string }];
  preview: [file: WorkspaceFile];
}>();
const timeline = computed(() => buildTimeline(props.task));
const expanded = ref(!timeline.value.result);
const historySummary = computed(() => {
  const { metrics, operations, steers } = props.task;
  return [
    metrics.model_calls && `${metrics.model_calls} 次模型调用`,
    operations.length && `${operations.length} 次文件操作`,
    steers.length && `${steers.length} 条追加要求`,
  ]
    .filter(Boolean)
    .join("，");
});
const reports = computed(() => props.task.files.filter((file) => file.path.startsWith("reports/")));
const activeWork = computed(() => describeActiveWork(props.task.status, props.task.events));
const streamingHtml = computed(() => renderMarkdown(props.streamingText));

const scroll = ref<HTMLElement>();
const content = ref<HTMLElement>();
const following = ref(true);
const showJump = ref(false);

watch(
  () => props.task.status,
  (status) => {
    if (status === "completed") {
      showJump.value = false;
      if (following.value && timeline.value.result) {
        expanded.value = false;
        nextTick(() => {
          if (scroll.value) scroll.value.scrollTop = 0;
        });
      }
    }
  },
);

function onScroll() {
  const node = scroll.value;
  if (!node) return;
  const remaining = node.scrollHeight - node.scrollTop - node.clientHeight;
  following.value = remaining <= 32;
  showJump.value = remaining > 72 && props.task.status !== "completed";
}

function jumpToLatest() {
  const node = scroll.value;
  if (node) node.scrollTop = node.scrollHeight;
  following.value = true;
  showJump.value = false;
}

// 阅读历史步骤时保持当前位置。内容流式增加或输入框变高时，只有停在底部才跟随。
const observer = new ResizeObserver(() => {
  if (following.value && props.task.status !== "completed") jumpToLatest();
  else onScroll();
});
onMounted(() => {
  if (content.value) observer.observe(content.value);
  if (scroll.value) observer.observe(scroll.value);
  if (props.task.status !== "completed") jumpToLatest();
});
onUnmounted(() => observer.disconnect());

function afterSend() {
  nextTick(jumpToLatest);
}
</script>

<template>
  <section id="task-view">
    <div class="thread">
      <div ref="scroll" class="scroll" @scroll="onScroll">
        <div ref="content" class="measure">
          <div id="messages">
            <section class="goal node">
              <Flag class="marker" />
              <h2>
                任务目标 <time>{{ formatTime(task.created_at, true) }}</time>
              </h2>
              <p id="task-goal">{{ task.goal }}</p>
              <small v-if="task.provider">{{ task.provider }} / {{ task.model }}</small>
            </section>
            <div v-if="timeline.entries.length || !timeline.result" class="node activity">
              <Operation class="marker" />
              <h2 v-if="timeline.result">
                <button class="toggle" :aria-expanded="expanded" @click="expanded = !expanded">
                  执行过程 <ArrowRight />
                  <span v-if="!expanded">{{ historySummary }}</span>
                </button>
              </h2>
              <h2 v-else>执行过程</h2>
              <div v-show="expanded || !timeline.result" id="steer-history">
                <template v-for="entry in timeline.entries" :key="entry.key">
                  <ToolSteps
                    v-if="entry.kind === 'tools'"
                    :steps="entry.steps"
                    @inspect="following = false"
                  />
                  <section v-else-if="entry.kind === 'steer'" class="request">
                    <div>
                      <strong>追加要求</strong>
                      <time>已接收 {{ formatTime(entry.steer.received_at) }}</time>
                      <time v-if="entry.steer.applied_at" class="applied"
                        >已生效 {{ formatTime(entry.steer.applied_at) }}</time
                      >
                      <span v-else class="pending">待生效</span>
                    </div>
                    <p>{{ entry.steer.text }}</p>
                  </section>
                  <p v-else-if="entry.kind === 'user'" class="request">
                    {{ entry.text }}
                  </p>
                  <TaskMarkdown
                    v-else
                    :source="entry.text"
                    :task-id="task.id"
                    :files="task.files"
                    @preview="emit('preview', $event)"
                  />
                </template>
              </div>
              <div v-if="streamingHtml" class="md-prose streaming" v-html="streamingHtml" />
              <div v-if="activeWork" class="live" role="status">
                <Loading class="spin" />{{ activeWork }}
              </div>
              <div v-if="task.status === 'stopped'" class="paused" role="status">
                <VideoPause />已停止运行
                <span v-if="task.checkpoint_id" :title="task.checkpoint_id"
                  >检查点 {{ shortId(task.checkpoint_id) }}</span
                >
              </div>
              <div v-if="task.error" id="task-error" role="alert"><Warning />{{ task.error }}</div>
              <QuestionPanel
                v-if="task.question"
                :key="task.question.interrupt_id"
                :question="task.question"
                :busy="busy"
                @submit="emit('answer', $event)"
              />
            </div>
            <section
              v-if="timeline.result || (task.status === 'completed' && reports.length)"
              class="node result"
            >
              <img class="brand-mark marker" src="@/assets/agentos.svg" alt="" />
              <h2>
                任务结果
                <CopyResult v-if="timeline.result" :text="timeline.result" />
              </h2>
              <TaskMarkdown
                v-if="timeline.result"
                :source="timeline.result"
                :task-id="task.id"
                :files="task.files"
                @preview="emit('preview', $event)"
              />
              <div v-if="reports.length" class="report-list">
                <FileRow
                  v-for="file in reports"
                  :key="file.path"
                  :file="file"
                  :task-id="task.id"
                  report
                  @preview="emit('preview', $event)"
                />
              </div>
            </section>
          </div>
        </div>
      </div>
      <button v-if="showJump" class="btn jump" @click="jumpToLatest">
        <Bottom />{{ task.question ? "查看待确认问题" : "回到最新进度" }}
      </button>
    </div>
    <SteerComposer
      v-if="task.status !== 'completed'"
      class="measure"
      :task-id="task.id"
      :status="task.status"
      :busy="busy"
      :on-steer="onSteer"
      @sent="afterSend"
    />
  </section>
</template>

<style scoped>
#task-view {
  min-height: 0;
  flex: 1;
  display: flex;
  flex-direction: column;
  --indent: 37px;
}
.thread {
  position: relative;
  flex: 1;
  min-height: 0;
}
.scroll {
  height: 100%;
  overflow-y: auto;
  overscroll-behavior: contain;
}
.measure {
  width: min(100% - clamp(40px, 6vw, 100px), 750px);
  margin-inline: auto;
}
#messages {
  padding: 34px 0 28px;
  overflow-wrap: anywhere;
}
.node {
  position: relative;
  padding-left: var(--indent);
}
.node:not(:last-child) {
  padding-bottom: 28px;
}
.node:not(:last-child)::before {
  content: "";
  position: absolute;
  top: 31px;
  bottom: 6px;
  left: 11px;
  border-left: 1px solid var(--line);
}
.marker {
  position: absolute;
  left: 1px;
  top: 1px;
  width: 21px;
  height: 21px;
  color: var(--muted);
}
.brand-mark {
  width: 23px;
  height: 23px;
  left: 0;
}
h2 {
  display: flex;
  gap: 12px;
  align-items: center;
  font-size: 16px;
  font-weight: 650;
  line-height: 24px;
  margin-bottom: 9px;
}
.toggle {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  text-align: left;
  gap: 4px 9px;
}
.toggle:hover {
  color: var(--accent);
}
.toggle svg {
  width: 14px;
  height: 14px;
  transition: transform 0.15s;
}
.toggle[aria-expanded="true"] svg {
  transform: rotate(90deg);
}
.toggle span {
  font-size: 13px;
  font-weight: 400;
  color: var(--muted);
  margin-left: 5px;
}
.activity:has(.toggle[aria-expanded="false"]) h2 {
  margin: 0;
}
time,
small {
  color: var(--muted);
  font-weight: 400;
  font-size: 12px;
}
small {
  display: none;
}
p {
  white-space: pre-wrap;
}
#task-goal {
  font-size: 15px;
  line-height: 1.8;
}
.request {
  margin: 13px 0;
  padding: 5px 0 5px 14px;
  border-left: 2px solid #8f85ed;
}
.request div {
  display: flex;
  gap: 3px 15px;
  align-items: baseline;
  flex-wrap: wrap;
  font-size: 12px;
  margin-bottom: 4px;
}
.request strong {
  color: var(--accent-dark);
  font-size: 13px;
}
.request p {
  line-height: 1.75;
}
.applied {
  color: var(--success);
}
.pending {
  color: var(--amber);
}
.md-prose {
  margin: 10px 0;
}
.md-prose:last-child {
  margin-bottom: 0;
}
.live,
.paused,
#task-error {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-top: 13px;
}
.live {
  color: var(--accent);
  font-size: 13px;
}
.paused {
  color: var(--muted);
  flex-wrap: wrap;
}
.paused span {
  font-size: 12px;
}
#task-error {
  color: var(--danger);
  align-items: baseline;
}
.report-list {
  display: grid;
  gap: 10px;
  grid-template-columns: repeat(auto-fit, minmax(min(225px, 100%), 1fr));
  margin-top: 15px;
}
.jump {
  position: absolute;
  bottom: 14px;
  left: 50%;
  translate: -50% 0;
  box-shadow: 0 2px 12px #29255712;
  border-radius: 18px;
  font-size: 13px;
}
@media (max-width: 620px) {
  #task-view {
    --indent: 29px;
  }
  #messages {
    padding-block: 22px;
  }
  .measure {
    width: calc(100% - 32px);
  }
  .toggle span {
    width: 100%;
    margin: 0;
    line-height: 1.5;
  }
  small {
    display: block;
    margin-top: 5px;
  }
  .marker {
    width: 19px;
    height: 19px;
    top: 2px;
  }
  .node:not(:last-child)::before {
    left: 10px;
  }
  .node:not(:last-child) {
    padding-bottom: 22px;
  }
  .request div {
    gap: 4px 9px;
  }
}
</style>
