<script setup lang="ts">
import { ref } from 'vue'
import { createFact, listFactCandidates, type FactCandidate } from '../dossier'

const props = defineProps<{ runId: string }>()
const candidates = ref<FactCandidate[]>([])
const saved = ref<Set<string>>(new Set())
const loading = ref(false)
const saving = ref(false)
const error = ref('')

async function load() {
  loading.value = true; error.value = ''
  try { candidates.value = await listFactCandidates(props.runId) }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { loading.value = false }
}

function keyOf(item: FactCandidate) {
  return `${item.kind}:${item.group_id}:${item.content.summary}`
}

async function save(item: FactCandidate) {
  saving.value = true; error.value = ''
  try {
    await createFact({
      kind: item.kind, group_id: item.group_id, content: item.content,
      source_type: item.source_type, resume_id: item.resume_id || null,
      material_id: item.material_id || null, evidence: item.evidence || null,
    })
    saved.value = new Set([...saved.value, keyOf(item)])
  } catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { saving.value = false }
}
</script>

<template>
  <details class="result-block">
    <summary>核对候选事实</summary>
    <p class="muted">候选来自本次报告的来源简历，只保存为待核实事实，不修改画像、评分或原简历。</p>
    <button class="ghost" :disabled="loading" @click="load">读取候选事实</button>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <article v-for="item in candidates" :key="`${item.kind}:${item.group_id}:${item.content.summary}`">
      <strong>{{ item.group_id }}</strong>
      <p>{{ item.content.summary }}</p>
      <blockquote v-if="item.evidence">{{ item.evidence.quote }}（{{ item.evidence.locator }}）</blockquote>
      <button class="link-button" :disabled="saving || saved.has(`${item.kind}:${item.group_id}:${item.content.summary}`)" @click="save(item)">
        {{ saved.has(`${item.kind}:${item.group_id}:${item.content.summary}`) ? '已保存为待核实' : '保存为待核实事实' }}
      </button>
    </article>
    <p v-if="!loading && !candidates.length" class="muted">点击读取后，将显示可定位的候选。</p>
  </details>
</template>
