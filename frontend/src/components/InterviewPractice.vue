<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { addAnswer, createSession, debriefSession, deleteSession, exportSessionUrl, getSession, listSessions, starLabels } from '../interview'
import type { InterviewSession, PlanQuestion } from '../interview'

const props = defineProps<{ runId: string | null; index: number; attemptId?: string }>()
const session = ref<InterviewSession | null>(null)
const busy = ref(false)
const error = ref('')
const message = ref('')
const current = ref(0)
const answer = ref('')
const mode = ref<'local' | 'assisted'>('local')
const modelAuthorized = ref(false)
const lastTurn = ref<{ question: PlanQuestion; feedback: { grounded: string[]; suggestions: string[]; unverified: string[]; follow_up: string | null } } | null>(null)
const reflection = ref('')
const todos = ref('')

const question = computed(() => session.value?.plan.questions[current.value] ?? null)
watch(current, () => { modelAuthorized.value = false })

onMounted(async () => {
  try {
    const sessions = await listSessions(props.attemptId ? { attempt_id: props.attemptId } : { run_id: props.runId })
    session.value = sessions.find(item => item.job_index === props.index) || sessions[0] || null
  } catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
})

async function start() {
  if (busy.value) return
  busy.value = true; error.value = ''; message.value = ''
  try {
    session.value = await createSession(
      props.attemptId ? { attempt_id: props.attemptId } : { run_id: props.runId, job_index: props.index },
    )
    current.value = 0
    message.value = '面试练习已创建'
  }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}

async function submit() {
  if (!session.value || !question.value || !answer.value.trim()) return
  busy.value = true; error.value = ''
  try {
    const turn = await addAnswer(
      session.value.id, question.value.question_id, answer.value.trim(), mode.value,
      mode.value === 'assisted' && modelAuthorized.value,
    )
    session.value = await getSession(session.value.id)
    if (turn.degraded_reason) message.value = turn.degraded_reason
    lastTurn.value = null
    answer.value = ''
    if (!turn.degraded_reason) message.value = '回答已保存'
  }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}

function feedbackFor(qid: string) {
  return session.value?.turns.find(t => t.question_id === qid)?.feedback ?? null
}

async function debrief() {
  if (!session.value) return
  busy.value = true; error.value = ''
  try {
    session.value = await debriefSession(session.value.id, {
      actual_questions: [], reflection: reflection.value.trim(),
      todos: todos.value.split('\n').map(t => t.trim()).filter(Boolean),
    })
    message.value = '复盘已保存'
  }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}

async function remove() {
  if (!session.value) return
  busy.value = true; error.value = ''
  try { await deleteSession(session.value.id); session.value = null }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}
</script>

<template>
  <section class="panel report-panel">
    <h2>面试练习</h2>
    <p class="muted">模拟练习只保存在本机会话，不进入投递统计；只有你主动确认的真实面试才写入投递时间线。</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="message" role="status">{{ message }}</p>

    <button v-if="!session" class="primary" :disabled="busy" @click="start">开始练习</button>

    <template v-if="session">
      <p class="muted">{{ session.plan.source_label }}</p>
      <div class="practice-toolbar">
        <button class="ghost" :disabled="current === 0" @click="current--">上一题</button>
        <select :value="current" @change="current = Number(($event.target as HTMLSelectElement).value)">
          <option v-for="(item, i) in session.plan.questions" :key="item.question_id" :value="i">{{ i + 1 }}. {{ item.prompt.slice(0, 24) }}…</option>
        </select>
        <button class="ghost" :disabled="current >= session.plan.questions.length - 1" @click="current++">下一题</button>
      </div>

      <div v-if="question" class="result-block">
        <h3>{{ question.prompt }}</h3>
        <ul class="star-list">
          <li v-for="step in question.star" :key="step.label">
            <b>{{ starLabels[step.label] || step.label }}</b>：{{ step.prompt }}
            <span v-if="step.needs_input" class="warning">请本人补充</span>
          </li>
        </ul>
        <p v-if="question.missing_fields.length" class="muted">待补充：{{ question.missing_fields.join('、') }}</p>
        <blockquote v-for="ref in question.jd_refs" :key="ref.locator + ref.quote">岗位依据：{{ ref.quote }}（{{ ref.locator }}）</blockquote>

        <label>反馈方式
          <select v-model="mode" aria-label="面试反馈方式">
            <option value="local">本地反馈（不调用模型）</option>
            <option value="assisted">模型辅助（逐题授权）</option>
          </select>
        </label>
        <p v-if="mode === 'assisted'" class="muted">本次仅发送当前问题、当前回答及本题已选依据。</p>
        <label v-if="mode === 'assisted'" class="checkbox">
          <input v-model="modelAuthorized" type="checkbox" />允许本题使用模型辅助反馈
        </label>
        <label>我的回答 <textarea v-model="answer" rows="4" placeholder="用 STAR+R 组织：情境、任务、行动、结果、反思。" /></label>
        <button class="ghost" :disabled="busy || !answer.trim()" @click="submit">提交回答</button>

        <div v-if="feedbackFor(question.question_id)" class="feedback">
          <p v-for="item in feedbackFor(question.question_id)!.grounded" :key="item"><b>有据</b>：{{ item }}</p>
          <p v-for="item in feedbackFor(question.question_id)!.suggestions" :key="item"><b>建议</b>：{{ item }}</p>
          <p v-for="item in feedbackFor(question.question_id)!.unverified" :key="item" class="warning"><b>待核实</b>：{{ item }}</p>
          <p v-if="feedbackFor(question.question_id)!.follow_up"><b>追问</b>：{{ feedbackFor(question.question_id)!.follow_up }}</p>
        </div>
      </div>

      <details class="result-block">
        <summary>复盘</summary>
        <label>本次复盘 <textarea v-model="reflection" rows="3" placeholder="记录实际问题与你的复盘。" /></label>
        <label>后续待办 <small>每行一条</small> <textarea v-model="todos" rows="3" /></label>
        <button class="ghost" :disabled="busy" @click="debrief">保存复盘</button>
        <p v-if="session.debrief" class="muted">复盘已保存：{{ session.debrief.reflection }}</p>
      </details>

      <div class="practice-actions">
        <a class="source-link" :href="exportSessionUrl(session.id)">下载 Markdown</a>
        <button class="link-button" :disabled="busy" @click="remove">删除会话</button>
      </div>
    </template>
  </section>
</template>

<style scoped>
.practice-toolbar { display: flex; gap: 8px; align-items: center; margin: 10px 0; }
.practice-toolbar select { margin: 0; }
.star-list { list-style: none; padding: 0; margin: 0; }
.star-list li { padding: 4px 0; }
.warning { color: #914609; font-weight: 600; }
.feedback { margin-top: 10px; padding: 8px 10px; background: #f6f8fa; border-radius: 8px; }
.practice-actions { display: flex; gap: 12px; align-items: center; }
</style>
