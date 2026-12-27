<script setup lang="ts">
import { ref, watch } from 'vue'
import { atsReview, atsStatusLabels } from '../kits'
import type { AtsReview } from '../kits'

const props = defineProps<{ variantId: string }>()
const review = ref<AtsReview | null>(null)
const busy = ref(false)
const error = ref('')

async function load() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try { review.value = await atsReview(props.variantId) }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}
watch(() => props.variantId, load, { immediate: true })
</script>

<template>
  <div class="result-block">
    <h3>ATS 自检</h3>
    <button class="ghost" :disabled="busy" @click="load">重新检查</button>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="review" class="muted">目标岗位：{{ review.job_title }} · 规则版本 {{ review.version }}</p>
    <ul v-if="review" class="compact-list">
      <li v-for="check in review.checks" :key="check.check_id">
        <b :class="check.status">{{ atsStatusLabels[check.status] }}</b> · {{ check.message }}
        <small v-if="check.evidence" class="muted">（{{ check.evidence }}）</small>
      </li>
    </ul>
    <p v-if="review" class="muted">诊断只做本地判断，不回写匹配分，也不代表第三方招聘系统的实际结果。</p>
  </div>
</template>

<style scoped>
b.pass { color: #1d7a5f; }
b.warn { color: #914609; }
b.unknown { color: #617085; }
</style>
