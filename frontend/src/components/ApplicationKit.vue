<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { channelLabels, createKit, approveKit, exportKitUrl, getKit, kitItemStatusLabels, listKits, patchKitItem } from '../kits'
import type { ApplicationKit, ChannelKind } from '../kits'
import { listVariants } from '../variants'
import type { VariantSummary } from '../variants'
import { listFacts, listAnswers } from '../dossier'
import type { Fact, AnswerEntry } from '../dossier'

const props = withDefaults(defineProps<{
  runId: string; index: number; jobId: string; variantRefresh?: number; resumeName?: string
}>(), { variantRefresh: 0, resumeName: '' })
const variants = ref<VariantSummary[]>([])
const facts = ref<Fact[]>([])
const answers = ref<AnswerEntry[]>([])
const kits = ref<ApplicationKit[]>([])
const channel = ref<ChannelKind>('greeting')
const channels = ref<ChannelKind[]>(['greeting'])
const variantId = ref('')
const selectedFacts = ref<string[]>([])
const sendFacts = ref<string[]>([])
const selectedAnswers = ref<string[]>([])
const mode = ref<'local' | 'assisted'>('local')
const modelAuthorized = ref(false)
const questions = ref('')
const busy = ref(false)
const message = ref('')
const error = ref('')
const excludedItems = ref<Record<string, string[]>>({})

const approvedVariants = computed(() => variants.value.filter(v => v.state === 'approved'))
const confirmedFacts = computed(() => facts.value.filter(f => f.current?.state === 'confirmed'))

function toggleChannel(kind: ChannelKind) {
  if (channels.value.includes(kind)) channels.value = channels.value.filter(c => c !== kind)
  else channels.value.push(kind)
}
function toggleFact(id: string) {
  selectedFacts.value = selectedFacts.value.includes(id) ? selectedFacts.value.filter(x => x !== id) : [...selectedFacts.value, id]
  if (!selectedFacts.value.includes(id)) sendFacts.value = sendFacts.value.filter(x => x !== id)
}
function toggleSendFact(id: string) {
  sendFacts.value = sendFacts.value.includes(id) ? sendFacts.value.filter(x => x !== id) : [...sendFacts.value, id]
}
function toggleAnswer(id: string) {
  selectedAnswers.value = selectedAnswers.value.includes(id) ? selectedAnswers.value.filter(x => x !== id) : [...selectedAnswers.value, id]
}

async function refresh() {
  try {
    const [v, f, a, k] = await Promise.all([
      listVariants(props.jobId), listFacts(), listAnswers(), listKits(props.runId),
    ])
    variants.value = v; facts.value = f; answers.value = a
    kits.value = k.filter(kit => kit.job_index === props.index)
  } catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
}

async function generate() {
  if (busy.value || !channels.value.length) return
  busy.value = true; message.value = ''; error.value = ''
  try {
    const payload: Record<string, unknown> = {
      variant_id: variantId.value || null,
      variant_revision: variantId.value ? approvedVariants.value.find(v => v.id === variantId.value)?.revision || null : null,
      channels: channels.value,
      selected_fact_refs: selectedFacts.value.map(id => ({ fact_id: id, revision: confirmedFacts.value.find(f => f.id === id)?.current?.revision || 1 })),
      selected_answer_ids: selectedAnswers.value,
      send_fact_refs: mode.value === 'assisted' ? sendFacts.value.map(id => ({ fact_id: id, revision: confirmedFacts.value.find(f => f.id === id)?.current?.revision || 1 })) : [],
      mode: mode.value,
      model_authorized: mode.value === 'assisted' && modelAuthorized.value,
      questions: questions.value.split(/\n+/).map(q => q.trim()).filter(Boolean),
    }
    await createKit(props.runId, props.index, payload)
    message.value = '材料已生成'
    await refresh()
  } catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}

async function saveItem(kit: ApplicationKit, itemId: string, body: string, revision: number) {
  try {
    const item = kit.items.find(candidate => candidate.item_id === itemId)
    const needsConfirmation = item?.status !== 'ready'
    const confirm = needsConfirmation && window.confirm('请确认已补齐真实信息，当前正文可交付。')
    if (needsConfirmation && !confirm) return
    const updated = await patchKitItem(kit.id, itemId, revision, body, confirm)
    const index = kits.value.findIndex(k => k.id === kit.id)
    if (index >= 0) kits.value[index] = updated
    message.value = '条目已保存'
  } catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
}
function toggleDelivery(kitId: string, itemId: string) {
  const current = excludedItems.value[kitId] || []
  excludedItems.value[kitId] = current.includes(itemId)
    ? current.filter(id => id !== itemId) : [...current, itemId]
}
async function approve(kit: ApplicationKit) {
  try {
    const excluded = excludedItems.value[kit.id] || []
    const selected = kit.items.filter(item => !excluded.includes(item.item_id)).map(item => item.item_id)
    const updated = await approveKit(kit.id, kit.revision, selected)
    const index = kits.value.findIndex(k => k.id === kit.id)
    if (index >= 0) kits.value[index] = updated
    message.value = '材料包已定稿'
  } catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
}

watch(() => [props.runId, props.index, props.jobId, props.variantRefresh], () => {
  selectedFacts.value = []; sendFacts.value = []; selectedAnswers.value = []
  modelAuthorized.value = false; mode.value = 'local'; variantId.value = ''
  void refresh()
}, { immediate: true })
</script>

<template>
  <section class="panel report-panel">
    <h2>准备材料</h2>
    <p class="muted">生成招呼语、邮件、求职信或申请问答，可逐项审阅、编辑后导出。</p>

    <div class="result-block">
      <label>生成方式
        <select v-model="mode" aria-label="生成方式">
          <option value="local">本机生成（不调用模型）</option>
          <option value="assisted">模型辅助（逐请求授权）</option>
        </select>
      </label>
      <p class="muted">本机生成仅使用本地模板。模型辅助只发送岗位名、本次允许的事实和已确认回答。</p>
      <label>渠道
        <div class="channel-toggles">
          <label v-for="(label, kind) in channelLabels" :key="kind" class="checkbox">
            <input type="checkbox" :checked="channels.includes(kind as ChannelKind)" @change="toggleChannel(kind as ChannelKind)" />{{ label }}
          </label>
        </div>
      </label>
      <label>简历版本（可选）
        <select v-model="variantId">
          <option value="">不绑定定稿版本</option>
          <option v-for="variant in approvedVariants" :key="variant.id" :value="variant.id">
            {{ props.resumeName || '来源简历' }} · {{ variant.finalized_at ? new Date(variant.finalized_at).toLocaleString('zh-CN') : '已定稿' }} · rev {{ variant.revision }}
          </option>
        </select>
      </label>
      <div class="kit-select">
        <div>
          <h4>引用已确认经历</h4>
          <p v-if="!confirmedFacts.length" class="muted">还没有已确认的事实，可先在个人档案中确认。</p>
          <label v-for="fact in confirmedFacts" :key="fact.id" class="checkbox">
            <input type="checkbox" :checked="selectedFacts.includes(fact.id)" @change="toggleFact(fact.id)" />{{ fact.current.content.summary }}
          </label>
        </div>
        <div>
          <h4>引用常用回答</h4>
          <p v-if="!answers.length" class="muted">暂无常用回答。</p>
          <label v-for="entry in answers" :key="entry.id" class="checkbox">
            <input type="checkbox" :checked="selectedAnswers.includes(entry.id)" @change="toggleAnswer(entry.id)" />{{ entry.question }}
          </label>
        </div>
      </div>
      <fieldset v-if="mode === 'assisted'" class="model-consent">
        <legend>本次允许发送的事实</legend>
        <p v-if="!selectedFacts.length" class="muted">不发送经历事实，仅使用必要岗位名与已确认回答。</p>
        <label v-for="id in selectedFacts" :key="id" class="checkbox">
          <input type="checkbox" :checked="sendFacts.includes(id)" @change="toggleSendFact(id)" />
          {{ confirmedFacts.find(f => f.id === id)?.current.content.summary }}
        </label>
        <label class="checkbox">
          <input v-model="modelAuthorized" type="checkbox" />
          我已核对本次发送范围，仅用于当前材料生成请求
        </label>
      </fieldset>
      <label>申请问答题目 <small>（每行一题，仅问答渠道使用）</small>
        <textarea v-model="questions" rows="3" placeholder="到岗时间&#10;期望薪资" />
      </label>
      <button class="primary" :disabled="busy || !channels.length" @click="generate">生成材料</button>
    </div>

    <p v-if="busy" role="status">正在处理…</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="message" role="status">{{ message }}</p>

    <div v-for="kit in kits" :key="kit.id" class="result-block">
      <h3>材料包 · {{ kit.state === 'approved' ? '已定稿' : '草稿' }}</h3>
      <p class="muted">{{ kit.effective_mode === 'assisted' ? '模型辅助' : '本机生成' }}<span v-if="kit.degraded_reason"> · {{ kit.degraded_reason }}</span></p>
      <div v-for="item in kit.items" :key="item.item_id" class="kit-item">
        <h4>{{ channelLabels[item.kind] }} <span class="muted">{{ kitItemStatusLabels[item.status] }}</span></h4>
        <p v-if="item.needs_confirmation.length" class="muted">待确认：{{ item.needs_confirmation.join('；') }}</p>
        <label v-if="kit.state === 'draft'" class="checkbox">
          <input type="checkbox" :checked="!(excludedItems[kit.id] || []).includes(item.item_id)" @change="toggleDelivery(kit.id, item.item_id)" />纳入交付
        </label>
        <textarea :value="item.body" rows="4" @change="(e) => saveItem(kit, item.item_id, (e.target as HTMLTextAreaElement).value, item.revision)" />
      </div>
      <div class="kit-actions">
        <button v-if="kit.state === 'draft'" class="ghost" @click="approve(kit)">定稿</button>
        <a v-if="kit.state === 'approved'" class="ghost" :href="exportKitUrl(kit.id)">下载 ZIP</a>
      </div>
    </div>
    <p v-if="!kits.length" class="muted">尚未生成材料包。</p>
  </section>
</template>

<style scoped>
.channel-toggles { display: flex; gap: 16px; flex-wrap: wrap; }
.kit-select { display: grid; gap: 12px; }
.kit-item { border-top: 1px solid #e6eceb; padding-top: 10px; }
.kit-item textarea { width: 100%; }
.kit-actions { display: flex; gap: 8px; margin-top: 8px; }
</style>
