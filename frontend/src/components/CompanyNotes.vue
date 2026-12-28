<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { addCompanyNote, deleteCompanyNote, listCompanyNotes, noteCategoryLabels, patchCompanyNote } from '../interview'
import type { CompanyNote, NoteCategory } from '../interview'

const props = defineProps<{ jobId: string }>()
const notes = ref<CompanyNote[]>([])
const busy = ref(false)
const error = ref('')
const message = ref('')
const title = ref('')
const excerpt = ref('')
const sourceUrl = ref('')
const observedOn = ref('')
const category = ref<NoteCategory>('company_fact')
const editing = ref<Record<string, { excerpt: string; title: string }>>({})

async function load() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try { notes.value = await listCompanyNotes(props.jobId) }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}
onMounted(load)

async function add() {
  if (!title.value.trim() || !excerpt.value.trim() || !observedOn.value) {
    error.value = '请填写资料标题、内容与查阅日期'
    return
  }
  busy.value = true; error.value = ''; message.value = ''
  try {
    const saved = await addCompanyNote(props.jobId, {
      title: title.value.trim(), excerpt: excerpt.value.trim(),
      source_url: sourceUrl.value.trim() || null, observed_on: observedOn.value, category: category.value,
    })
    notes.value = [saved, ...notes.value]
    title.value = ''; excerpt.value = ''; sourceUrl.value = ''; observedOn.value = ''
    message.value = '资料已保存'
  }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}

async function save(item: CompanyNote) {
  const draft = editing.value[item.id]
  if (!draft) return
  busy.value = true; error.value = ''; message.value = ''
  try {
    const saved = await patchCompanyNote(item.id, { expected_revision: item.revision, title: draft.title, excerpt: draft.excerpt })
    notes.value = notes.value.map(note => note.id === saved.id ? saved : note)
    delete editing.value[item.id]
    message.value = '资料已更新'
  }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}

async function remove(item: CompanyNote) {
  busy.value = true; error.value = ''
  try {
    await deleteCompanyNote(item.id)
    notes.value = notes.value.filter(note => note.id !== item.id)
  }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}

function beginEdit(item: CompanyNote) {
  editing.value[item.id] = { title: item.title, excerpt: item.excerpt }
}
</script>

<template>
  <div class="result-block">
    <h3>公司资料</h3>
    <p class="muted">粘贴公开资料、来源链接与查阅日期；链接仅作来源，不自动抓取。冲突来源并列展示，不编造融资、薪资或团队规模。</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="message" role="status">{{ message }}</p>

    <details>
      <summary>新增资料</summary>
      <div class="form">
        <label>标题 <input v-model="title" placeholder="例如：公司业务/融资/规模" /></label>
        <label>查阅日期 <input v-model="observedOn" type="date" /></label>
        <label>来源链接 <small>可选</small> <input v-model="sourceUrl" type="url" /></label>
        <label>分区
          <select v-model="category">
            <option v-for="(label, key) in noteCategoryLabels" :key="key" :value="key">{{ label }}</option>
          </select>
        </label>
        <label>内容 <textarea v-model="excerpt" rows="3" /></label>
        <button class="ghost" :disabled="busy" @click="add">保存资料</button>
      </div>
    </details>

    <p v-if="!notes.length" class="muted">还没有公司资料。</p>
    <ul v-else class="note-list">
      <li v-for="item in notes" :key="item.id" class="note-item">
        <div class="note-head">
          <b>{{ item.title }}</b>
          <span class="tag">{{ noteCategoryLabels[item.category] }}</span>
          <small class="muted">查阅于 {{ item.observed_on }}</small>
        </div>
        <blockquote v-if="!editing[item.id]">{{ item.excerpt }}</blockquote>
        <template v-else>
          <input v-model="editing[item.id].title" />
          <textarea v-model="editing[item.id].excerpt" rows="3" />
        </template>
        <a v-if="item.source_url" class="source-link" :href="item.source_url" target="_blank" rel="noopener noreferrer">来源</a>
        <div class="note-actions">
          <button v-if="!editing[item.id]" class="link-button" @click="beginEdit(item)">编辑</button>
          <button v-else class="link-button" :disabled="busy" @click="save(item)">保存</button>
          <button class="link-button" :disabled="busy" @click="remove(item)">删除</button>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.form { display: grid; gap: 8px; margin: 10px 0; }
.form label { display: grid; gap: 4px; font-size: 13px; }
.form input, .form textarea, .form select { margin: 0; }
.note-list { list-style: none; padding: 0; margin: 0; }
.note-item { padding: 8px 0; border-top: 1px dashed #e0e7e6; }
.note-head { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.tag { font-size: 12px; color: #1d7a5f; }
.note-actions { display: flex; gap: 10px; }
</style>
