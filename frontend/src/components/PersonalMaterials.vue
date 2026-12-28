<script setup lang="ts">
import { ref } from 'vue'
import { libraryRequest } from '../library'
import type { SkillGap } from '../types'
import { createFact } from '../dossier'

defineProps<{ gaps?: SkillGap[] }>()
type Hit = { doc_id: string; chunk_id: string; source: string; line: number; quote: string }
type Search = { hits: Hit[]; reranked: boolean }
const items = ref<{ id: string; name: string }[]>([])
const result = ref<Search>()
const busy = ref(false)
const error = ref('')
const name = ref('')
const content = ref('')
const skill = ref('')
const confirmed = ref<string[]>([])
const savedFacts = ref<string[]>([])

async function perform(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try { await action() }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}
async function refresh() {
  items.value = await libraryRequest('/materials')
}
function save() {
  void perform(async () => {
    await libraryRequest('/materials', 'POST', { name: name.value, content: content.value })
    name.value = content.value = ''
    await refresh()
  })
}
function remove(id: string) {
  if (!window.confirm('删除这份个人材料？')) return
  void perform(async () => {
    await libraryRequest('/materials/' + id, 'DELETE')
    await refresh()
  })
}
function read(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  void perform(async () => {
    if (file.size > 120000) throw new Error('文件过大，请摘录 3 万字以内的相关内容。')
    const text = await file.text()
    if (text.length > 30000 || text.includes('�')) throw new Error('请使用 3 万字以内的 UTF-8 文本。')
    content.value = text
    name.value = file.name.slice(0,160)
  })
}
function saveFact(hit: Hit) {
  void perform(async () => {
    await createFact({
      kind: 'project', group_id: hit.source,
      content: { summary: hit.quote }, source_type: 'material', material_id: hit.doc_id,
      evidence: { source_id: hit.doc_id, locator: `line:${hit.line}`, quote: hit.quote },
    })
    savedFacts.value = [...savedFacts.value, hit.chunk_id]
  })
}
function search(gap: SkillGap) {
  void perform(async () => {
    skill.value = gap.skill
    confirmed.value = []
    result.value = undefined
    result.value = await libraryRequest('/materials/search', 'POST', {
      skill: gap.skill, context: gap.jd_evidence?.[0]?.quote?.slice(0,400) || '',
    })
  })
}
</script>
<template>
  <details class="result-block personal" @toggle="!gaps && ($event.target as HTMLDetailsElement).open && perform(refresh)">
    <summary>{{ gaps ? '从个人材料核对经历' : '管理个人项目材料' }}</summary>
    <p class="muted">仅保存在本地岗位库。材料独立于简历版本，不自动写入简历或计分。</p>
    <template v-if="!gaps">
      <label>导入项目记录 <input :disabled="busy" type="file" accept=".md,.txt" @change="read" /></label>
      <input v-model="name" class="link-input" maxlength="160" placeholder="材料名称" aria-label="材料名称" />
      <textarea v-model="content" rows="4" maxlength="30000" placeholder="粘贴项目或实习记录" aria-label="材料原文" />
      <button type="button" class="ghost" :disabled="busy || !name.trim() || !content.trim()" @click="save">保存个人材料</button>
      <p v-for="item in items" :key="item.id">{{ item.name }}
        <button class="link-button" type="button" :disabled="busy" @click="remove(item.id)">删除材料</button>
      </p>
    </template>
    <template v-else>
      <button v-for="gap in gaps" :key="gap.skill" type="button" class="ghost" :disabled="busy" @click="search(gap)">查找 {{ gap.skill }}</button>
      <template v-if="result">
        <p v-if="!result.hits.length">未找到明确提及 {{ skill }} 的材料。可在「当前简历」下导入项目记录。</p>
        <p v-else-if="!result.reranked" class="muted">重排不可用，已按向量相关性展示。</p>
        <article v-for="hit in result.hits" :key="hit.chunk_id">
          <strong>{{ hit.source }} · 第 {{ hit.line }} 行起</strong>
          <blockquote>{{ hit.quote }}</blockquote>
          <label><input type="checkbox" v-model="confirmed" :value="hit.chunk_id" /> 本次已核对，确为本人实践</label>
          <p v-if="confirmed.includes(hit.chunk_id)">可在对应项目下补充使用 {{ skill }} 的场景与个人贡献，请只填写能核实的事实。</p>
          <button v-if="confirmed.includes(hit.chunk_id)" class="link-button" :disabled="busy || savedFacts.includes(hit.chunk_id)" @click="saveFact(hit)">
            {{ savedFacts.includes(hit.chunk_id) ? '已保存为待核实' : '保存为待核实事实' }}
          </button>
        </article>
      </template>
    </template>
    <p v-if="busy" role="status">处理中…</p>
    <p v-if="error" class="error">{{ error }}</p>
  </details>
</template>
<style scoped>
.personal { margin-top: 14px; overflow-wrap: anywhere; }
.personal summary { cursor: pointer; font-weight: 600; }
.personal button { margin: 4px; }
.personal textarea, .personal .link-input { display: block; width: 100%; margin: 10px 0; }
.personal blockquote { margin: 8px 0; padding: 12px; white-space: pre-wrap; background: #f4f8f7; }
.personal article { margin: 14px 0; }
</style>
