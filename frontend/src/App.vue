<script setup lang="ts">
import { computed, ref, nextTick, watch, onMounted, onUnmounted } from "vue"
import { useJobPilot } from "./useJobPilot"
import ReportSummary from "./components/ReportSummary.vue"
import ScoreBreakdown from './components/ScoreBreakdown.vue'
import LibraryPanel from "./components/LibraryPanel.vue"
import JobImporter from "./components/JobImporter.vue"
import { conditionLabels, libraryRequest } from "./library"
import type { JobDraft, SavedResume, SavedRun } from "./library"
import PreparationPanel from './components/PreparationPanel.vue'
import InterviewPanel from './components/InterviewPanel.vue'
import SkillGapPanel from './components/SkillGapPanel.vue'
import PersonalMaterials from './components/PersonalMaterials.vue'
import VariantEditor from './components/VariantEditor.vue'
import ApplicationKit from './components/ApplicationKit.vue'
import CompanyNotes from './components/CompanyNotes.vue'
import InterviewPractice from './components/InterviewPractice.vue'
import FactCandidates from './components/FactCandidates.vue'
import { listPriorities, priorityLabels } from './kits'
import type { JobPriority } from './kits'
import { useImportDraft } from './importDraft'
const { progressText, MAX_JOBS, apiBaseUrl, jobs, needAdvice, loading, error, report, activeIndex, statusLabel, cards, deliveryList, activeCard, activeDetail, elapsed, addJob, removeJob, jobTitle, jobCompany, scoreText, scoreNote, openDetail, closeDetail, analyze, loadExample, clearInput, downloadReport, showSavedReport, removeSavedReport, submitted, savedRun, conditions, retrySavedJob, retrying, retryError, prepare, prepByJob, prepLoading, prepError, loadDetail, detailLoading, detailError } = useJobPilot()
const view = ref<'analyze' | 'jobs' | 'history' | 'applications'>('jobs')
const activeResume = ref<SavedResume | null>(null)
const historyVersion = ref(0)
const variantRefresh = ref(0)
const conditionFilter = ref<'all' | 'no-conflict' | 'fit'>('all')
const detailSection = ref<'match' | 'materials' | 'interview'>('match')
const LEARNING_WARNING = /知识库素材不足|学习任务|学习计划/
const visibleWarnings = computed(() => (report.value?.warnings || []).filter(warning => !LEARNING_WARNING.test(warning)))
const detailWarnings = computed(() => (activeDetail.value?.warnings || []).filter(warning => !LEARNING_WARNING.test(warning)))
const filteredCards = computed(() => cards.value.filter(card => {
  const checks = conditions.value[card.index] || []
  if (conditionFilter.value === 'fit') return !!checks.length && checks.every(check => check.status === 'fit')
  if (conditionFilter.value === 'no-conflict') return !checks.some(check => check.status === 'conflict')
  return true
}))
const eligibleDelivery = computed(() => deliveryList.value.filter(card => filteredCards.value.some(item => item.index === card.index)))
const deliveryOrder = ref<'score' | 'priority'>('score')
const priorities = ref<JobPriority[]>([])
const orderedDelivery = computed(() => {
  if (deliveryOrder.value === 'score' || !priorities.value.length) return eligibleDelivery.value
  const ranks = new Map(priorities.value.map((item, index) => [item.job_index, index]))
  return [...eligibleDelivery.value].sort((a, b) =>
    (ranks.get(a.index) ?? 999) - (ranks.get(b.index) ?? 999) || a.index - b.index,
  )
})
function priorityFor(index: number) {
  return priorities.value.find(item => item.job_index === index) || null
}
async function setDeliveryOrder(value: 'score' | 'priority') {
  deliveryOrder.value = value
  if (value === 'priority' && savedRun.value && !priorities.value.length) {
    try { priorities.value = await listPriorities(savedRun.value.id) }
    catch (cause) { retryError.value = cause instanceof Error ? cause.message : String(cause) }
  }
}
const activeLibraryJob = computed(() => {
  const run = savedRun.value
  const index = activeCard.value?.index
  if (!run || index === undefined || !Number.isInteger(index)) return null
  const job = run.jobs[index]
  return job && typeof job.id === 'string' && job.id ? job : null
})
const listing = ref<HTMLElement>()
const detail = ref<HTMLElement>()
let trigger: HTMLElement | null = null
watch(report, () => { conditionFilter.value = 'all' })
watch(activeIndex, () => { detailSection.value = 'match' })
async function inspect(index: number, event: Event) {
  trigger = event.currentTarget as HTMLElement
  openDetail(index)
  await nextTick()
  detail.value?.focus()
  detail.value?.scrollIntoView({ block: 'start' })
}
async function backToJobs() {
  closeDetail()
  await nextTick()
  if (trigger?.isConnected) trigger.focus()
  else listing.value?.focus()
}
function openSaved(run: SavedRun) {
  conditionFilter.value = 'all'
  priorities.value = []
  showSavedReport(run)
  view.value = 'history'
}
async function retryJob(index: number) {
  if (await retrySavedJob(index)) {
    conditionFilter.value = 'all'
    historyVersion.value++
  }
}
function emptyJobIndex() {
  return jobs.value.findIndex(row => !row.text.trim() && !row.source.trim())
}
const canImport = computed(() => jobs.value.length < MAX_JOBS.value || emptyJobIndex() >= 0)
function acceptImportedJob(draft: JobDraft) {
  const row = { ...draft, source: draft.source || '' }
  const index = emptyJobIndex()
  if (index >= 0) jobs.value[index] = row
  else if (jobs.value.length < MAX_JOBS.value) jobs.value.push(row)
  else return false
  return true
}
const { pending: pendingImport, accept: acceptImport, dismiss: dismissImport } = useImportDraft()
const importNotice = ref('')
function confirmImport() {
  if (!canImport.value) {
    importNotice.value = '岗位数量已达上限，删除一项后再带入。'
    return
  }
  const draft = acceptImport()
  if (!draft) return
  if (!acceptImportedJob(draft)) {
    importNotice.value = '岗位数量已达上限，删除一项后再带入。'
    return
  }
  importNotice.value = ''
  view.value = 'analyze'
}

let hashReady = false
async function restoreHash() {
  const params = new URLSearchParams(window.location.hash.slice(1))
  const target = params.get('view')
  if (target && ['analyze', 'jobs', 'history', 'applications'].includes(target)) {
    view.value = target as typeof view.value
  }
  const section = params.get('section')
  if (section && ['match', 'materials', 'interview'].includes(section)) {
    detailSection.value = section as typeof detailSection.value
  }
  const runId = params.get('run')
  if (runId && runId !== savedRun.value?.id) {
    try {
      const run = await libraryRequest<SavedRun>(`/runs/${runId}`)
      openSaved(run)
    } catch {
      view.value = 'history'
      hashReady = true
      return
    }
  }
  const index = Number(params.get('job'))
  if (params.has('job') && Number.isInteger(index) && index >= 0) activeIndex.value = index
  hashReady = true
}
function writeHash() {
  if (!hashReady) return
  const params = new URLSearchParams()
  params.set('view', view.value)
  if (savedRun.value) params.set('run', savedRun.value.id)
  if (activeIndex.value !== null) {
    params.set('job', String(activeIndex.value))
    params.set('section', detailSection.value)
  }
  window.history.replaceState(null, '', `#${params.toString()}`)
}
watch([view, savedRun, activeIndex, detailSection], writeHash)
onMounted(() => {
  void restoreHash()
  window.addEventListener('hashchange', restoreHash)
})
onUnmounted(() => window.removeEventListener('hashchange', restoreHash))
</script>

<template>
  <main class="shell">
    <div v-if="pendingImport" class="import-draft-banner" role="alert">
      <div>
        <strong>收到岗位草稿</strong>
        <span v-if="pendingImport.draft.title">：{{ pendingImport.draft.title }}</span>
        <span v-if="pendingImport.draft.company"> · {{ pendingImport.draft.company }}</span>
        <span v-if="pendingImport.draft.city"> · {{ pendingImport.draft.city }}</span>
        <p class="muted">来自浏览器扩展。确认后填入下方编辑器，可核对后分析或保存。</p>
      </div>
      <div class="import-draft-actions">
        <button class="primary" type="button" @click="confirmImport">带入编辑器</button>
        <button class="ghost" type="button" @click="dismissImport">忽略</button>
      </div>
    </div>
    <p v-if="importNotice" class="error" role="status">{{ importNotice }}</p>
    <header class="hero">
      <div>
        <p class="eyebrow">JOBPILOT / V1.1</p>
        <h1>岗位分析工作台</h1>
        <p class="subtitle">导入并分析新岗位，或从岗位库挑选已保存的岗位对比。</p>
      </div>
      <span class="api-status">API {{ apiBaseUrl }}</span>
    </header>

    <nav class="library-toolbar" aria-label="工作台导航">
      <button class="ghost" :aria-pressed="view === 'analyze'" @click="view = 'analyze'">即时分析</button>
      <button class="ghost" :aria-pressed="view === 'jobs'" @click="view = 'jobs'">我的岗位</button>
      <button class="ghost" :aria-pressed="view === 'history'" @click="view = 'history'">对比历史</button>
      <button class="ghost" :aria-pressed="view === 'applications'" @click="view = 'applications'">投递看板</button>
    </nav>
    <LibraryPanel
      v-model:active-resume="activeResume"
      v-model:selected-run="savedRun"
      :view="view"
      :history-version="historyVersion"
      @report="openSaved"
      @analyze-view="view = 'analyze'"
      @removed="removeSavedReport"
    >
      <template #instant-editor="{ saveJob, libraryBusy, preferences }">
        <form class="instant-editor" aria-labelledby="instant-editor-title" novalidate @submit.prevent="analyze(activeResume?.id, preferences)">
          <header class="instant-editor-header">
            <div>
              <h3 id="instant-editor-title">分析新岗位</h3>
              <p>粘贴 JD、读取链接或识别截图，核对后分析或保存。</p>
            </div>
            <button class="ghost" type="button" :disabled="loading" @click="loadExample">载入岗位示例</button>
          </header>

          <JobImporter :disabled="loading || libraryBusy || !canImport" :fill-job="acceptImportedJob" />

          <div class="instant-job-fields">
            <div v-for="(row, index) in jobs" :key="index" class="instant-job">
              <div class="instant-job-heading">
                <label :for="`instant-jd-${index}`">{{ jobs.length === 1 ? '岗位描述（JD）' : `岗位 ${index + 1} 的描述（JD）` }}</label>
                <button v-if="jobs.length > 1" class="link-button" type="button" @click="removeJob(index)">删除</button>
              </div>
              <textarea :id="`instant-jd-${index}`" v-model="row.text" placeholder="粘贴岗位描述（JD）" :rows="jobs.length === 1 ? 9 : 6" />
              <label class="instant-source">
                <span>来源链接 <small>可选</small></span>
                <input v-model="row.source" class="link-input" type="url" placeholder="例如 https://example.com/jobs/123" />
              </label>
              <button class="ghost instant-save" type="button" :disabled="loading || libraryBusy || !row.text.trim()"
                @click="saveJob({ ...row, text: row.text.trim(), source: row.source.trim() || null })">保存到岗位库</button>
            </div>
          </div>

          <div class="instant-add">
            <button class="link-button" type="button" :disabled="jobs.length >= MAX_JOBS" @click="addJob">＋ 添加岗位</button>
            <span v-if="jobs.length > 1">{{ jobs.length }} / {{ MAX_JOBS }} 个岗位</span>
          </div>

          <footer class="instant-actions">
            <label class="checkbox"><input v-model="needAdvice" type="checkbox" />生成简历建议</label>
            <div class="instant-buttons">
              <button class="ghost" type="button" :disabled="loading" @click="clearInput">清除输入</button>
              <button class="primary" type="submit" :disabled="loading || !activeResume">{{ loading ? '分析中…' : '开始分析' }}</button>
            </div>
          </footer>
          <p v-if="loading" class="instant-feedback muted" role="status">{{ progressText || '分析中' }}，已等待 {{ elapsed }} 秒。多岗位和首次模型加载可能需要数分钟。</p>
          <p v-if="error" class="instant-feedback error" role="alert">{{ error }}</p>
        </form>
      </template>
    </LibraryPanel>

    <section class="workspace">
      <template v-if="(view === 'analyze' && submitted) || (view === 'history' && savedRun)">
      <ReportSummary v-if="report" :report="report" />
      <section v-if="report" ref="listing" tabindex="-1" class="panel report-panel">
        <div class="section-heading">
          <span>03</span>
          <h2>岗位清单</h2>
          <button class="ghost" @click="downloadReport('json')">下载 JSON</button>
          <button class="ghost" @click="downloadReport('md')">下载 Markdown</button>
          <strong>{{ statusLabel }}</strong>
        </div>
        <div v-if="report.batch_statistics" class="stat-row">
          <span>共 {{ report.batch_statistics.total_jobs }} 个岗位</span>
          <span>匹配成功 {{ report.match_results.length }}</span>
          <span>解析失败 {{ report.batch_statistics.failed_jobs }}</span>
          <span>匹配失败 {{ Object.keys(report.match_errors || {}).length }}</span>
        </div>
        <p v-if="report.status !== 'success'" class="muted">请求编号 {{ report.request_id }}</p>
        <p v-if="retryError" class="error" role="alert">{{ retryError }}</p>

        <label v-if="Object.values(conditions).some(checks => checks.length)">硬条件筛选
          <select v-model="conditionFilter">
            <option value="all">全部岗位</option><option value="no-conflict">排除明确冲突</option><option value="fit">只看明确符合</option>
          </select>
        </label>
        <div v-if="filteredCards.length" class="card-grid">
          <article
            v-for="card in filteredCards"
            :key="`card-${card.index}`"
            class="job-card"
            :class="{ 'job-card-failed': !!card.error, 'job-card-active': activeIndex === card.index }"
          >
            <header class="job-card-head">
              <div>
                <h3>{{ jobTitle(card) }}</h3>
                <p class="muted">{{ jobCompany(card) }}</p>
              </div>
              <div class="job-card-score">
                <b>{{ scoreText(card) }}</b>
                <small>匹配分</small>
              </div>
            </header>
            <p v-if="card.match?.information_level" class="muted">信息{{ card.match.information_level }} · {{ Object.keys(card.match.score_components || {}).length }} 个可评分维度</p>
            <p v-if="scoreNote(card)" class="muted card-empty">{{ scoreNote(card) }}</p>
            <ul v-if="conditions[card.index]?.length" class="compact-list">
              <li v-for="check in conditions[card.index]" :key="check.key">
                <b>{{ conditionLabels[check.status] }}</b> · {{ check.detail }}
              </li>
            </ul>
            <template v-if="card.error">
              <p class="card-error">{{ card.matchFailed ? '匹配失败' : '解析失败' }}：{{ card.error }}</p>
              <button v-if="savedRun" class="ghost" :disabled="retrying !== null" @click="retryJob(card.index)">
                {{ retrying === card.index ? '重试中…' : '单独重试' }}
              </button>
            </template>
            <template v-else>
              <ul class="point-list pros">
                <li v-for="(point, pointIndex) in card.pros.slice(0, 2)" :key="`pro-${pointIndex}`">
                  <span class="mark">优</span>{{ point.summary }}
                </li>
              </ul>
              <ul class="point-list cons">
                <li v-for="(point, pointIndex) in card.cons.slice(0, 2)" :key="`con-${pointIndex}`">
                  <span class="mark">忧</span>{{ point.summary }}
                </li>
              </ul>
              <p v-if="!card.pros.length && !card.cons.length" class="muted card-empty">
                {{ savedRun && !report.pros_cons.length ? '快速分析未包含岗位优缺点' : '暂无可核验的岗位优缺点' }}
              </p>
              <p class="muted card-gaps">能力差距 {{ card.gaps.length }} 项</p>
              <div class="job-card-foot">
                <a
                  v-if="card.job?.source_url"
                  class="source-link"
                  :href="card.job.source_url"
                  target="_blank"
                  rel="noreferrer noopener"
                >查看招聘原页</a>
                <button class="ghost" type="button" @click="inspect(card.index, $event)">查看详情</button>
              </div>
            </template>
          </article>
        </div>
        <p v-else class="muted">没有可展示的岗位。</p>

        <p v-if="visibleWarnings.length" class="warning">{{ visibleWarnings.join('；') }}</p>
        <p v-if="report.errors?.length" class="error">{{ report.errors.join('；') }}</p>
      </section>

      <section v-if="report && orderedDelivery.length" class="panel report-panel">
        <div class="section-heading"><span>04</span><h2>投递清单</h2>
          <select :value="deliveryOrder" aria-label="投递清单排序" @change="setDeliveryOrder(($event.target as HTMLSelectElement).value as 'score' | 'priority')">
            <option value="score">按匹配分</option><option value="priority">按处理顺序</option>
          </select>
        </div>
        <ol class="delivery-list">
          <li v-for="card in orderedDelivery" :key="`delivery-${card.index}`">
            <div class="delivery-main">
              <b>{{ jobTitle(card) }}</b>
              <span class="muted">{{ jobCompany(card) }}</span>
              <span v-if="conditions[card.index]?.some(c => c.status === 'conflict')" class="condition-flag">存在条件冲突</span>
              <span v-else-if="conditions[card.index]?.some(c => c.status === 'unknown')" class="muted">条件待核实</span>
              <span v-if="card.match?.information_level === '有限'" class="muted">评分信息有限</span>
              <span v-if="deliveryOrder === 'priority' && priorityFor(card.index)" class="muted">
                {{ priorityLabels[priorityFor(card.index)!.bucket] }} · {{ priorityFor(card.index)!.next_action }}
              </span>
            </div>
            <strong class="delivery-score">{{ scoreText(card) }}</strong>
            <a
              v-if="card.job?.source_url"
              class="source-link"
              :href="card.job.source_url"
              target="_blank"
              rel="noreferrer noopener"
            >原页</a>
            <span v-else class="muted">无来源链接</span>
            <button class="link-button" type="button" @click="inspect(card.index, $event)">详情</button>
          </li>
        </ol>
        <p class="muted delivery-note">本工具只生成投递清单，不会自动投递，请自行决定并前往原页投递。</p>
      </section>

      <section v-if="activeCard" ref="detail" tabindex="-1" class="panel report-panel detail-panel">
        <div class="section-heading">
          <span>05</span>
          <h2>岗位详情 · {{ jobTitle(activeCard) }}</h2>
          <button class="link-button" type="button" @click="backToJobs">返回清单</button>
        </div>

        <div class="detail-tabs" role="group" aria-label="岗位详情分区">
          <button class="ghost" :aria-pressed="detailSection === 'match'" @click="detailSection = 'match'">匹配依据</button>
          <button class="ghost" :aria-pressed="detailSection === 'materials'" @click="detailSection = 'materials'">简历与材料</button>
          <button class="ghost" :aria-pressed="detailSection === 'interview'" @click="detailSection = 'interview'">面试</button>
        </div>
        <p v-if="savedRun && !activeLibraryJob" class="warning" role="status">
          当前历史报告缺少该岗位的存档快照。已有报告与学历依据仍可查看；生成、绑定及公司资料功能已停用。
        </p>
        <template v-if="detailSection === 'match'">
        <ScoreBreakdown v-if="activeCard.match" :match="activeCard.match" />
        <div v-if="conditions[activeCard.index]?.length" class="result-block">
          <h3>岗位条件与依据</h3>
          <ul><li v-for="check in conditions[activeCard.index]" :key="check.key">
            {{ conditionLabels[check.status] }} · {{ check.detail }}
            <blockquote v-if="check.evidence">{{ check.evidence.quote }}（{{ check.evidence.locator }}）</blockquote>
            <blockquote v-for="item in check.additional_evidence" :key="item.source_id + item.locator + item.quote">{{ item.quote }}（{{ item.source_id.startsWith('resume:') ? '简历' : 'JD' }} · {{ item.locator }}）</blockquote>
          </li></ul>
        </div>
        <p v-if="activeCard.job?.source_url" class="detail-source">
          JD 来源：<a :href="activeCard.job.source_url" target="_blank" rel="noreferrer noopener">{{ activeCard.job.source_url }}</a>
        </p>

        <details v-if="activeCard.job" class="result-block">
          <summary>岗位画像与 JD 原文证据</summary>
          <p>学历要求：{{ activeCard.job.education_requirement || '未提取到明确的学历要求' }}</p>
          <p>经验要求：{{ activeCard.job.experience_requirement || 'JD 未明确或未提取' }}</p>
          <p class="muted">学历与经验需结合原文核对，不混入技能匹配分。</p>
          <ul><li v-for="item in activeCard.job.responsibilities" :key="item">{{ item }}</li></ul>
          <blockquote v-for="e in activeCard.job.evidence" :key="e.locator + e.quote">{{ e.quote }}（{{ e.locator }}）</blockquote>
        </details>
        <div v-if="activeCard.match" class="score-grid">
          <div><small>匹配分数（非录用概率）</small><b>{{ scoreText(activeCard) }}</b></div>
          <div>
            <small>已匹配必需技能</small>
            <p>{{ (activeCard.match.matched_required_skills || []).join('、') || '无' }}</p>
            <small>缺失必需技能</small>
            <p>{{ (activeCard.match.missing_required_skills || []).join('、') || '无' }}</p>
          </div>
          <div>
            <small>已匹配加分技能</small>
            <p>{{ (activeCard.match.matched_preferred_skills || []).join('、') || '无' }}</p>
            <small>缺失加分技能</small>
            <p>{{ (activeCard.match.missing_preferred_skills || []).join('、') || '无' }}</p>
          </div>
        </div>
        <p v-if="scoreNote(activeCard)" class="muted">{{ scoreNote(activeCard) }}</p>

        <details v-if="activeCard.match" class="result-block">
          <summary>评分依据与维度</summary>
          <p v-if="activeCard.match.information_level">评分版本 {{ activeCard.match.score_version }} · 信息{{ activeCard.match.information_level }}，仅反映可用证据范围。</p>
          <p v-for="(level, name) in activeCard.match.skill_levels" :key="name">{{ name }} · {{ level }}</p>
          <p>必需覆盖率：{{ activeCard.match.matched_required_skills.length + activeCard.match.missing_required_skills.length ? (activeCard.match.required_skill_coverage * 100).toFixed(0) + '%' : '不适用' }}</p>
          <p>加分覆盖率：{{ activeCard.match.matched_preferred_skills.length + activeCard.match.missing_preferred_skills.length ? (activeCard.match.preferred_skill_coverage * 100).toFixed(0) + '%' : '不适用' }}</p>
          <p>项目相关性：{{ activeCard.match.project_similarity_available ? (activeCard.match.project_similarity * 100).toFixed(1) + '%' : '不适用' }}</p>
          <ul><li v-for="item in activeCard.match.evidence" :key="item">{{ item }}</li></ul>
        </details>
        <div v-if="!savedRun || report?.pros_cons.length" class="split">
          <div class="result-block">
            <h3>优点</h3>
            <ul v-if="activeCard.pros.length" class="point-list detail-points pros">
              <li v-for="(point, pointIndex) in activeCard.pros" :key="`dpro-${pointIndex}`">
                <b>{{ point.summary }}</b>
                <p class="item-text">{{ point.detail }}</p>
                <p v-if="point.evidence?.length" class="item-source">
                  JD 依据：{{ point.evidence[0].locator }}
                </p>
              </li>
            </ul>
            <p v-else class="muted">未从 JD 中提取到优点。</p>
          </div>
          <div class="result-block">
            <h3>缺点</h3>
            <ul v-if="activeCard.cons.length" class="point-list detail-points cons">
              <li v-for="(point, pointIndex) in activeCard.cons" :key="`dcon-${pointIndex}`">
                <b>{{ point.summary }}</b>
                <p class="item-text">{{ point.detail }}</p>
                <p v-if="point.evidence?.length" class="item-source">
                  JD 依据：{{ point.evidence[0].locator }}
                </p>
              </li>
            </ul>
            <p v-else class="muted">未从 JD 中提取到缺点。</p>
          </div>
        </div>

        <SkillGapPanel
          :key="(savedRun?.id || report?.request_id || 'instant') + ':' + activeCard.index"
          :gaps="activeCard.gaps"
        />

        <div v-if="activeDetail?.resume_suggestions?.length" class="result-block">
          <h3>简历建议</h3>
          <ul class="item-list suggestion-list">
            <li v-for="(item, itemIndex) in activeDetail.resume_suggestions" :key="`suggestion-${itemIndex}`" class="suggestion-card">
              <div class="suggestion-head">
                <span class="tag">建议 {{ itemIndex + 1 }}</span>
                <span v-if="item.candidate_evidence?.[0]?.locator" class="muted">定位：{{ item.candidate_evidence[0].locator }}</span>
              </div>
              <div class="suggestion-diff">
                <p class="suggestion-before"><strong>原文：</strong>{{ item.original_text }}</p>
                <p class="suggestion-after"><strong>建议：</strong>{{ item.suggested_text }}</p>
              </div>
              <p class="item-source"><strong>修改理由：</strong>{{ item.reason }}</p>
              <div v-if="item.questions_to_confirm?.length" class="suggestion-actions">
                <small class="muted">待核实的经历细节</small>
                <ul class="sub-list">
                  <li v-for="(question, questionIndex) in item.questions_to_confirm" :key="questionIndex">
                    {{ question }}
                  </li>
                </ul>
              </div>
            </li>
          </ul>
        </div>
        <div v-else-if="submitted || savedRun" class="result-block">
          <button class="ghost" type="button" :disabled="detailLoading !== null" @click="loadDetail(activeCard.index)">
            {{ detailLoading === activeCard.index ? '生成简历建议中…' : '生成简历建议' }}
          </button>
          <p v-if="detailError" class="error" role="alert">{{ detailError }}</p>
        </div>
        <p v-if="detailWarnings.length" class="warning">{{ detailWarnings.join('；') }}</p>
        <p v-if="activeDetail?.errors?.length" class="error">{{ activeDetail.errors.join('；') }}</p>
        </template>
      </section>

      <PersonalMaterials v-if="activeCard && detailSection === 'materials' && activeCard.gaps.length" :key="report?.request_id + '-' + activeCard.index" :gaps="activeCard.gaps" />
      <section v-if="savedRun && activeCard && detailSection === 'materials' && view === 'history'" class="panel report-panel">
        <p v-if="prepError" class="error" role="alert">{{ prepError }}</p>
        <button class="primary" :disabled="prepLoading !== null || !activeLibraryJob" @click="prepare">生成投递准备清单</button>
        <PreparationPanel v-if="prepByJob[activeCard.index]" :key="activeCard.index" :prep="prepByJob[activeCard.index]" />
      </section>

      <InterviewPanel v-if="savedRun && activeCard && detailSection === 'interview' && view === 'history'" :key="savedRun.id + ':' + activeCard.index" :run-id="savedRun.id" :index="activeCard.index" />
      <CompanyNotes v-if="savedRun && activeCard && activeLibraryJob && detailSection === 'interview' && view === 'history'" :key="activeLibraryJob.id" :job-id="activeLibraryJob.id" />
      <InterviewPractice v-if="savedRun && activeCard && activeLibraryJob && detailSection === 'interview' && view === 'history'" :key="savedRun.id + ':' + activeCard.index" :run-id="savedRun.id" :index="activeCard.index" />
      <FactCandidates v-if="savedRun && activeCard && activeLibraryJob && detailSection === 'materials' && view === 'history'" :key="savedRun.id + ':facts:' + activeCard.index" :run-id="savedRun.id" />
      <VariantEditor v-if="savedRun && activeCard && activeLibraryJob && detailSection === 'materials'" :key="savedRun.id + ':' + activeCard.index" :run-id="savedRun.id" :index="activeCard.index" @approved="variantRefresh++" />
      <ApplicationKit v-if="savedRun && activeCard && activeLibraryJob && detailSection === 'materials'" :key="savedRun.id + ':' + activeCard.index" :run-id="savedRun.id" :index="activeCard.index" :job-id="activeLibraryJob.id" :variant-refresh="variantRefresh" :resume-name="savedRun.resume_name" />
      </template>

      <section v-if="!report && view === 'analyze'" class="panel report-panel empty-state">
        <p class="muted">填写简历并至少导入一个 JD，开始后会得到岗位清单、投递清单与每个岗位的详情。</p>
      </section>
    </section>
  </main>
</template>

<style scoped>
.condition-flag { color: #914609; font-weight: 600; }
.detail-panel { scroll-margin-top: 14px; }
.instant-editor {
  min-width: 0;
  border: 1px solid #dfe9e5;
  border-radius: 12px;
  background: #fff;
  padding: clamp(13px, 2vw, 20px);
}

.instant-editor-header,
.instant-job-heading,
.instant-add,
.instant-actions,
.instant-buttons {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.instant-editor-header {
  align-items: flex-start;
  flex-wrap: wrap;
  padding-bottom: 20px;
  margin-bottom: 22px;
  border-bottom: 1px solid #e6eceb;
}

.instant-editor-header h3 {
  margin: 0;
  font-size: 18px;
  line-height: 1.35;
}

.instant-editor-header p {
  margin: 6px 0 0;
  color: #546478;
  font-size: 14px;
  line-height: 1.65;
}

.instant-editor-header .ghost,
.instant-buttons .ghost,
.instant-buttons .primary {
  margin: 0;
  min-height: 42px;
  padding: 9px 16px;
  white-space: nowrap;
}

.instant-job-fields {
  display: grid;
  gap: 22px;
}

.instant-job + .instant-job {
  border-top: 1px solid #e6eceb;
  padding-top: 20px;
}

.instant-job-heading,
.instant-source > span {
  font-size: 14px;
  font-weight: 650;
}

.instant-job-heading { margin-bottom: 8px; }

.instant-job textarea {
  display: block;
  min-height: 128px;
  padding: 13px 14px;
  border-color: #ced9df;
  background: #fbfcfd;
  font-size: 14px;
  line-height: 1.65;
}

.instant-job textarea:focus { background: white; }

.instant-source {
  display: grid;
  gap: 7px;
  margin-top: 14px;
}

.instant-source small {
  margin-left: 4px;
  color: #617085;
  font-size: 12px;
  font-weight: 500;
}

.instant-source .link-input { margin: 0; min-height: 42px; font-size: 14px; }
.instant-save.ghost { margin-top: 10px; padding: 8px 12px; font-size: 13px; }

.instant-add {
  margin-top: 16px;
  color: #617085;
  font-size: 13px;
}

.instant-add .link-button {
  min-height: 36px;
  font-size: 14px;
  font-weight: 700;
  text-decoration: none;
}

.instant-add .link-button:hover { text-decoration: underline; }

.instant-actions {
  flex-wrap: wrap;
  margin-top: 14px;
  padding-top: 16px;
  border-top: 1px solid #e6eceb;
}

.instant-actions .checkbox { color: #405369; font-size: 14px; }
.instant-buttons { margin-left: auto; }
.instant-buttons .primary { min-width: 112px; }
.instant-feedback { margin: 14px 0 0; font-size: 14px; line-height: 1.55; }

.instant-editor button:disabled { cursor: not-allowed; }

.suggestion-card { display: grid; gap: 8px; }
.suggestion-head { display: flex; align-items: center; gap: 10px; font-size: 12px; }
.suggestion-diff { display: grid; gap: 6px; }
.suggestion-before,
.suggestion-after {
  margin: 0;
  padding: 8px 10px;
  border-radius: 8px;
  font-size: 14px;
  line-height: 1.6;
}
.suggestion-before { background: #f6f8fa; color: #4a5a6e; }
.suggestion-after { background: #eef8f4; border-left: 3px solid #2e8b6e; color: #18212f; }
.suggestion-actions { display: grid; gap: 4px; padding-top: 2px; }

.import-draft-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin: 0 0 16px;
  padding: 12px 16px;
  border: 1px solid #b7d9cf;
  border-left: 4px solid #117a65;
  border-radius: 8px;
  background: #eef8f4;
}
.import-draft-banner .muted { margin: 4px 0 0; font-size: 12px; }
.import-draft-actions { display: flex; gap: 8px; }

@media (max-width: 540px) {
  .instant-editor-header { padding-bottom: 16px; margin-bottom: 16px; }
  .instant-actions { align-items: stretch; flex-direction: column; }
  .instant-buttons { width: 100%; margin-left: 0; }
  .instant-buttons > button { flex: 1; }
}
</style>
