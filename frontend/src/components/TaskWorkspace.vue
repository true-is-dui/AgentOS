<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from "vue";
import { Bottom, Loading, Warning } from "@element-plus/icons-vue";
import TaskMarkdown from "./TaskMarkdown.vue";
import CopyResult from "./CopyResult.vue";
import QuestionPanel from "./QuestionPanel.vue";
import ConversationComposer from "./ConversationComposer.vue";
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
  onSend: (text: string, resume: boolean) => Promise<boolean>;
}>();

const emit = defineEmits<{
  stop: [];
  answer: [payload: { interruptId: string; answer: string }];
  preview: [file: WorkspaceFile];
}>();
const timeline = computed(() => buildTimeline(props.task));
const activeWork = computed(() =>
  describeActiveWork(props.task.status, timeline.value.at(-1)?.events ?? []),
);
const streamingHtml = computed(() => renderMarkdown(props.streamingText));

const scroll = ref<HTMLElement>();
const content = ref<HTMLElement>();
const following = ref(true);
const showJump = ref(false);

function onScroll() {
  const node = scroll.value;
  if (!node) return;
  const remaining = node.scrollHeight - node.scrollTop - node.clientHeight;
  following.value = remaining <= 32;
  showJump.value = remaining > 72;
}

function jumpToLatest() {
  const node = scroll.value;
  if (node) node.scrollTop = node.scrollHeight;
  following.value = true;
  showJump.value = false;
}

// 阅读历史步骤时保持当前位置。内容流式增加或输入框变高时，只有停在底部才跟随。
const observer = new ResizeObserver(() => {
  if (!scroll.value?.clientHeight) return;
  if (following.value) jumpToLatest();
  else onScroll();
});
onMounted(() => {
  if (content.value) observer.observe(content.value);
  if (scroll.value) observer.observe(scroll.value);
  const result = content.value?.querySelector(".turn:last-of-type .result");
  if (result && scroll.value && result.clientHeight > scroll.value.clientHeight - 50) {
    result.scrollIntoView({ block: "start" });
    onScroll();
  } else jumpToLatest();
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
        <div ref="content" id="messages" class="measure">
          <article
            v-for="turn in timeline"
            :key="turn.turn_no"
            class="turn"
            :data-turn="turn.turn_no"
          >
            <p
              :id="turn.turn_no === 1 ? 'task-goal' : undefined"
              class="user"
              :title="formatTime(turn.started_at, true)"
            >
              {{ turn.goal }}
            </p>
            <div
              v-if="turn.entries.length"
              class="history"
              :id="turn.turn_no === 1 ? 'steer-history' : undefined"
            >
              <template v-for="entry in turn.entries" :key="entry.key">
                <ToolSteps
                  v-if="entry.kind === 'tools'"
                  :steps="entry.steps"
                  @inspect="following = false"
                />
                <div v-else-if="entry.kind === 'control'" class="control">
                  {{ entry.label }}
                  <time :datetime="entry.time">{{ formatTime(entry.time) }}</time>
                </div>
                <div v-else-if="entry.kind === 'steer'" class="request">
                  <p class="user">{{ entry.steer.text }}</p>
                  <div class="receipt">
                    <time>已接收 {{ formatTime(entry.steer.received_at) }}</time>
                    <time v-if="entry.steer.applied_at"
                      >已生效 {{ formatTime(entry.steer.applied_at) }}</time
                    >
                    <span v-else class="pending">待生效</span>
                  </div>
                </div>
                <p v-else-if="entry.kind === 'user'" class="user">{{ entry.text }}</p>
                <TaskMarkdown
                  v-else
                  :source="entry.text"
                  :task-id="task.id"
                  :files="task.files"
                  @preview="emit('preview', $event)"
                />
              </template>
            </div>
            <section v-if="turn.result || turn.reports.length || turn.updates.length" class="result">
              <TaskMarkdown
                v-if="turn.result"
                :source="turn.result"
                :task-id="task.id"
                :files="task.files"
                @preview="emit('preview', $event)"
              />
              <div v-if="turn.updates.length" class="report-updates">
                <button
                  v-for="{ file, latest } in turn.updates"
                  :key="file.path"
                  @click="emit('preview', file)"
                >
                  {{ file.path.slice("reports/".length) }} 已于第 {{ latest }} 轮更新
                  <span>查看当前版本</span>
                </button>
              </div>
              <div v-if="turn.reports.length" class="report-list">
                <FileRow
                  v-for="file in turn.reports"
                  :key="file.path"
                  :file="file"
                  :task-id="task.id"
                  report
                  @preview="emit('preview', $event)"
                />
              </div>
              <CopyResult v-if="turn.result" :text="turn.result" />
            </section>
          </article>
          <div v-if="streamingHtml" class="md-prose" v-html="streamingHtml" />
          <div v-if="activeWork && !streamingHtml" class="live" role="status">
            <Loading class="spin" />{{ activeWork }}
          </div>
          <div v-if="task.status === 'stopped' && task.checkpoint_id" class="live" role="status">
            <span :title="task.checkpoint_id">检查点 {{ shortId(task.checkpoint_id) }}</span>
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
      </div>
      <button
        v-if="showJump"
        class="btn jump"
        @click="jumpToLatest"
        :title="task.question ? '查看待确认问题' : '回到最新消息'"
        :aria-label="task.question ? '查看待确认问题' : '回到最新消息'"
      >
        <Bottom /><span v-if="task.question">查看待确认问题</span>
      </button>
    </div>
    <p v-if="!task.provider || !task.model" class="measure legacy">
      这条历史会话没有记录原模型，仅供查看。请新建会话。
    </p>
    <ConversationComposer
      v-else
      class="measure dock"
      :task-id="task.id"
      :status="task.status"
      :busy="busy"
      :on-send="onSend"
      @sent="afterSend"
      @stop="emit('stop')"
    />
  </section>
</template>

<style scoped>
#task-view {
  min-height: 0;
  flex: 1;
  display: flex;
  flex-direction: column;
  --gutter: clamp(18px, 5vw, 60px);
}
.measure {
  width: min(790px, 100% - var(--gutter) * 2);
  margin-inline: auto;
}
.thread {
  flex: 1;
  min-height: 0;
  position: relative;
}
.scroll {
  height: 100%;
  overflow-y: auto;
  overscroll-behavior: contain;
}
#messages {
  padding-block: 26px 34px;
  font-size: 15px;
  line-height: 1.75;
  overflow-wrap: anywhere;
}
#messages > * + *,
.turn > * + * {
  margin-top: 23px;
}
.history > * + * {
  margin-top: 15px;
}
.history > .step + .step {
  margin-top: 0;
}
.history > .step {
  margin-top: 5px;
}
.history > .user,
.history > .request {
  margin-block: 23px;
}
.user {
  width: fit-content;
  max-width: 83%;
  margin-left: auto;
  padding: 10px 17px;
  background: #f2f2f2;
  border-radius: 19px;
  white-space: pre-wrap;
}
.control {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--muted);
  font-size: 13px;
  margin-block: 20px;
}
.control::before,
.control::after {
  content: "";
  flex: 1;
  height: 1px;
  background: var(--line);
}
.control time,
.receipt {
  font-variant-numeric: tabular-nums;
  font-size: 12px;
}
.receipt {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin: 5px 5px 0 0;
  font-size: 12px;
  color: var(--muted);
}
.pending {
  color: var(--amber);
}
.live,
#task-error {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--muted);
  font-size: 14px;
}
.live span {
  font-size: 12px;
  padding-left: 6px;
}
#task-error {
  color: var(--danger);
  white-space: pre-wrap;
}
.result {
  scroll-margin-top: 15px;
}
.result > * + * {
  margin-top: 18px;
}
.report-updates {
  display: grid;
  justify-items: start;
  gap: 5px;
  font-size: 13px;
  color: var(--muted);
}
.report-updates button {
  text-align: left;
}
.report-updates span {
  color: var(--accent);
  margin-left: 6px;
}
.report-updates button:hover span {
  text-decoration: underline;
}
.report-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(270px, 100%), 1fr));
  gap: 10px;
}
.jump {
  position: absolute;
  bottom: 13px;
  right: max(12px, (100% - 910px) / 2);
  border-radius: 22px;
  padding-inline: 9px;
  box-shadow: 0 2px 8px #0001;
  font-size: 13px;
}

.legacy {
  color: var(--muted);
  text-align: center;
  margin-bottom: 24px;
  font-size: 13px;
}
.dock {
  margin-block: 4px 24px;
}
</style>
