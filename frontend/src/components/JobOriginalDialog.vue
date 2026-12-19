<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { compactCardDescription } from '../library'
import type { LibraryJob } from '../library'

defineProps<{ job: LibraryJob }>()
const emit = defineEmits<{ close: [] }>()
const dialog = ref<HTMLDialogElement>()

onMounted(() => dialog.value?.showModal())
</script>

<template>
  <dialog ref="dialog" class="job-original-dialog" aria-labelledby="job-original-title" @close="emit('close')">
    <header class="job-original-header">
      <div>
        <h2 id="job-original-title">岗位原文</h2>
        <p v-if="job.card_label || job.title">{{ compactCardDescription(job.card_label || job.title || '') }}</p>
      </div>
      <button class="ghost" type="button" autofocus @click="dialog?.close()">关闭</button>
    </header>
    <div class="job-original-body" role="region" aria-label="岗位原文正文" tabindex="0">
      <div v-if="job.company || job.city || job.source" class="job-original-meta">
        <span v-if="job.company || job.city">{{ [job.company, job.city].filter(Boolean).join(' · ') }}</span>
        <a v-if="job.source" :href="job.source" target="_blank" rel="noopener noreferrer">原岗位链接</a>
      </div>
      <pre>{{ job.text }}</pre>
    </div>
  </dialog>
</template>

<style scoped>
.job-original-dialog {
  width: min(880px, calc(100% - 24px));
  max-height: 88dvh;
  padding: 0;
  overflow: hidden;
  border: 1px solid #dce6e4;
  border-radius: 14px;
  color: #18212f;
  background: #fff;
  box-shadow: 0 18px 50px rgb(24 33 47 / 24%);
}

.job-original-dialog[open] { display: flex; flex-direction: column; }
.job-original-dialog::backdrop { background: rgb(24 33 47 / 55%); }
.job-original-header {
  display: flex;
  flex: none;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding: 16px clamp(14px, 4vw, 28px);
  border-bottom: 1px solid #dce6e4;
}
.job-original-header h2 { margin: 0; }
.job-original-header p { margin: 5px 0 0; color: #546478; overflow-wrap: anywhere; }
.job-original-header .ghost { flex: none; margin: 0; padding: 8px 12px; }
.job-original-body { min-height: 0; overflow: auto; overscroll-behavior: contain; padding: 18px clamp(14px, 4vw, 28px); }
.job-original-meta { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 14px; margin-bottom: 12px; color: #546478; font-size: 13px; }
.job-original-meta a { color: #117a65; }
.job-original-body pre { margin: 0; font: inherit; line-height: 1.75; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
