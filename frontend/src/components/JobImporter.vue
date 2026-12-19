<script setup lang="ts">
import { onUnmounted, ref } from 'vue'
import { libraryRequest } from '../library'
import type { JobDraft } from '../library'

const props = defineProps<{ disabled: boolean; fillJob: (job: JobDraft) => boolean }>()
const mode = ref<'text' | 'link' | 'image'>('text')
const source = ref('')
const keyword = ref('')
const candidates = ref<Array<{ title: string; city: string; url: string }>>([])
const photos = ref<Array<{ file: File; preview: string }>>([])
const busy = ref(false)
const error = ref('')
const notice = ref('')
const fileKey = ref(0)

function removePhoto(index: number) {
  const [photo] = photos.value.splice(index, 1)
  if (photo) URL.revokeObjectURL(photo.preview)
}

onUnmounted(() => photos.value.forEach(photo => URL.revokeObjectURL(photo.preview)))

async function perform(action: () => Promise<void>) {
  if (busy.value || props.disabled) return
  error.value = ''; notice.value = ''; busy.value = true
  try { await action() }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}

function fillEditor(job: JobDraft) {
  if (!props.fillJob(job)) throw new Error('岗位数量已达上限。删除一项后可再次导入。')
  mode.value = 'text'
  source.value = ''; keyword.value = ''; candidates.value = []
  while (photos.value.length) removePhoto(photos.value.length - 1)
  notice.value = '岗位描述已填入下方，可核对后分析或保存。'
}

function previewLink(url = source.value.trim()) {
  return perform(async () => {
    fillEditor(await libraryRequest<JobDraft>('/import/link', 'POST', { url }))
  })
}

function search() {
  return perform(async () => {
    candidates.value = await libraryRequest('/import/search', 'POST', {
      url: source.value.trim(), query: keyword.value.trim(),
    })
    if (!candidates.value.length) notice.value = '在该招聘板没有找到匹配岗位'
  })
}

function addPhotos(files: File[]) {
  if (busy.value || props.disabled || !files.length) return
  if (files.some(file => file.size > 5 * 1024 * 1024) || photos.value.length + files.length > 5) {
    error.value = '最多 5 张截图，每张不超过 5 MB'
    return
  }
  error.value = ''
  photos.value.push(...files.map(file => ({ file, preview: URL.createObjectURL(file) })))
  fileKey.value++
}

function paste(event: ClipboardEvent) {
  const images = Array.from(event.clipboardData?.files || []).filter(file => file.type.startsWith('image/'))
  if (!images.length || busy.value || props.disabled) return
  event.preventDefault()
  mode.value = 'image'; addPhotos(images)
}

function recognize() {
  return perform(async () => {
    const form = new FormData()
    photos.value.forEach(photo => form.append('images', photo.file))
    const result = await libraryRequest<{ text: string }>('/import/screenshots', 'POST', form)
    fillEditor({ text: result.text, source: null })
  })
}
</script>

<template>
  <div class="job-import" tabindex="0" aria-label="导入岗位" @paste="paste">
    <div class="import-methods" role="group" aria-label="岗位录入方式">
      <button v-for="item in [{ id: 'text', label: '粘贴文本' }, { id: 'link', label: '链接／搜索' }, { id: 'image', label: '截图识别' }] as const"
        :key="item.id" class="ghost" type="button" :aria-pressed="mode === item.id"
        :disabled="busy || (disabled && item.id !== 'text')" @click="mode = item.id; error = ''; notice = ''">{{ item.label }}</button>
    </div>
    <div v-if="mode === 'link'" class="import-fields">
      <label>岗位或招聘板链接
        <input v-model="source" class="link-input" type="url" placeholder="https://..." @keydown.enter.prevent="source.trim() && previewLink()" />
      </label>
      <p class="muted">支持 Greenhouse 和 Lever。可直接读取岗位链接，或在指定招聘板内搜索。</p>
      <div class="import-actions">
        <button class="ghost" type="button" :disabled="busy || disabled || !source.trim()" @click="previewLink()">读取岗位链接</button>
        <input v-model="keyword" class="link-input" aria-label="搜索关键词" placeholder="岗位名、城市或编号" @keydown.enter.prevent="source.trim() && keyword.trim() && search()" />
        <button class="ghost" type="button" :disabled="busy || disabled || !source.trim() || !keyword.trim()" @click="search">搜索招聘板</button>
      </div>
      <ul v-if="candidates.length" class="import-candidates"><li v-for="hit in candidates" :key="hit.url">
        <span>{{ hit.title }} {{ hit.city }}</span>
        <button class="link-button" type="button" :disabled="busy || disabled" @click="previewLink(hit.url)">填入 JD</button>
      </li></ul>
    </div>
    <div v-else-if="mode === 'image'" class="import-fields">
      <p class="muted">在此区域粘贴或按顺序上传同一岗位的 PNG、JPEG、WebP 截图。</p>
      <div class="import-actions">
        <input :key="fileKey" type="file" aria-label="上传岗位截图" multiple accept="image/png,image/jpeg,image/webp"
          :disabled="busy || disabled" @change="addPhotos(Array.from(($event.target as HTMLInputElement).files || []))" />
        <button class="ghost" type="button" :disabled="busy || disabled || !photos.length" @click="recognize">识别截图</button>
      </div>
      <div v-if="photos.length" class="import-images">
        <figure v-for="(photo, i) in photos" :key="photo.preview">
          <img :src="photo.preview" :alt="`第 ${i + 1} 张岗位截图`" />
          <figcaption><button class="link-button" type="button" :disabled="busy" @click="removePhoto(i)">移除第 {{ i + 1 }} 张</button></figcaption>
        </figure>
      </div>
    </div>
    <p v-if="busy" role="status" class="muted">正在读取岗位资料…</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="notice" role="status" class="muted">{{ notice }}</p>
  </div>
</template>

<style scoped>
.job-import { margin-bottom: 20px; }
.job-import :is(p, ul) { margin: 8px 0 0; font-size: 13px; line-height: 1.55; }
.import-methods, .import-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.import-methods button, .import-actions button { margin: 0; padding: 8px 12px; font-size: 13px; }
.import-methods [aria-pressed="true"] { outline: 1px solid #117a65; color: #075a4b; }
.import-fields { margin-top: 12px; padding: 12px; background: #f6f9f8; border-radius: 8px; }
.import-fields label { display: grid; gap: 5px; font-size: 13px; }
.import-actions { margin-top: 10px; }
.import-fields .link-input { margin: 0; }
.import-actions .link-input { flex: 1 1 165px; min-width: 0; }
.import-actions input[type="file"] { min-width: 0; max-width: 100%; }
.import-candidates { padding-left: 18px; }
.import-candidates button { margin-left: 8px; }
.import-images { display: flex; flex-wrap: wrap; gap: 12px; }
.import-images img { max-width: 100px; max-height: 100px; }
</style>
