import { computed, ref, onMounted, onUnmounted } from 'vue'
import { apiBaseUrl, requestAnalysis } from './api'
import { libraryRequest } from './library'
import { markdown } from './markdown'
import type { Preparation, SavedRun } from './library'
import type { AnalysisSnapshot, JobRow } from './api'
import type { FinalReport as Report, JobProfile, MatchResult, JobPoint, SkillGap } from './types'

type JobCard = { index: number; job: JobProfile | null; match: MatchResult | null; pros: JobPoint[]; cons: JobPoint[]; gaps: SkillGap[]; error: string; matchFailed: boolean }

export function useJobPilot() {
const MAX_JOBS = ref(20)
const jobs = ref<JobRow[]>([{ text: '', source: '' }])
const needAdvice = ref(true)
const loading = ref(false)
const progressText = ref('')
const error = ref('')
const report = ref<Report | null>(null)
const activeIndex = ref<number | null>(null)
const deepDives = ref<Record<number, Report>>({})
const detailLoading = ref<number | null>(null)
const detailError = ref('')
const savedRun = ref<SavedRun | null>(null)
const conditions = computed(() => savedRun.value?.conditions || (report.value as (Report & { conditions?: SavedRun['conditions'] }) | null)?.conditions || {})
const prepByJob = ref<Record<number, Preparation>>({})
const prepLoading = ref<number | null>(null)
const prepError = ref('')
const retrying = ref<number | null>(null)
const retryError = ref('')
const submitted = ref<AnalysisSnapshot | null>(null)
const elapsed = ref(0)
let generation = 0
let controller: AbortController | null = null
let detailController: AbortController | null = null
let retryController: AbortController | null = null
let prepController: AbortController | null = null
let timer: ReturnType<typeof setInterval> | null = null
function stopTimer() { if (timer) clearInterval(timer); timer = null }
function abortSecondary() {
  detailController?.abort(); detailController = null
  retryController?.abort(); retryController = null
  prepController?.abort(); prepController = null
}
function isAbort(cause: unknown) { return cause instanceof DOMException && cause.name === 'AbortError' }
onMounted(async () => {
 try {
  const response = await fetch(`${apiBaseUrl}/health/capabilities`)
  if (response.ok) {
   const data = await response.json()
   if (Number.isInteger(data.max_jobs) && data.max_jobs >= 1 && data.max_jobs <= 50) MAX_JOBS.value = data.max_jobs
  }
 } catch { /* Offline fixtures and local-only mode keep the public default. */ }
})
onUnmounted(() => { controller?.abort(); abortSecondary(); stopTimer() })
const statusLabel = computed(() => ({ success: '全部成功', partial: '部分成功', failed: '失败' }[report.value?.status || 'failed']))
const cards = computed<JobCard[]>(() => {
 const data = report.value
 if (!data) return []
 const indexes = [...new Set([...data.job_profiles.map(job => job.job_index), ...Object.keys(data.job_errors).map(Number)])].sort((a,b) => a-b)
 return indexes.map(index => {
   const points = data.pros_cons.find(p => p.job_index === index)
   return { index, job: data.job_profiles.find(j => j.job_index === index) || null,
    match: data.match_results.find(m => m.job_index === index) || null,
    pros: points?.pros || [], cons: points?.cons || [], gaps: data.job_gaps[index] || [],
    error: data.match_errors?.[index] || data.job_errors[index] || '', matchFailed: !!data.match_errors?.[index] }
 })
})
const deliveryList = computed(() => cards.value.filter(c => c.match?.score != null).sort((a,b) => (b.match?.score ?? -1) - (a.match?.score ?? -1)))
const activeCard = computed(() => cards.value.find(c => c.index === activeIndex.value) || null)
const activeDetail = computed(() => activeIndex.value === null ? null : deepDives.value[activeIndex.value] || (report.value?.selected_job_index === activeIndex.value ? report.value : null))
function addJob() { if (jobs.value.length < MAX_JOBS.value) jobs.value.push({ text: '', source: '' }) }
function removeJob(index: number) { jobs.value.splice(index, 1); if (!jobs.value.length) jobs.value.push({ text: '', source: '' }) }
function jobTitle(card: JobCard) {
  const snapshot = savedRun.value?.jobs[card.index]
  return card.job?.title || snapshot?.card_label || snapshot?.title || snapshot?.text.split(/\r?\n/)[0].slice(0, 100) || `岗位 ${card.index + 1}`
}
function jobCompany(card: JobCard) { return card.job?.company || '公司未在 JD 中注明' }
function scoreText(card: JobCard) {
  if (!card.match) return '—'
  return card.match.score == null ? '信息不足' : card.match.score.toFixed(2)
}
function scoreNote(card: JobCard) {
  if (card.match?.score !== null || !card.job) return ''
  return card.job.responsibilities.length
    ? '缺少可用于评分的技能要求或简历项目证据。'
    : 'JD 缺少可核验的职责和技能要求，请补充完整岗位描述后重试。'
}
function openDetail(index: number) { activeIndex.value = index; detailError.value = ''; prepError.value = '' }
function closeDetail() { activeIndex.value = null; detailError.value = ''; prepError.value = '' }
function loadLibraryReport(saved: SavedRun | null) {
  generation++
  controller?.abort(); abortSecondary(); stopTimer()
  loading.value = false; submitted.value = null
  savedRun.value = saved; report.value = saved?.report || null
  deepDives.value = saved?.detail_reports || {}
  detailLoading.value = null; detailError.value = ''
  prepByJob.value = {}; prepLoading.value = null; prepError.value = ''
  activeIndex.value = null; error.value = ''; retrying.value = null; retryError.value = ''
}
async function loadDetail(index: number) {
  if (detailLoading.value !== null) return
  const run = generation
  detailController?.abort(); detailController = new AbortController()
  const signal = detailController.signal
  detailLoading.value = index; detailError.value = ''
  try {
    let result: Report
    if (savedRun.value) {
      result = await libraryRequest<Report>(`/runs/${savedRun.value.id}/detail/${index}?retry_empty=true`, 'POST', undefined, signal)
    } else {
      const snapshot = submitted.value
      if (!snapshot) return
      const token = (report.value as (Report & { detail_token?: string }) | null)?.detail_token
      if (token) result = await libraryRequest<Report>(`/runs/instant/${token}/detail/${index}`, 'POST', undefined, signal)
      else result = await requestAnalysis({ ...snapshot, rows: [snapshot.rows[index]], advice: true }, signal)
    }
    if (run !== generation || signal.aborted) return
    deepDives.value = { ...deepDives.value, [index]: result }
    if (!result.resume_suggestions.length) detailError.value = '暂无通过原文校验的改写，可稍后重试。'
  } catch (cause) {
    if (run === generation && !isAbort(cause)) detailError.value = cause instanceof Error ? cause.message : String(cause)
  } finally {
    if (run === generation) detailLoading.value = null
  }
}
function showSavedReport(saved: SavedRun) { loadLibraryReport(saved) }
function removeSavedReport(id: string) {
  if (savedRun.value?.id === id) loadLibraryReport(null)
}
async function retrySavedJob(index: number) {
  if (!savedRun.value || retrying.value !== null) return false
  const run = generation
  retryController?.abort(); retryController = new AbortController()
  const signal = retryController.signal
  retrying.value = index; retryError.value = ''
  try {
    const result = await libraryRequest<SavedRun>(`/runs/${savedRun.value.id}/retry/${index}`, 'POST', undefined, signal)
    if (run !== generation || signal.aborted) return false
    showSavedReport(result)
    return true
  } catch (cause) {
    if (run === generation && !isAbort(cause)) retryError.value = cause instanceof Error ? cause.message : String(cause)
    return false
  } finally {
    if (run === generation) retrying.value = null
  }
}
function clearInput() { if (loading.value) return; jobs.value = [{ text: '', source: '' }]; error.value = '' }
function loadExample() {
 if (loading.value) return
 jobs.value = [ { text: 'Title: Python Backend Intern\nRequired skills: Python, FastAPI\nPreferred skills: Docker\nResponsibilities: Build Python APIs.\nBenefits: Mentoring and flexible hours.', source: '' },
 { text: 'Title: Agent Intern\nRequired skills: Python, LangGraph\nPreferred skills: RAG\nResponsibilities: Build agent workflows.', source: '' } ]
}
async function analyze(resumeId: string | undefined, preferences?: Record<string, unknown>) {
 if (loading.value) return
 error.value = ''
 const rows = jobs.value.filter(row => row.text.trim()).map(row => ({ text: row.text.trim(), source: row.source.trim() }))
 if (!resumeId) { error.value = '请先保存当前简历。'; return }
 const snapshot: AnalysisSnapshot = { resumeId, rows, advice: needAdvice.value, preferences }
 if (!rows.length) { error.value = '请至少填写一个岗位 JD。'; return }
 if (rows.some(row => { if (!row.source) return false; try { return !['http:', 'https:'].includes(new URL(row.source).protocol) } catch { return true } })) { error.value = '来源链接需为有效的 http:// 或 https:// 地址。'; return }
 const run = ++generation
 controller?.abort(); abortSecondary(); controller = new AbortController()
 loading.value = true; elapsed.value = 0; stopTimer(); timer = setInterval(() => elapsed.value++, 1000)
 try {
   progressText.value = ''
   const result = await requestAnalysis(snapshot, controller.signal, text => { if (run === generation) progressText.value = text })
   if (run !== generation) return
   submitted.value = snapshot; report.value = result; deepDives.value = {}; activeIndex.value = null
   detailLoading.value = null; detailError.value = ''
   savedRun.value = null; prepByJob.value = {}; prepLoading.value = null; prepError.value = ''
   retrying.value = null; retryError.value = ''
 } catch (cause) { if (run === generation && !(cause instanceof DOMException && cause.name === 'AbortError')) error.value = cause instanceof Error ? cause.message : String(cause) }
 finally { if (run === generation) { loading.value = false; stopTimer() } }
}
async function prepare() {
  const index = activeIndex.value
  if (index === null || !savedRun.value || prepLoading.value !== null) return
  const run = generation
  prepController?.abort(); prepController = new AbortController()
  const signal = prepController.signal
  prepLoading.value = index; prepError.value = ''
  try {
    const result = await libraryRequest<Preparation>(`/runs/${savedRun.value.id}/prepare/${index}`, 'GET', undefined, signal)
    if (run === generation && !signal.aborted) prepByJob.value = { ...prepByJob.value, [index]: result }
  } catch (cause) { if (run === generation && !isAbort(cause)) prepError.value = cause instanceof Error ? cause.message : String(cause) }
  finally { if (run === generation) prepLoading.value = null }
}
function downloadReport(format: 'json' | 'md') {
 if (!report.value) return
 const snapshot = { ...report.value } as Report & { detail_token?: string }
 delete snapshot.detail_token
 const bundle = { report: snapshot, detail_reports: deepDives.value, conditions: conditions.value }
 const json = JSON.stringify(bundle, null, 2)
 const content = format === 'json' ? json : markdown(snapshot, deepDives.value, conditions.value, statusLabel.value)
 const url = URL.createObjectURL(new Blob([content], { type: format === 'json' ? 'application/json;charset=utf-8' : 'text/markdown;charset=utf-8' }))
 const link = document.createElement('a'); link.href = url; link.download = `jobpilot-${report.value.request_id}.${format}`; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000)
}
return { progressText, MAX_JOBS, apiBaseUrl, jobs, needAdvice, loading, error, report, activeIndex, statusLabel, cards, deliveryList, activeCard, activeDetail, elapsed, addJob, removeJob, jobTitle, jobCompany, scoreText, scoreNote, openDetail, closeDetail, analyze, loadExample, clearInput, downloadReport, showSavedReport, removeSavedReport, submitted, savedRun, conditions, retrySavedJob, retrying, retryError, prepare, prepByJob, prepLoading, prepError, loadDetail, detailLoading, detailError }
}
