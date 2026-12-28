<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { localDate } from '../library'
import {
  addEvent, addReminder, createAttempt, eventKindLabels, fetchTimeline, isoFromLocal, previewFeedback,
} from '../tracking'
import type { Attempt, EventKind, FeedbackPreview, Timeline } from '../tracking'
import { listVariants } from '../variants'
import type { VariantSummary } from '../variants'
import { listKits } from '../kits'
import type { ApplicationKit } from '../kits'
import InterviewPractice from './InterviewPractice.vue'

const props = defineProps<{ jobId: string }>()
const emit = defineEmits<{ changed: [jobId: string, attemptId: string] }>()

const timeline = ref<Timeline | null>(null)
const busy = ref(false)
const error = ref('')
const message = ref('')

const newChannel = ref('')
const kind = ref<EventKind>('submitted')
const occurredAt = ref('')
const note = ref('')
const reminderDue = ref('')
const feedbackText = ref('')
const feedback = ref<FeedbackPreview | null>(null)
const feedbackBusy = ref(false)
const variants = ref<VariantSummary[]>([])
const kits = ref<ApplicationKit[]>([])
const selectedVariant = ref('')
const selectedKit = ref('')
const sourceType = ref<'variant' | 'other' | 'unknown'>('unknown')
const showPractice = ref(false)

const eventKinds: EventKind[] = ['submitted', 'replied', 'written_test', 'interview', 'offer', 'rejected', 'withdrawn', 'closed', 'corrected']
const latestAttempt = computed<Attempt | null>(() => {
  const attempts = timeline.value?.attempts ?? []
  return attempts.length ? attempts[attempts.length - 1] : null
})
const approvedVariants = computed(() => variants.value.filter(item => item.state === 'approved'))
const approvedKits = computed(() => kits.value.filter(item => item.state === 'approved'))

async function perform(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true; error.value = ''; message.value = ''
  try { await action() }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}

async function load() {
  timeline.value = await fetchTimeline(props.jobId)
}
watch(() => props.jobId, () => perform(async () => {
  await load()
  const [variantList, kitList] = await Promise.all([listVariants(props.jobId), listKits(undefined, props.jobId)])
  variants.value = variantList
  kits.value = kitList
}), { immediate: true })

function recordAttempt() {
  return perform(async () => {
    const channel = newChannel.value.trim() || null
    const variant = approvedVariants.value.find(item => item.id === selectedVariant.value)
    await createAttempt(props.jobId, {
      channel,
      source_type: variant ? 'variant' : sourceType.value,
      variant_id: variant?.id || null,
      variant_revision: variant?.revision || null,
      kit_id: selectedKit.value || null,
    })
    newChannel.value = ''
    await load()
    message.value = '已新建一轮投递记录'
  })
}

function recordEvent() {
  if (!latestAttempt.value) return
  return perform(async () => {
    const occurred = isoFromLocal(occurredAt.value) || new Date().toISOString()
    await addEvent(latestAttempt.value!.id, {
      kind: kind.value, occurred_at: occurred,
      expected_revision: latestAttempt.value!.revision, note: note.value.trim(),
    })
    emit('changed', props.jobId, latestAttempt.value!.id)
    note.value = ''
    await load()
    message.value = '事件已记录'
  })
}

function recordReminder() {
  if (!latestAttempt.value) return
  return perform(async () => {
    const due = isoFromLocal(reminderDue.value)
    if (!due) throw new Error('请填写提醒时间')
    await addReminder(latestAttempt.value!.id, due)
    emit('changed', props.jobId, latestAttempt.value!.id)
    reminderDue.value = ''
    message.value = '提醒已添加'
  })
}

async function runFeedback() {
  const text = feedbackText.value.trim()
  if (!text || feedbackBusy.value) return
  feedbackBusy.value = true; error.value = ''
  try { feedback.value = await previewFeedback(text) }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { feedbackBusy.value = false }
}

function confirmCandidate(candidate: { event_kind: EventKind | null; date: string | null }) {
  if (!candidate.event_kind || !latestAttempt.value) return
  kind.value = candidate.event_kind
  occurredAt.value = candidate.date ? `${candidate.date}T09:00` : ''
  feedback.value = null
  feedbackText.value = ''
  message.value = candidate.date ? '已填入候选事件，请核对时间后保存' : '缺少绝对时间，请补全后再保存'
}
</script>

<template>
  <div class="result-block timeline">
    <h3>投递时间线</h3>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="message" role="status">{{ message }}</p>

    <details class="feedback-box">
      <summary>识别回执 / 面试 / 录用消息</summary>
      <p class="muted">粘贴一条招聘方消息，本地提取候选事件，不会上传到模型。</p>
      <div class="row">
        <textarea v-model="feedbackText" rows="3" placeholder="例如：感谢您投递，邀请您于 2026年1月15日 参加面试。" />
        <button class="ghost" :disabled="feedbackBusy || !feedbackText.trim()" @click="runFeedback">识别</button>
      </div>
      <ul v-if="feedback" class="compact-list">
        <li v-for="(candidate, index) in feedback.candidates" :key="index">
          <b>{{ candidate.event_kind ? eventKindLabels[candidate.event_kind] : '待确认' }}</b>
          {{ candidate.quote }}
          <small v-if="candidate.date" class="muted">（{{ candidate.date }}）</small>
          <small v-if="candidate.ambiguous" class="warning">需补全时间</small>
          <button class="link-button" type="button" :disabled="!candidate.event_kind || !latestAttempt" @click="confirmCandidate(candidate)">填入</button>
        </li>
      </ul>
      <p v-if="feedback && feedback.ambiguous_fields.length" class="muted">待确认：{{ feedback.ambiguous_fields.join('、') }}</p>
    </details>

    <div v-if="latestAttempt" class="result-block">
      <h4>记录事件（第 {{ latestAttempt.ordinal }} 轮）</h4>
      <div class="row">
        <label>事件类型
          <select v-model="kind">
            <option v-for="item in eventKinds" :key="item" :value="item">{{ eventKindLabels[item] }}</option>
          </select>
        </label>
        <label>发生时间 <input v-model="occurredAt" type="datetime-local" /></label>
      </div>
      <label>备注 <textarea v-model="note" rows="2" maxlength="2000" /></label>
      <button class="ghost" :disabled="busy" @click="recordEvent">保存事件</button>
      <div class="row reminder-row">
        <label>提醒时间 <input v-model="reminderDue" type="datetime-local" /></label>
        <button class="ghost" :disabled="busy" @click="recordReminder">添加提醒</button>
      </div>
    </div>

    <button v-if="latestAttempt?.variant_id" class="ghost" @click="showPractice = !showPractice">
      {{ showPractice ? '收起面试练习' : '继续面试练习' }}
    </button>
    <InterviewPractice v-if="showPractice && latestAttempt" :attempt-id="latestAttempt.id" :run-id="null" :index="0" />
    <div v-if="timeline" class="timeline-list">
      <div v-for="attempt in timeline.attempts" :key="attempt.id" class="attempt">
        <h4>第 {{ attempt.ordinal }} 轮
          <small class="muted">{{ attempt.channel || '未记录渠道' }}</small>
          <small v-if="attempt.applied_at" class="muted"> · 投递于 {{ localDate(attempt.applied_at) }}</small>
          <small v-if="attempt.outcome" class="muted"> · {{ eventKindLabels[attempt.outcome] || attempt.outcome }}</small>
          <small v-if="attempt.applied_at" class="muted"> · 已投版本：{{ attempt.variant_id ? `${attempt.variant_id.slice(0, 8)} · rev ${attempt.variant_revision}` : attempt.source_type === 'other' ? '其他简历' : '版本未知' }}</small>
        </h4>
        <ul class="compact-list">
          <li v-for="event in timeline.events.filter(item => item.attempt_id === attempt.id)" :key="event.id">
            <b>{{ eventKindLabels[event.kind] || event.kind }}</b>
            <span class="muted">{{ localDate(event.occurred_at) }}</span>
            <span v-if="event.note"> · {{ event.note }}</span>
          </li>
        </ul>
      </div>
    </div>
    <p v-if="timeline && !timeline.attempts.length" class="muted">尚未记录投递轮次。</p>

    <div class="row">
      <label>定稿版本（可选）
        <select v-model="selectedVariant" aria-label="实投定稿版本">
          <option value="">不绑定定稿</option>
          <option v-for="item in approvedVariants" :key="item.id" :value="item.id">{{ item.id.slice(0, 8) }} · rev {{ item.revision }}</option>
        </select>
      </label>
      <label>材料包（可选）
        <select v-model="selectedKit" aria-label="实投材料包">
          <option value="">不绑定材料包</option>
          <option v-for="item in approvedKits" :key="item.id" :value="item.id">{{ item.id.slice(0, 8) }} · rev {{ item.revision }}</option>
        </select>
      </label>
      <label v-if="!selectedVariant">来源类型
        <select v-model="sourceType" aria-label="实投来源类型">
          <option value="unknown">版本未知</option><option value="other">使用其他简历</option>
        </select>
      </label>
      <input v-model="newChannel" placeholder="渠道（可选），如 Boss直聘 / 官网 / 猎头" />
      <button class="ghost" :disabled="busy" @click="recordAttempt">记录新一轮投递</button>
    </div>
  </div>
</template>

<style scoped>
.row { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end; }
.row > label { display: grid; gap: 4px; font-size: 13px; }
.row input, .row select, .row textarea { margin: 0; }
.feedback-box { margin-bottom: 12px; }
.reminder-row { margin-top: 8px; }
.attempt { padding: 8px 0; border-top: 1px dashed #e0e7e6; }
.attempt h4 { margin: 4px 0 6px; }
.timeline-list { margin-top: 6px; }
.warning { color: #914609; font-weight: 600; }
</style>
