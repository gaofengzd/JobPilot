<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { fetchResumePreview } from '../library'
import type { SavedResume } from '../library'

const props = defineProps<{ resume: SavedResume }>()
const emit = defineEmits<{ close: [] }>()
const dialog = ref<HTMLDialogElement>()
const pdfUrl = ref('')
const text = ref('')
const loading = ref(true)
const error = ref('')
const controller = new AbortController()

onMounted(async () => {
  dialog.value?.showModal()
  try {
    const blob = await fetchResumePreview(props.resume.id, controller.signal)
    if (controller.signal.aborted) return
    if (blob.type === 'application/pdf') {
      pdfUrl.value = URL.createObjectURL(blob)
    } else {
      text.value = await blob.text()
    }
  } catch (cause) {
    if (!controller.signal.aborted) error.value = cause instanceof Error ? cause.message : String(cause)
  } finally {
    loading.value = false
  }
})

onUnmounted(() => {
  controller.abort()
  if (pdfUrl.value) URL.revokeObjectURL(pdfUrl.value)
})
</script>

<template>
  <dialog ref="dialog" class="resume-preview" aria-labelledby="resume-preview-title" @close="emit('close')">
    <header class="preview-heading">
      <div>
        <h2 id="resume-preview-title">{{ resume.has_original_file ? '简历原文件预览' : '简历文本预览' }}</h2>
        <p>{{ resume.name }}</p>
      </div>
      <button class="ghost" type="button" @click="dialog?.close()">关闭预览</button>
    </header>
    <p v-if="!resume.has_original_file" class="muted">此版本只有已保存的文本。上传原文件后即可预览原件。</p>
    <p v-if="loading" class="muted" role="status">正在打开简历…</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>
    <div v-else-if="pdfUrl">
      <p class="preview-link"><a :href="pdfUrl" target="_blank" rel="noopener noreferrer">在新标签页打开 PDF</a></p>
      <iframe :src="pdfUrl" title="简历 PDF 原文件" referrerpolicy="no-referrer"></iframe>
    </div>
    <pre v-else class="preview-text">{{ text }}</pre>
  </dialog>
</template>

<style scoped>
.resume-preview {
  width: min(920px, calc(100% - 24px));
  max-height: 92dvh;
  border: 1px solid #dce6e4;
  border-radius: 14px;
  padding: clamp(14px, 3vw, 24px);
  color: #18212f;
  background: #fff;
  box-shadow: 0 18px 50px rgb(24 33 47 / 24%);
}

.resume-preview::backdrop { background: rgb(24 33 47 / 55%); }
.preview-heading { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.preview-heading div { min-width: 0; }
.preview-heading p { margin: 5px 0 0; color: #546478; overflow-wrap: anywhere; }
.preview-heading .ghost { margin: 0; padding: 8px 12px; flex: none; }
.preview-link { margin: 12px 0 8px; font-size: 13px; }
.preview-link a { color: #117a65; }
.resume-preview iframe { display: block; width: 100%; height: 68dvh; border: 1px solid #dce6e4; }
.preview-text { max-height: 62dvh; overflow: auto; white-space: pre-wrap; overflow-wrap: anywhere; padding: 14px; border-radius: 8px; background: #f5f8f7; line-height: 1.65; }
</style>
