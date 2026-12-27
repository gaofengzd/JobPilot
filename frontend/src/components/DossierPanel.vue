<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  factKindLabels, factStateLabels, type AnswerEntry, type Fact, type FactContent, type UserProfile,
  getProfile, saveProfile, listFacts, createFact, confirmFact, revokeFact, deleteFact,
  listAnswers, createAnswer, deleteAnswer, resolveAnswer,
} from '../dossier'
import { localDate } from '../library'

const loading = ref(false)
const error = ref('')
const notice = ref('')
const profile = ref<UserProfile | null>(null)

// 默认条件
const city = ref('')
const days = ref<number | null>(null)
const months = ref<number | null>(null)
const availableFrom = ref('')
const email = ref('')
const phone = ref('')
const wechat = ref('')
const roles = ref('')

// 已确认经历
const facts = ref<Fact[]>([])
const factKind = ref<'project' | 'experience' | 'education' | 'skill' | 'achievement'>('project')
const factGroup = ref('')
const factSummary = ref('')
const factTech = ref('')
const allowForGeneration = ref<Set<string>>(new Set())

// 常用回答
const answers = ref<AnswerEntry[]>([])
const answerQuestion = ref('')
const answerText = ref('')
const answerScope = ref<'job' | 'company' | 'general'>('general')
const answerScopeRef = ref('')
const answerScopeLabels = { job: '岗位', company: '公司', general: '通用' } as const
const resolveQuestion = ref('')
const resolved = ref('')

async function run(action: () => Promise<void>) {
  loading.value = true; error.value = ''; notice.value = ''
  try { await action() }
  catch (cause) {
    const message = cause instanceof Error ? cause.message : String(cause)
    if (message.includes('已被') || message.includes('刷新')) await refresh()
    error.value = message
  }
  finally { loading.value = false }
}

function loadProfile() {
  profile.value = null
  void getProfile().then(p => {
    profile.value = p
    city.value = p.preferences.city || ''
    days.value = p.preferences.days_per_week
    months.value = p.preferences.months
    availableFrom.value = p.preferences.available_from || ''
    email.value = p.contact.email || ''
    phone.value = p.contact.phone || ''
    wechat.value = p.contact.wechat || ''
    roles.value = p.target_roles.join('，')
  })
}

async function refresh() {
  const [p, f, a] = await Promise.all([getProfile(), listFacts(), listAnswers()])
  profile.value = p
  city.value = p.preferences.city || ''; days.value = p.preferences.days_per_week
  months.value = p.preferences.months; availableFrom.value = p.preferences.available_from || ''
  email.value = p.contact.email || ''; phone.value = p.contact.phone || ''; wechat.value = p.contact.wechat || ''
  roles.value = p.target_roles.join('，')
  facts.value = f
  answers.value = a
}

onMounted(() => { void refresh() })

function persistProfile() {
  if (!profile.value) return
  void run(async () => {
    const saved = await saveProfile({
      expected_revision: profile.value!.revision,
      preferences: {
        city: city.value.trim() || null, days_per_week: days.value, months: months.value,
        available_from: availableFrom.value || null,
      },
      contact: { email: email.value.trim() || null, phone: phone.value.trim() || null, wechat: wechat.value.trim() || null },
      target_roles: roles.value.split(/[，,]/).map(s => s.trim()).filter(Boolean),
    })
    profile.value = saved
    notice.value = '默认条件已保存'
  })
}

function addFact() {
  if (!factGroup.value.trim() || !factSummary.value.trim()) return
  const content: FactContent = {
    summary: factSummary.value.trim(),
    technologies: factTech.value.split(/[，,、\s]+/).map(s => s.trim()).filter(Boolean),
  }
  void run(async () => {
    await createFact({ kind: factKind.value, group_id: factGroup.value.trim(), content, source_type: 'manual' })
    factGroup.value = ''; factSummary.value = ''; factTech.value = ''
    facts.value = await listFacts()
    notice.value = '事实已保存（待核实）'
  })
}

function setState(fact: Fact, action: 'confirm' | 'revoke') {
  void run(async () => {
    const updated = action === 'confirm' ? await confirmFact(fact.id) : await revokeFact(fact.id)
    facts.value = facts.value.map(f => f.id === updated.id ? updated : f)
    notice.value = action === 'confirm' ? '事实已确认' : '事实已撤销'
  })
}

function removeFact(fact: Fact) {
  if (!window.confirm('归档这条事实？后续生成将不再引用它。')) return
  void run(async () => { await deleteFact(fact.id); facts.value = await listFacts() })
}

function toggleAllow(fact: Fact) {
  const next = new Set(allowForGeneration.value)
  if (next.has(fact.id)) next.delete(fact.id); else next.add(fact.id)
  allowForGeneration.value = next
}

function addAnswer() {
  if (!answerQuestion.value.trim()) return
  if (answerScope.value !== 'general' && !answerScopeRef.value.trim()) {
    error.value = answerScope.value === 'job' ? '请填写岗位ID再保存' : '请填写公司名再保存'
    return
  }
  void run(async () => {
    await createAnswer({
      question: answerQuestion.value.trim(), answer: answerText.value, scope: answerScope.value,
      scope_ref: answerScope.value === 'general' ? null : answerScopeRef.value.trim(),
    })
    answerQuestion.value = ''; answerText.value = ''; answerScopeRef.value = ''
    answers.value = await listAnswers()
    notice.value = '回答已保存'
  })
}

function removeAnswer(entry: AnswerEntry) {
  void run(async () => { await deleteAnswer(entry.id); answers.value = await listAnswers() })
}

function resolve() {
  if (!resolveQuestion.value.trim()) return
  void run(async () => {
    const result = await resolveAnswer(resolveQuestion.value.trim())
    resolved.value = result.status === 'missing' ? '未保存过此问题'
      : result.status === 'resolved' ? `已保存：${result.answer?.answer || '（空）'}`
      : `需确认：${result.reason || ''}`
  })
}
</script>

<template>
  <details class="dossier">
    <summary>个人档案</summary>
    <div class="dossier-body">
      <p v-if="loading" class="muted" role="status">处理中…</p>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <p v-if="notice" class="muted" role="status">{{ notice }}</p>

      <section class="dossier-section">
        <h4>默认条件</h4>
        <p class="muted dossier-hint">保存后，即时分析与存档对比会先按这里作为默认条件；本次分析临时修改不会覆盖默认值。</p>
        <div class="preference-fields">
          <label>意向城市 <input v-model="city" class="link-input" maxlength="100" /></label>
          <label>每周可到岗天数 <input v-model.number="days" class="link-input" type="number" min="1" max="7" /></label>
          <label>可实习月数 <input v-model.number="months" class="link-input" type="number" min="1" max="36" /></label>
          <label>最早到岗日期 <input v-model="availableFrom" class="link-input" type="date" /></label>
        </div>
        <div class="preference-fields">
          <label>邮箱 <input v-model="email" class="link-input" type="email" maxlength="200" /></label>
          <label>电话 <input v-model="phone" class="link-input" maxlength="64" /></label>
          <label>微信 <input v-model="wechat" class="link-input" maxlength="200" /></label>
          <label>目标方向（逗号分隔）<input v-model="roles" class="link-input" maxlength="200" placeholder="后端实习，前端实习" /></label>
        </div>
        <button class="ghost" :disabled="loading" @click="persistProfile">保存为默认</button>
      </section>

      <section class="dossier-section">
        <h4>已确认经历</h4>
        <p class="muted dossier-hint">事实保存后默认待核实；确认后才允许用于生成。勾选「本次允许」只在当前页面有效。</p>
        <div class="fact-list">
          <div v-for="fact in facts" :key="fact.id" class="fact-row">
            <label class="checkbox"><input type="checkbox" :checked="allowForGeneration.has(fact.id)" :disabled="fact.current.state !== 'confirmed'" @change="toggleAllow(fact)" />本次允许</label>
            <span class="fact-meta">{{ factKindLabels[fact.kind] }} · {{ fact.group_id }} · {{ factStateLabels[fact.current.state] }}</span>
            <p class="fact-summary">{{ fact.current.content.summary }}</p>
            <div class="fact-actions">
              <button v-if="fact.current.state !== 'confirmed'" class="link-button" :disabled="loading" @click="setState(fact, 'confirm')">确认</button>
              <button v-if="fact.current.state === 'confirmed'" class="link-button" :disabled="loading" @click="setState(fact, 'revoke')">撤销</button>
              <button class="link-button" :disabled="loading" @click="removeFact(fact)">归档</button>
            </div>
          </div>
          <p v-if="!facts.length" class="muted">还没有保存的事实。</p>
        </div>
        <div class="fact-create">
          <select v-model="factKind" class="link-input"><option v-for="(label, key) in factKindLabels" :key="key" :value="key">{{ label }}</option></select>
          <input v-model="factGroup" class="link-input" placeholder="标识，如 项目名 / 公司 / 学校" maxlength="200" />
          <input v-model="factSummary" class="link-input" placeholder="一句话事实" maxlength="500" />
          <input v-model="factTech" class="link-input" placeholder="技术栈（可选，逗号分隔）" />
          <button class="ghost" :disabled="loading || !factGroup.trim() || !factSummary.trim()" @click="addFact">保存到本地</button>
        </div>
      </section>

      <section class="dossier-section">
        <h4>常用回答</h4>
        <p class="muted dossier-hint">敏感信息（身份证、健康等）只记录问题、不保存原值，投递时由本人填写。</p>
        <div class="answer-list">
          <div v-for="entry in answers" :key="entry.id" class="answer-row">
            <span class="fact-meta">{{ answerScopeLabels[entry.scope] }} · {{ entry.question }}</span>
            <p class="fact-summary">{{ entry.sensitivity === 'sensitive' ? '（敏感，不保存原值）' : entry.answer }}</p>
            <button class="link-button" :disabled="loading" @click="removeAnswer(entry)">删除</button>
          </div>
          <p v-if="!answers.length" class="muted">还没有保存的回答。</p>
        </div>
        <div class="fact-create">
          <select v-model="answerScope" class="link-input" aria-label="回答作用范围">
            <option value="general">通用</option>
            <option value="company">公司专属</option>
            <option value="job">岗位专属</option>
          </select>
          <input v-if="answerScope !== 'general'" v-model="answerScopeRef" class="link-input"
            :placeholder="answerScope === 'job' ? '岗位ID' : '公司名'" maxlength="200" />
          <input v-model="answerQuestion" class="link-input" placeholder="问题，如 最快到岗时间" maxlength="500" />
          <input v-model="answerText" class="link-input" placeholder="回答" />
          <button class="ghost" :disabled="loading || !answerQuestion.trim()" @click="addAnswer">保存回答</button>
        </div>
        <div class="fact-create">
          <input v-model="resolveQuestion" class="link-input" placeholder="输入问题测试匹配" maxlength="500" />
          <button class="ghost" :disabled="loading" @click="resolve">匹配</button>
          <span v-if="resolved" class="muted">{{ resolved }}</span>
        </div>
      </section>
    </div>
  </details>
</template>

<style scoped>
.dossier { margin-top: 12px; font-size: 13px; color: #405369; }
.dossier summary { cursor: pointer; }
.dossier-body { margin-top: 10px; display: grid; gap: 14px; }
.dossier-section { padding: 12px; border: 1px solid #dfe9e5; border-radius: 10px; background: #fbfdfc; }
.dossier-section h4 { margin: 0 0 6px; font-size: 14px; }
.dossier-hint { margin: 0 0 10px; color: #546478; line-height: 1.55; }
.preference-fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(160px, 100%), 1fr)); gap: 8px; }
.preference-fields label { display: grid; gap: 4px; min-width: 0; }
.preference-fields .link-input { margin: 0; }
.dossier-section .ghost { margin-top: 10px; }
.fact-list, .answer-list { display: grid; gap: 8px; }
.fact-row, .answer-row { padding: 8px 10px; border: 1px solid #e6ede9; border-radius: 8px; background: #fff; }
.fact-meta { font-size: 12px; color: #6b7a8c; }
.fact-summary { margin: 4px 0 0; color: #18212f; overflow-wrap: anywhere; }
.fact-actions { display: flex; gap: 10px; margin-top: 6px; }
.fact-create { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; align-items: center; }
.fact-create .link-input { margin: 0; flex: 1 1 140px; }
.fact-create .ghost { margin: 0; }
</style>
