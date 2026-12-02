<script setup lang="ts">
defineEmits<{
  create: [];
}>();
</script>

<template>
  <section id="empty-state" class="empty-state">
    <div class="empty-symbol" aria-hidden="true">
      <span />
      <span />
      <span />
    </div>
    <h1>开始你的第一个任务</h1>
    <p>
      从项目资料整理开始。运行时可以追加要求，在关键歧义处回答问题，也可以停止后继续完成。
    </p>
    <el-button id="empty-create" type="primary" size="large" @click="$emit('create')">
      创建资料整理任务
    </el-button>
    <div class="empty-capabilities">
      <span>检索与整理资料</span>
      <span>控制执行过程</span>
      <span>生成 Markdown / PDF</span>
    </div>
  </section>
</template>

<style scoped>
.empty-state {
  max-width: 580px;
  margin: 100px auto;
  padding: 24px 0;
}

.empty-symbol {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 7px;
  margin-bottom: 35px;
}

.empty-symbol span {
  display: block;
  width: 52px;
  height: 8px;
  border-radius: 2px;
  background: #c8d9f3;
}

.empty-symbol span:nth-child(2) {
  width: 36px;
  background: #7fa7e2;
}

.empty-symbol span:nth-child(3) {
  width: 21px;
  background: var(--agentos-accent);
}

.empty-state h1 {
  margin: 0 0 17px;
  font-size: clamp(24px, 2.25vw, 32px);
  font-weight: 650;
  max-width: 430px;
  line-height: 1.5;
}

.empty-state p {
  color: var(--agentos-muted);
  line-height: 1.9;
  max-width: 430px;
  margin: 0 0 28px;
}

.empty-capabilities {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 20px;
  margin-top: 42px;
  color: var(--agentos-muted);
  font-size: 12px;
}

.empty-capabilities span {
  border-top: 2px solid #dce6f5;
  padding-top: 9px;
}

@media (max-width: 950px) {
  .empty-state {
    margin: 50px auto;
  }
}

@media (max-width: 620px) {
  .empty-state {
    margin: 35px auto;
  }

  .empty-state h1 {
    font-size: 26px;
  }

  .empty-capabilities {
    gap: 14px;
  }
}
</style>
