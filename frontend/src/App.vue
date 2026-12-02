<script setup lang="ts">
import { ref } from "vue";

const ready = ref(true);
</script>

<template>
  <div class="shell-placeholder">
    <el-card shadow="never">
      <template #header>
        <div class="shell-header">
          <strong>AgentOS · 运行操作台</strong>
          <el-tag type="primary" effect="light">Vue 3 + Element Plus</el-tag>
        </div>
      </template>
      <el-alert
        v-if="ready"
        title="Vue 前端工程骨架已就绪"
        description="后续将分步接入后端接口并迁移任务列表、运行控制与工作区预览界面。"
        type="info"
        show-icon
        :closable="false"
      />
    </el-card>
  </div>
</template>

<style scoped>
.shell-placeholder {
  max-width: 720px;
  margin: 48px auto;
  padding: 0 16px;
}

.shell-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
</style>
