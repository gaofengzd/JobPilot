<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { compactCardDescription, interestLabels, LibraryError, libraryRequest, localDate } from '../library'
import type { Interest, JobDraft, LibraryJob, RunSummary, SavedResume, SavedRun } from '../library'
import { getProfile } from '../dossier'
import { logUiLoadFailed } from '../uiLog'
import ApplicationBoard from './ApplicationBoard.vue'
import PersonalMaterials from './PersonalMaterials.vue'
import DossierPanel from './DossierPanel.vue'
import JobOriginalDialog from './JobOriginalDialog.vue'
import ResumePreviewDialog from './ResumePreviewDialog.vue'

const props = defineProps<{ view: 'analyze' | 'jobs' | 'history' | 'applications'; historyVersion: number }>()
const emit = defineEmits<{ report: [run: SavedRun]; removed: [id: string]; 'analyze-view': [] }>()
const jobs = ref<LibraryJob[]>([])
const resumes = ref<SavedResume[]>([])
const runs = ref<RunSummary[]>([])
const selected = ref<string[]>([])
const activeResume = defineModel<SavedResume | null>('activeResume', { required: true })
const instantJob = ref('')
const editingResume = ref(false)
const previewing = ref<SavedResume | null>(null)
const previewedJob = ref<LibraryJob | null>(null)
const preferredCity = ref('')
const availableDays = ref<number | null>(null)
const availableMonths = ref<number | null>(null)
const availableFrom = ref('')
const filter = ref<'all' | Interest>('all')
const query = ref('')
const revisions = ref<Record<string, LibraryJob[]>>({})
const resumeName = ref('')
const resumeText = ref('')
const resumeFile = ref<File | null>(null)
const fileKey = ref(0)
const busy = ref(false)
const enrich = ref(false)
const stage = ref('')
const refreshing = ref(false)
const error = ref('')
const notice = ref('')
const opened = defineModel<SavedRun | null>('selectedRun', { required: true })
let refreshGeneration = 0
let preferencesSeeded = false
const visibleJobs = computed(() => jobs.value.filter(job =>
  (filter.value === 'all' ? job.interest !== 'archived' : job.interest === filter.value)
  && `${job.title || ''} ${job.company || ''} ${job.text} ${job.source || ''} ${job.card_label || ''}`.toLowerCase().includes(query.value.trim().toLowerCase())
))
const statusLabels = { success: '全部成功', partial: '部分成功', failed: '失败' }
const preferences = computed(() => ({
  city: preferredCity.value.trim() || null, days_per_week: availableDays.value || null,
  months: availableMonths.value || null, available_from: availableFrom.value || null,
}))
function label(job: LibraryJob) { return job.title || job.text.split(/\r?\n/)[0].slice(0, 100) }
function cardName(job: LibraryJob) { return job.card_label || label(job) }
function pickerName(job: LibraryJob) {
  return compactCardDescription(cardName(job)) + (job.interest === 'archived' ? '（已归档）' : '')
}

async function perform(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  stage.value = ''
  error.value = ''
  notice.value = ''
  try { await action() }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}
async function refresh() {
  const token = ++refreshGeneration
  refreshing.value = true
  try {
    const loadJobs = props.view !== 'history'
    const loadResumes = props.view === 'analyze'
    const loadRuns = props.view === 'analyze' || props.view === 'history'
    const [jobList, resumeList, current, runList] = await Promise.all([
      loadJobs ? libraryRequest<LibraryJob[]>('/jobs') : Promise.resolve(jobs.value),
      loadResumes ? libraryRequest<SavedResume[]>('/resumes') : Promise.resolve(resumes.value),
      loadResumes ? libraryRequest<SavedResume | null>('/resumes/active') : Promise.resolve(activeResume.value),
      loadRuns ? libraryRequest<RunSummary[]>('/runs') : Promise.resolve(runs.value),
    ])
    if (token !== refreshGeneration) return
    jobs.value = jobList
    resumes.value = resumeList
    runs.value = runList
    activeResume.value = current
    selected.value = selected.value.filter(id => jobList.some(job => job.id === id))
    if (!jobList.some(job => job.id === instantJob.value)) instantJob.value = ''
    if (!preferencesSeeded) {
      const profile = await getProfile().catch(cause => {
        logUiLoadFailed('preferences', cause)
        return null
      })
      if (token !== refreshGeneration) return
      if (profile) {
        preferredCity.value = profile.preferences?.city || ''
        availableDays.value = profile.preferences?.days_per_week ?? null
        availableMonths.value = profile.preferences?.months ?? null
        availableFrom.value = profile.preferences?.available_from || ''
      }
      preferencesSeeded = true
    }
  } catch (cause) {
    if (token === refreshGeneration) error.value = cause instanceof Error ? cause.message : String(cause)
  } finally {
    if (token === refreshGeneration) refreshing.value = false
  }
}
watch(() => [props.view, props.historyVersion], () => { void refresh() }, { immediate: true })

function saveDraft(draft: JobDraft) {
  return perform(async () => {
    let job: LibraryJob
    try {
      job = await libraryRequest('/jobs', 'POST', draft)
    } catch (cause) {
      if (!(cause instanceof LibraryError) || cause.status !== 409) throw cause
      if (!window.confirm('该链接已有不同的 JD。保存为新版并保留旧版？')) return
      job = await libraryRequest('/jobs?replace_existing=true', 'POST', draft)
    }
    jobs.value = [job, ...jobs.value.filter(item => item.id !== job.id)]
    delete revisions.value[job.id]
    notice.value = '岗位已保存到「我的岗位」'
  })
}
function showRevisions(job: LibraryJob) {
  return perform(async () => {
    revisions.value[job.id] = await libraryRequest(`/jobs/${job.id}/revisions`)
  })
}
function mark(job: LibraryJob, interest: Interest) {
  return perform(async () => {
    const saved = await libraryRequest<LibraryJob>(`/jobs/${job.id}`, 'PATCH', { interest, note: job.note })
    jobs.value = jobs.value.map(item => item.id === saved.id ? saved : item)
    notice.value = '岗位已更新'
  })
}
async function saveCardDescription(job: LibraryJob, event: Event) {
  const input = event.target as HTMLTextAreaElement
  error.value = ''
  notice.value = ''
  try {
    const saved = await libraryRequest<LibraryJob>(`/jobs/${job.id}/label`, 'PATCH', { label: input.value.trim() })
    jobs.value = jobs.value.map(item => item.id === saved.id ? saved : item)
    input.value = cardName(saved)
    notice.value = '职位描述已保存'
  } catch (cause) {
    input.value = cardName(job)
    error.value = cause instanceof Error ? cause.message : String(cause)
  }
}
function remove(path: string, prompt: string, runId?: string) {
  if (!window.confirm(prompt)) return
  void perform(async () => {
    await libraryRequest(path, 'DELETE')
    if (runId) {
      if (runId === opened.value?.id) opened.value = null
      emit('removed', runId)
    }
    await refresh()
    notice.value = '已删除'
  })
}
function removeJob(job: LibraryJob) {
  void perform(async () => {
    const impact = await libraryRequest<{
      attempts: number; events: number; reminders: number; company_notes: number;
      preserved_reports: number; preserved_variants: number; preserved_kits: number; preserved_sessions: number
    }>(`/jobs/${job.id}/deletion-impact`)
    const confirmed = window.confirm(
      `将删除：${impact.attempts} 个轮次、${impact.events} 条事件、${impact.reminders} 条提醒、${impact.company_notes} 条公司资料。\n`
      + `将保留：${impact.preserved_reports} 份报告、${impact.preserved_variants} 份定稿、${impact.preserved_kits} 个材料包、${impact.preserved_sessions} 个面试快照，仍可能含个人内容。\n建议先归档。确认永久删除岗位？`,
    )
    if (!confirmed) return
    await libraryRequest(`/jobs/${job.id}`, 'DELETE')
    await refresh()
    notice.value = '已删除'
  })
}
function saveResume() {
  return perform(async () => {
    let result: SavedResume
    if (resumeFile.value) {
      const data = new FormData()
      data.append('file', resumeFile.value)
      result = await libraryRequest<SavedResume>('/resumes/file?activate=true', 'POST', data)
    } else {
      result = await libraryRequest<SavedResume>('/resumes?activate=true', 'POST', { name: resumeName.value, text: resumeText.value })
    }
    resumeFile.value = null; fileKey.value++; resumeText.value = ''; resumeName.value = ''
    resumes.value = [result, ...resumes.value]
    activeResume.value = result
    editingResume.value = false
    notice.value = '当前简历已保存'
  })
}
function activate(id: string) {
  return perform(async () => {
    activeResume.value = await libraryRequest<SavedResume>(`/resumes/active/${id}`, 'PUT')
    notice.value = '已切换当前简历'
  })
}
function toggleResumeEditor() {
  editingResume.value = !editingResume.value
  if (!editingResume.value) {
    resumeFile.value = null; fileKey.value++; resumeText.value = ''; resumeName.value = ''
  }
}
async function analyzeJob(job: LibraryJob) {
  if (!activeResume.value) {
    await perform(async () => {
      activeResume.value = await libraryRequest<SavedResume | null>('/resumes/active')
    })
  }
  if (!activeResume.value) {
    instantJob.value = job.id
    emit('analyze-view')
    return
  }
  void compare([job.id])
}
function compare(ids: string[]) {
  return perform(async () => {
    if (!activeResume.value || !ids.length) return
    const run = await libraryRequest<SavedRun>('/runs', 'POST', {
      resume_id: activeResume.value.id, job_ids: ids, need_advice: false,
      preferences: preferences.value, quick_compare: !enrich.value,
    }, undefined, text => { stage.value = text })
    opened.value = run
    runs.value = [run, ...runs.value]
    emit('report', run)
  })
}
function openRun(id: string) {
  return perform(async () => {
    const run = await libraryRequest<SavedRun>(`/runs/${id}`)
    opened.value = run
    emit('report', run)
  })
}
</script>

<template>
  <section class="workspace" :class="{ 'instant-workspace': view === 'analyze' }">
    <p v-if="busy || refreshing" class="instant-message muted" role="status">{{ stage || '处理中…' }}</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="notice" class="instant-message muted" role="status">{{ notice }}</p>
    <div v-if="view === 'analyze'" class="instant-layout">
      <section class="panel instant-resume">
        <div class="resume-heading">
          <div>
            <h2>当前简历</h2>
            <p v-if="activeResume" class="resume-identity">
              <strong>{{ activeResume.name }}</strong><span class="resume-date">{{ localDate(activeResume.created_at) }}</span>
            </p>
            <p v-else>保存简历后即可开始分析。</p>
          </div>
          <div v-if="activeResume" class="resume-actions">
            <button class="ghost" type="button" :disabled="busy" @click="previewing = activeResume">预览简历</button>
            <button class="ghost" type="button" :disabled="busy" @click="toggleResumeEditor">{{ editingResume ? '取消替换' : '替换简历' }}</button>
          </div>
        </div>
        <form v-if="!activeResume || editingResume" @submit.prevent="saveResume">
          <label>版本名称 <input v-model="resumeName" class="link-input" placeholder="例如 后端实习版" maxlength="160" /></label>
          <label>简历文字 <textarea v-model="resumeText" placeholder="粘贴简历" rows="4" /></label>
          <label>或上传简历 <input :key="fileKey" type="file" accept=".txt,.md,.pdf" @change="resumeFile = ($event.target as HTMLInputElement).files?.[0] || null" /></label>
          <button class="ghost" :disabled="busy || (!resumeFile && (!resumeName.trim() || !resumeText.trim()))">保存并设为当前简历</button>
        </form>
        <PersonalMaterials />
        <DossierPanel />
        <details v-if="resumes.length">
          <summary>管理简历版本</summary>
          <ul><li v-for="resume in resumes" :key="resume.id">
            {{ resume.name }} · {{ localDate(resume.created_at) }}
            <span v-if="resume.id === activeResume?.id">（当前）</span>
            <button v-else class="link-button" :disabled="busy" @click="activate(resume.id)">设为当前</button>
            <button class="link-button" :disabled="busy" @click="remove(`/resumes/${resume.id}`, '删除这个简历版本？旧报告中的分析与引用仍会保留。')">删除版本</button>
          </li></ul>
        </details>
      </section>
      <section class="panel instant-analysis" aria-labelledby="analysis-heading">
        <h2 id="analysis-heading">分析岗位</h2>
        <label class="checkbox"><input v-model="enrich" type="checkbox" :disabled="busy" />同时分析存档岗位优缺点（耗时较长）</label>
        <div class="analysis-modes" role="group" aria-label="分析方式">
          <slot name="instant-editor" :save-job="saveDraft" :library-busy="busy" :preferences="preferences" />
          <section class="instant-saved" aria-labelledby="saved-analysis-heading">
            <h3 id="saved-analysis-heading">分析已有岗位</h3>
            <div class="analysis-action-row">
              <label>选择岗位
                <select v-model="instantJob" aria-label="选择岗位" :disabled="busy || !jobs.length">
                  <option value="">请选择</option>
                  <option v-for="job in jobs" :key="job.id" :value="job.id">{{ pickerName(job) }}</option>
                </select>
              </label>
              <button class="primary" type="button" :disabled="busy || !activeResume || !instantJob"
                @click="compare([instantJob])">分析所选岗位</button>
            </div>
            <p v-if="!jobs.length" class="muted">保存新岗位后，即可在这里选择。</p>
          </section>
          <section class="instant-multi" aria-labelledby="comparison-heading">
            <h3 id="comparison-heading">多岗位对比</h3>
            <div class="analysis-action-row">
              <p v-if="!jobs.length" class="muted">保存至少两个岗位后即可对比。</p>
              <fieldset v-else class="comparison-group">
                <legend>选择至少两个岗位</legend>
                <div class="comparison-options">
                  <label v-for="job in jobs" :key="job.id" class="checkbox">
                    <input v-model="selected" type="checkbox" :value="job.id" :disabled="busy" />
                    <span>{{ pickerName(job) }}</span>
                  </label>
                </div>
              </fieldset>
              <button class="primary" type="button" :disabled="busy || !activeResume || selected.length < 2"
                @click="compare(selected)">比较选中的 {{ selected.length }} 个岗位</button>
            </div>
          </section>
        </div>
        <details class="saved-preferences">
          <summary>岗位筛选条件（选填）</summary>
          <div class="preference-fields">
            <label>意向城市 <input v-model="preferredCity" class="link-input" maxlength="100" /></label>
            <label>每周可到岗天数 <input v-model.number="availableDays" class="link-input" type="number" min="1" max="7" /></label>
            <label>可实习月数 <input v-model.number="availableMonths" class="link-input" type="number" min="1" max="36" /></label>
            <label>最早到岗日期 <input v-model="availableFrom" class="link-input" type="date" /></label>
          </div>
        </details>
      </section>
      <ResumePreviewDialog v-if="previewing" :resume="previewing" @close="previewing = null" />
    </div>
    <template v-if="view === 'jobs'">
      <section class="panel report-panel">
        <h2>我的岗位</h2>
        <div class="library-toolbar">
          <input v-model="query" class="link-input" aria-label="搜索岗位" placeholder="搜索岗位、公司或职位描述" />
          <select v-model="filter" aria-label="筛选意向">
            <option value="all">全部岗位</option>
            <option v-for="(label, key) in interestLabels" :key="key" :value="key">{{ label }}</option>
          </select>
        </div>
        <div class="card-grid">
          <article v-for="job in visibleJobs" :key="job.id" class="job-card library-job-card">
            <p class="muted job-saved-at">入库时间 <time :datetime="job.created_at">{{ localDate(job.created_at) }}</time></p>
            <div class="job-card-field">
              <label :for="`job-label-${job.id}`">职位描述</label>
              <textarea :id="`job-label-${job.id}`" :aria-describedby="`job-label-hint-${job.id}`"
                rows="2" :value="cardName(job)" :disabled="busy" placeholder="清空后恢复自动描述"
                @change="saveCardDescription(job, $event)" @keydown.ctrl.enter.prevent="($event.target as HTMLTextAreaElement).blur()" />
              <small :id="`job-label-hint-${job.id}`" class="muted">仅用于区分岗位。分析读取岗位原文。</small>
            </div>
            <label class="job-card-field">意向
              <select :value="job.interest" :disabled="busy" @change="mark(job, ($event.target as HTMLSelectElement).value as Interest)">
                <option v-for="(label, key) in interestLabels" :key="key" :value="key">{{ label }}</option>
              </select>
            </label>
            <button class="ghost job-original-button" type="button" aria-haspopup="dialog" @click="previewedJob = job">岗位原文</button>
            <div class="job-card-management">
              <button class="ghost" :disabled="busy || refreshing" @click="analyzeJob(job)">分析此岗位</button>
              <button class="link-button" :disabled="busy" @click="showRevisions(job)">查看历史版本</button>
              <button class="link-button" :disabled="busy" @click="removeJob(job)">删除岗位</button>
            </div>
            <div v-if="revisions[job.id]">
              <p v-if="!revisions[job.id].length" class="muted">无旧版本</p>
              <details v-for="old in revisions[job.id]" :key="old.updated_at"><summary>{{ localDate(old.updated_at) }}</summary><pre class="library-text">{{ old.text }}</pre></details>
            </div>
          </article>
        </div>
        <div v-if="!jobs.length">
          <p class="muted">还没有保存的岗位。</p>
          <button class="link-button" type="button" @click="emit('analyze-view')">去即时分析导入岗位</button>
        </div>
        <p v-else-if="!visibleJobs.length" class="muted">没有符合条件的岗位</p>
      </section>
      <JobOriginalDialog v-if="previewedJob" :job="previewedJob" @close="previewedJob = null" />
    </template>
    <template v-else-if="view === 'history'">
      <section class="panel report-panel">
        <h2>对比历史</h2>
        <p v-if="!runs.length">暂无对比记录。可到「即时分析」选择已保存岗位。</p>
        <div class="card-grid">
          <article v-for="run in runs" :key="run.id" class="job-card">
            <h3>{{ localDate(run.created_at) }}</h3>
            <p>{{ run.resume_name }} · {{ run.job_count }} 个岗位 · {{ statusLabels[run.status] }}</p>
            <button class="ghost" :disabled="busy" @click="openRun(run.id)">查看历史报告</button>
            <button class="link-button" :disabled="busy" @click="remove(`/runs/${run.id}`, '删除这份对比报告？', run.id)">删除报告</button>
          </article>
        </div>
        <details v-if="opened"><summary>查阅这次对比使用的岗位原文</summary>
          <pre v-for="job in opened.jobs" :key="job.id" class="library-text">{{ job.text }}</pre>
        </details>
      </section>
    </template>
    <ApplicationBoard v-else-if="view === 'applications'" :jobs="jobs" />
  </section>
</template>

<style scoped>
.library-job-card { min-width: 0; gap: 12px; }
.job-saved-at { margin: 0; font-size: 12px; }
.job-card-field { display: grid; gap: 6px; font-size: 13px; }
.job-card-field :is(textarea, select) { margin: 0; padding: 8px 10px; }
.job-card-field textarea { min-height: 58px; line-height: 1.5; }
.library-job-card .job-original-button { align-self: flex-start; margin: 0; padding: 8px 12px; }
.job-card-management { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; padding-top: 4px; }

.instant-layout {
  grid-column: 1 / -1;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
}

.instant-message { grid-column: 1 / -1; margin: 0; }
.instant-workspace { margin-top: 18px; }
.instant-layout > .panel { min-width: 0; padding: clamp(15px, 2.2vw, 24px); border-radius: 16px; }
.instant-resume { background: #f4faf8; border-color: #d6e8e1; }
.resume-heading, .resume-actions, .resume-identity { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; }
.resume-heading { justify-content: space-between; }
.resume-heading > div { min-width: 0; }
.resume-heading p { margin: 7px 0 0; overflow-wrap: anywhere; color: #405369; font-size: 14px; line-height: 1.55; }
.resume-identity strong { color: #18212f; }
.instant-resume .resume-date { font-size: 12px; color: #546478; }
.resume-actions .ghost { margin: 0; padding: 7px 12px; font-size: 13px; min-height: 34px; background: #e2f2ec; }
.instant-resume details { margin-top: 12px; font-size: 13px; color: #405369; }
.instant-resume details summary { cursor: pointer; }
.instant-resume form { display: grid; gap: 12px; margin: 12px 0; }
.instant-resume form label { display: grid; gap: 6px; min-width: 0; font-size: 13px; }
.instant-resume form label :is(input, textarea) { margin: 0; max-width: 100%; }
.instant-resume form .ghost { margin-top: 0; justify-self: start; }

.instant-analysis > h2 { margin-bottom: 14px; }
.analysis-modes {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
}

.instant-saved, .instant-multi { min-width: 0; padding: 15px; border-radius: 12px; border: 1px solid #dfe9e5; background: #fbfdfc; }
.instant-saved h3, .instant-multi h3 { margin: 0 0 12px; font-size: 16px; }
.analysis-action-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  gap: 12px 20px;
}

.analysis-action-row .primary { justify-self: end; }
.instant-saved label { display: grid; gap: 7px; min-width: 0; max-width: 680px; font-size: 13px; }
.instant-saved select { margin: 0; min-width: 0; padding: 9px 10px; min-height: 42px; font-size: 14px; }
.analysis-modes :is(.instant-saved, .instant-multi) .primary { margin: 0; min-height: 42px; padding: 9px 12px; font-size: 14px; }
.analysis-modes :is(.instant-saved, .instant-multi) .primary:disabled { cursor: not-allowed; color: #536a63; background: #edf3f0; opacity: 1; }
.analysis-modes :is(.instant-saved, .instant-multi) p { margin: 0 0 10px; color: #546478; font-size: 13px; line-height: 1.55; }
.instant-saved p:last-child { margin: 10px 0 0; }

.comparison-group { min-width: 0; max-width: 680px; margin: 0; padding: 0; border: 0; font-size: 13px; }
.comparison-options { max-height: 220px; overflow: auto; margin-top: 8px; padding: 3px 7px; border: 1px solid #dfe9e5; border-radius: 8px; background: #fff; }
.comparison-options .checkbox { align-items: flex-start; padding: 6px 0; overflow-wrap: anywhere; }
.comparison-options .checkbox input { flex: none; }
.saved-preferences { margin-top: 14px; color: #405369; font-size: 13px; }
.saved-preferences summary { cursor: pointer; }
.preference-fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(170px, 100%), 1fr)); gap: 10px; margin-top: 10px; }
.preference-fields .link-input { margin-top: 4px; }

@media (max-width: 540px) {
  .analysis-action-row { grid-template-columns: minmax(0, 1fr); }
}

</style>
