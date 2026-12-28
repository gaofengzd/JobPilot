<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  type VariantDetail, type VariantChange, type ResumeEntry,
  guardVerdictLabels, changeDecisionLabels, variantStateLabels,
  createVariant, listVariants, getVariant, patchVariant, approveVariant, forkVariant, exportUrl,
} from '../variants'
import VariantPreview from './VariantPreview.vue'
import AtsReview from './AtsReview.vue'

const props = defineProps<{ runId: string; index: number }>()
const emit = defineEmits<{ approved: [variant: VariantDetail] }>()

const variant = ref<VariantDetail | null>(null)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const editTarget = ref<string | null>(null)
const editText = ref('')

const sortedChanges = (changes: VariantChange[]) => changes

function run(action: () => Promise<void>) {
  busy.value = true; error.value = ''; notice.value = ''
  return (async () => {
    try { await action() }
    catch (cause) {
      const message = cause instanceof Error ? cause.message : String(cause)
      if (message.includes('已更新') || message.includes('刷新')) await refresh()
      error.value = message
    }
    finally { busy.value = false }
  })()
}

async function refresh() {
  const list = await listVariants()
  const match = list
    .filter(item => item.run_id === props.runId && item.job_index === props.index && item.state !== 'archived')
    .sort((a, b) => (a.created_at < b.created_at ? 1 : -1))[0]
  variant.value = match ? await getVariant(match.id) : null
}

onMounted(() => { void run(refresh) })

function create() {
  void run(async () => {
    variant.value = await createVariant(props.runId, props.index)
    notice.value = '已生成岗位版简历草稿'
  })
}

function submitOps(operations: Array<Record<string, unknown>>, message: string) {
  if (!variant.value) return
  void run(async () => {
    variant.value = await patchVariant(variant.value!.id, {
      expected_revision: variant.value!.revision, operations,
    })
    notice.value = message
  })
}

function accept(change: VariantChange) {
  const confirm = change.guard.verdict === 'needs_confirmation'
  if (confirm && !window.confirm('该改写改变了责任或否定语义，请确认当前正文准确无误。')) return
  submitOps([{ op: 'accept', change_id: change.change_id, confirm }], '已接受原建议')
}
function acceptEdited(change: VariantChange) {
  const confirm = change.guard.verdict === 'needs_confirmation'
  if (confirm && !window.confirm('请确认保留当前编辑稿。')) return
  submitOps([{ op: 'accept_edited', change_id: change.change_id, confirm }], '已保留编辑稿')
}
function reject(change: VariantChange) { submitOps([{ op: 'reject', change_id: change.change_id }], '已拒绝该变更') }
function startEdit(change: VariantChange) { editTarget.value = change.change_id; editText.value = change.edited_text ?? change.after }
function saveEdit(change: VariantChange) {
  submitOps([{ op: 'edit', change_id: change.change_id, edited_text: editText.value }], '已保存编辑')
  editTarget.value = null
}
function hideEntry(entry: ResumeEntry) { submitOps([{ op: 'hide', entry_id: entry.entry_id }], '已隐藏该条目') }
function restoreEntry(entry: ResumeEntry) { submitOps([{ op: 'restore', entry_id: entry.entry_id }], '已恢复该条目') }
function approve() {
  if (!variant.value) return
  void run(async () => {
    variant.value = await approveVariant(variant.value!.id, variant.value!.revision)
    emit('approved', variant.value)
    notice.value = '已定稿'
  })
}
function fork() {
  if (!variant.value) return
  void run(async () => { variant.value = await forkVariant(variant.value!.id); notice.value = '已创建新草稿' })
}
</script>

<template>
  <div class="result-block variant-editor">
    <div class="variant-head">
      <h3>岗位版简历</h3>
      <span v-if="variant" class="tag">{{ variantStateLabels[variant.state] }}</span>
    </div>
    <p v-if="busy" class="muted" role="status">处理中…</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="notice" class="muted" role="status">{{ notice }}</p>

    <button v-if="!variant" class="ghost" type="button" :disabled="busy" @click="create">生成岗位版简历</button>

    <template v-if="variant">
      <p class="muted">从原始简历确定性生成，逐条审核后定稿。只编辑条目内的表述，不改动公司、学校、日期等受保护字段。</p>

      <details open>
        <summary>逐项审核（{{ variant.changes.length }}）</summary>
        <ul v-if="variant.changes.length" class="item-list">
          <li v-for="change in sortedChanges(variant.changes)" :key="change.change_id" class="variant-change">
            <div class="variant-diff">
              <p><strong>原文：</strong>{{ change.before }}</p>
              <p><strong>建议：</strong>{{ change.after }}</p>
            </div>
            <p class="item-source"><strong>理由：</strong>{{ change.reason }}</p>
            <p class="muted">保护检查：{{ guardVerdictLabels[change.guard.verdict] }}<template v-if="change.guard.reasons.length"> · {{ change.guard.reasons.join('；') }}</template></p>
            <p v-if="change.decision !== 'pending'" class="muted">状态：{{ changeDecisionLabels[change.decision] }}</p>
            <template v-if="editTarget === change.change_id">
              <textarea v-model="editText" rows="2" maxlength="5000" />
              <div class="variant-actions">
                <button class="link-button" :disabled="busy" @click="saveEdit(change)">保存编辑</button>
                <button class="link-button" :disabled="busy" @click="editTarget = null">取消</button>
              </div>
            </template>
            <div v-else class="variant-actions">
              <button v-if="change.guard.verdict !== 'block'" class="link-button" :disabled="busy" @click="accept(change)">接受原建议</button>
              <button v-if="change.edited_text && change.guard.verdict !== 'block'" class="link-button" :disabled="busy" @click="acceptEdited(change)">保留编辑稿</button>
              <button class="link-button" :disabled="busy" @click="reject(change)">拒绝</button>
              <button class="link-button" :disabled="busy" @click="startEdit(change)">编辑</button>
            </div>
          </li>
        </ul>
        <p v-else class="muted">暂无逐项改写建议，可直接预览与调整。</p>
      </details>

      <details>
        <summary>调整条目</summary>
        <div v-for="section in variant.document.sections" :key="section.section_id">
          <p class="variant-section-title">{{ section.title }}</p>
          <div v-for="entry in section.entries" :key="entry.entry_id" class="variant-entry-row">
            <span :class="{ 'muted': entry.hidden }">{{ entry.heading }}</span>
            <button v-if="!entry.hidden" class="link-button" :disabled="busy" @click="hideEntry(entry)">隐藏</button>
            <button v-else class="link-button" :disabled="busy" @click="restoreEntry(entry)">恢复</button>
          </div>
        </div>
      </details>

      <details>
        <summary>预览</summary>
        <VariantPreview :document="variant.document" />
      </details>

      <div class="variant-actions">
        <button v-if="variant.state === 'draft'" class="primary" :disabled="busy" @click="approve">定稿</button>
        <button v-if="variant.state === 'approved'" class="ghost" :disabled="busy" @click="fork">重新定制（新建草稿）</button>
      </div>

      <div v-if="variant.state === 'approved'" class="variant-exports">
        <a class="link-button" :href="exportUrl(variant.id, 'md')" download>下载 Markdown</a>
        <a class="link-button" :href="exportUrl(variant.id, 'docx')" download>下载 Word</a>
        <a class="link-button" :href="exportUrl(variant.id, 'html')" download>下载 HTML</a>
        <a class="link-button" :href="exportUrl(variant.id, 'json')" download>下载 JSON</a>
      </div>

      <AtsReview v-if="variant.state === 'approved'" :variant-id="variant.id" />
    </template>
  </div>
</template>

<style scoped>
.variant-editor { margin-top: 14px; }
.variant-head { display: flex; align-items: center; gap: 10px; }
.variant-head h3 { margin: 0; }
.variant-change { border: 1px solid #e6ede9; border-radius: 8px; padding: 10px; margin: 8px 0; }
.variant-diff p { margin: 4px 0; }
.variant-actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 8px; }
.variant-actions .primary, .variant-actions .ghost { margin: 0; }
.variant-entry-row { display: flex; align-items: center; gap: 10px; padding: 4px 0; }
.variant-section-title { margin: 8px 0 2px; font-weight: 600; font-size: 13px; }
.variant-exports { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 10px; }
.variant-editor details { margin-top: 10px; font-size: 13px; color: #405369; }
.variant-editor details summary { cursor: pointer; }
</style>
