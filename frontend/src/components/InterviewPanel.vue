<script setup lang="ts">
import { ref } from 'vue'
import { libraryRequest } from '../library'
import type { InterviewCard } from '../library'
const props = defineProps<{ runId: string; index: number }>()
const card = ref<InterviewCard | null>(null)
const busy = ref(false)
const error = ref('')
async function generate() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try { card.value = await libraryRequest(`/runs/${props.runId}/interview/${props.index}`) }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}
</script>
<template>
  <section class="panel report-panel">
    <button class="primary" :disabled="busy" @click="generate">生成面试准备卡</button>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <div v-if="card" class="result-block">
      <h3>{{ card.job_title }} · 面试准备卡</h3>
      <article v-for="item in card.questions" :key="item.question">
        <h4>{{ item.question }}</h4>
        <p v-if="item.needs_personal_example" class="muted">这个问题需要你准备自己的真实例子。</p>
        <ol><li v-for="step in item.outline" :key="step">{{ step }}</li></ol>
        <blockquote v-for="quote in item.resume_evidence" :key="quote.locator + quote.quote">简历依据：{{ quote.quote }}（{{ quote.locator }}）</blockquote>
        <blockquote v-for="quote in item.jd_evidence" :key="quote.locator + quote.quote">岗位依据：{{ quote.quote }}（{{ quote.locator }}）</blockquote>
      </article>
    </div>
  </section>
</template>
