<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { applicationLabels, libraryRequest, localDate } from '../library'
import type { ApplicationRecord, ApplicationStage, LibraryJob } from '../library'
import ApplicationStats from './ApplicationStats.vue'
import FollowUpList from './FollowUpList.vue'
import ApplicationTimeline from './ApplicationTimeline.vue'

const props = defineProps<{ jobs: LibraryJob[] }>()
const records = ref<Record<string, ApplicationRecord>>({})
const updates = ref<Record<string, ApplicationRecord>>({})
const dirty = ref<Record<string, boolean>>({})
const addId = ref('')
const busy = ref(false)
const message = ref('')
const error = ref('')
const expandedTimeline = ref('')
const trackingVersion = ref(0)
function toggleTimeline(id: string) {
  expandedTimeline.value = expandedTimeline.value === id ? '' : id
}
const tracked = computed(() => props.jobs.filter(job => records.value[job.id] || job.interest === 'interested'))
const available = computed(() => props.jobs.filter(job =>
  job.interest !== 'archived' && !tracked.value.some(item => item.id === job.id)
))
function stageFor(id: string) {
  return records.value[id]?.stage || 'ready'
}
function viewFor(id: string): ApplicationRecord {
  if (updates.value[id]) return updates.value[id]
  if (records.value[id]) return records.value[id]
  return { job_id: id, stage: 'ready', deadline: null, note: '', updated_at: '' }
}
function editDraft(id: string, patch: Partial<Pick<ApplicationRecord, 'stage' | 'deadline' | 'note'>>) {
  const base = updates.value[id] || (records.value[id] ? { ...records.value[id] } :
    { job_id: id, stage: 'ready' as ApplicationStage, deadline: null, note: '', updated_at: '' })
  updates.value[id] = { ...base, ...patch }
  dirty.value[id] = true
}
async function perform(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true; message.value = ''; error.value = ''
  try { await action() }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}
async function loadRecords() {
  const items = await libraryRequest<ApplicationRecord[]>('/applications')
  records.value = Object.fromEntries(items.map(item => [item.job_id, item]))
  for (const id of Object.keys(updates.value)) {
    if (!dirty.value[id]) delete updates.value[id]
  }
}
onMounted(() => perform(loadRecords))
async function refreshTracking(jobId: string) {
  await loadRecords()
  trackingVersion.value++
  await nextTick()
  const card = document.querySelector(`[data-job-id="${jobId}"]`) as HTMLElement | null
  card?.focus()
}
function save(id: string) {
  return perform(async () => {
    const value = viewFor(id)
    const result = await libraryRequest<ApplicationRecord>(`/applications/${id}`, 'PUT', {
      stage: value.stage, deadline: value.deadline || null, note: value.note,
    })
    records.value[id] = result
    updates.value[id] = { ...result }
    delete dirty.value[id]
    addId.value = ''
    message.value = '跟进记录已保存'
  })
}
</script>
<template>
  <ApplicationStats :key="`stats-${trackingVersion}`" />
  <FollowUpList :key="`followup-${trackingVersion}`" />
  <section class="panel report-panel">
    <h2>投递看板</h2>
    <p class="muted">有意向岗位会出现在待投。投递阶段、截止日期和跟进备注可以单独保存。</p>
    <div class="library-toolbar">
      <select v-model="addId" aria-label="选择加入看板的岗位">
        <option value="">选择其他岗位</option>
        <option v-for="job in available" :key="job.id" :value="job.id">{{ job.title || job.text.split(/\r?\n/)[0].slice(0, 100) }}</option>
      </select>
      <button class="ghost" :disabled="busy || !addId" @click="save(addId)">加入待投</button>
    </div>
    <p v-if="busy" role="status">正在处理…</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="message" role="status">{{ message }}</p>
    <div class="application-grid">
      <section v-for="(label, stage) in applicationLabels" :key="stage">
        <h3>{{ label }}</h3>
        <p v-if="!tracked.some(job => stageFor(job.id) === stage)" class="muted">这里暂无岗位</p>
        <article v-for="job in tracked.filter(item => stageFor(item.id) === stage)" :key="job.id" class="job-card" :data-job-id="job.id" tabindex="-1">
          <h4>{{ job.title || job.text.split('\n')[0].slice(0, 100) }}</h4>
          <p v-if="records[job.id]?.deadline">截止 {{ records[job.id].deadline }}</p>
          <a v-if="job.source" :href="job.source" target="_blank" rel="noopener noreferrer">原岗位链接</a>
          <form @submit.prevent="save(job.id)">
            <label>投递进度
              <select :value="viewFor(job.id).stage" @change="editDraft(job.id, { stage: ($event.target as HTMLSelectElement).value as ApplicationStage })">
                <option v-for="(name, key) in applicationLabels" :key="key" :value="key">{{ name }}</option>
              </select>
            </label>
            <label>截止日 <input type="date" :value="viewFor(job.id).deadline || ''" @change="editDraft(job.id, { deadline: ($event.target as HTMLInputElement).value || null })" /></label>
            <label>跟进备注 <textarea :value="viewFor(job.id).note" rows="3" maxlength="2000" @input="editDraft(job.id, { note: ($event.target as HTMLTextAreaElement).value })" /></label>
            <button class="ghost" :disabled="busy">保存进度</button>
          </form>
          <p v-if="records[job.id]?.updated_at" class="muted">更新于 {{ localDate(records[job.id].updated_at) }}</p>
          <button class="ghost" type="button" :aria-expanded="expandedTimeline === job.id" @click="toggleTimeline(job.id)">
            {{ expandedTimeline === job.id ? '收起时间线' : '查看时间线' }}
          </button>
          <ApplicationTimeline v-if="expandedTimeline === job.id" :key="job.id" :job-id="job.id" @changed="refreshTracking" />
        </article>
      </section>
    </div>
  </section>
</template>
