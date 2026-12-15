<template>
  <section id="empty-state">
    <div class="start">
      <svg class="folders" viewBox="0 0 178 108" fill="none" aria-hidden="true">
        <path stroke="#d0d0e5" stroke-dasharray="3 4" d="M2 68 81 26l93 49M6 43l88 49 79-43" />
        <path fill="#efeffa" d="m31 78 59-29 68 32-59 27z" />
        <path fill="#463bc3" d="M44 27q0-6 6-3l15 7 7 10 37 18v42L44 70z" />
        <path fill="#e1defe" stroke="#a6a0ec" d="M54 20 109 46v47L54 67z" />
        <path fill="#f2f1ff" stroke="#a6a0ec" d="M66 15 121 41v47L66 62z" />
        <path fill="#fff" stroke="#a6a0ec" d="m79 4 43 20 12 18v40L79 55z" />
        <path fill="#cbc6ff" d="M122 24v12l12 6z" />
        <path stroke="#9991ee" stroke-width="2.5" d="m87 20 23 11M87 28l35 17M87 36l31 15" />
        <path fill="#6960e8" d="m44 70 65 32 36-22-65-33z" />
        <path fill="#837af8" d="M44 70 62 38q2-4 6-2l57 28q4 2 2 6l-18 32z" />
        <path fill="#5549d6" d="m109 102 18-33q1-3 5-5l13-8v24z" />
        <path stroke="#fff" stroke-linecap="round" stroke-width="3" d="m72 48 15 7" />
        <g stroke="#8881dc" stroke-width="1.5">
          <path d="M19 50v8m-4-4h8m128-27v8m-4-4h8" />
        </g>
      </svg>
      <h1>新建任务</h1>
      <slot />
    </div>
  </section>
</template>

<style scoped>
section {
  flex: 1;
  min-height: 0;
  overflow: auto;
  display: flex;
  padding: 40px 6% max(45px, 12vh);
}
.start {
  width: 100%;
  max-width: 660px;
  margin: auto;
}
.folders {
  width: 145px;
  height: auto;
  margin-left: -20px;
}
h1 {
  margin: 18px 0 8px;
  font-size: 28px;
  line-height: 1.4;
  letter-spacing: -0.6px;
  font-weight: 650;
}
@media (max-height: 620px) {
  .folders {
    display: none;
  }
  section {
    padding-block: 12px;
  }
}
</style>
