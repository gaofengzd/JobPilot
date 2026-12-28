<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { libraryRequest } from '../library'
import type { SkillGap } from '../types'

const props = defineProps<{ gaps: SkillGap[] }>()
const batchSize = 8
const definitions = ref<(string | null | undefined)[]>([])
const loading = ref(false)
const failed = ref(false)
let controller: AbortController | undefined
let lastSignature = ''

function gapSignature(gaps: SkillGap[]): string {
  return gaps.map(gap => `${gap.skill}:${gap.requirement_type}:${gap.jd_evidence[0]?.quote || ''}`).join('|')
}

function unresolved(): number[] {
  return props.gaps
    .map((_, index) => index)
    .filter(index => definitions.value[index] === undefined || definitions.value[index] === null)
}

async function explain() {
  const signature = gapSignature(props.gaps)
  if (signature !== lastSignature) {
    controller?.abort()
    lastSignature = signature
    definitions.value = Array.from({ length: props.gaps.length }, () => undefined)
    loading.value = false
    failed.value = false
  }
  if (!props.gaps.length || loading.value) return
  const pending = unresolved()
  if (!pending.length) return
  controller = new AbortController()
  const signal = controller.signal
  loading.value = true
  failed.value = false
  try {
    for (let offset = 0; offset < pending.length; offset += batchSize) {
      const batch = pending.slice(offset, offset + batchSize)
      const items = batch.map(index => ({
        skill: props.gaps[index].skill.slice(0, 120),
        jd_context: (props.gaps[index].jd_evidence[0]?.quote || '').slice(0, 400),
      }))
      const result = await libraryRequest<{ definitions: (string | null)[] }>(
        '/skills/explain', 'POST', { items }, signal,
      )
      if (signal.aborted) return
      if (result.definitions.length !== items.length) throw new Error('Unexpected skill count')
      const next = [...definitions.value]
      batch.forEach((gapIndex, position) => { next[gapIndex] = result.definitions[position] })
      definitions.value = next
    }
  } catch {
    if (!signal.aborted) failed.value = true
  } finally {
    if (!signal.aborted) loading.value = false
  }
}

watch(() => props.gaps, () => {
  const signature = gapSignature(props.gaps)
  if (signature !== lastSignature) {
    controller?.abort()
    lastSignature = signature
    definitions.value = Array.from({ length: props.gaps.length }, () => undefined)
    loading.value = false
    failed.value = false
  }
}, { deep: true })
onMounted(() => {
  lastSignature = gapSignature(props.gaps)
  definitions.value = Array.from({ length: props.gaps.length }, () => undefined)
})
onUnmounted(() => controller?.abort())
</script>

<template>
  <div class="result-block" aria-labelledby="skill-gaps-title">
    <h3 id="skill-gaps-title">能力差距（{{ gaps.length }} 项）</h3>
    <ul v-if="gaps.length" class="item-list">
      <li v-for="(gap, index) in gaps" :key="gap.skill">
        <div class="item-head">
          <b>{{ gap.skill }}</b>
          <span class="tag">{{ gap.requirement_type === 'required' ? '必需' : '加分' }}</span>
        </div>
        <p v-if="definitions[index]" class="item-text">{{ definitions[index] }}</p>
        <p v-else-if="definitions[index] === null" class="muted item-text">暂未确认该术语的含义。</p>
        <p class="item-text">{{ gap.reason }}</p>
        <p v-if="gap.jd_evidence[0]" class="item-source">
          JD 依据：{{ gap.jd_evidence[0].quote }}（{{ gap.jd_evidence[0].locator }}）
        </p>
      </li>
    </ul>
    <p v-else class="muted">该岗位没有技能差距。</p>
    <p v-if="gaps.length && unresolved().length && !loading" class="muted">点击后发送技能名与 JD 摘要，每批最多 8 项。</p>
    <button v-if="gaps.length && unresolved().length && !loading" class="ghost" type="button" @click="explain">解释缺失技能</button>
    <p v-if="loading" class="muted" role="status">正在生成技能解释…</p>
    <div v-if="failed">
      <p class="muted" role="status">技能解释暂不可用，仍可查看差距和 JD 依据。</p>
      <button class="ghost" type="button" @click="explain">重试技能解释</button>
    </div>
  </div>
</template>
