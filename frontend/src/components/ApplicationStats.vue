<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { applicationStats } from '../tracking'
import type { ApplicationStats } from '../tracking'

const from = ref('')
const to = ref('')
const groupBy = ref<'channel' | 'variant' | 'role'>('channel')
const stats = ref<ApplicationStats | null>(null)
const busy = ref(false)
const error = ref('')

function isoDate(offsetDays: number) {
  const date = new Date()
  date.setDate(date.getDate() + offsetDays)
  return date.toISOString().slice(0, 10)
}

async function load() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try { stats.value = await applicationStats(from.value, to.value, groupBy.value) }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}

onMounted(() => {
  from.value = isoDate(-30)
  to.value = isoDate(1)
  load()
})

function percent(value: number | null) {
  return value === null ? '暂无数据' : (value * 100).toFixed(0) + '%'
}
</script>

<template>
  <section class="panel report-panel">
    <h2>求职统计</h2>
    <p class="muted">仅按用户确认的投递轮次与事件统计；自动收件回执与本人催问不计入反馈。</p>
    <div class="filters">
      <label>从 <input v-model="from" type="date" /></label>
      <label>到 <input v-model="to" type="date" /></label>
      <label>分组
        <select v-model="groupBy">
          <option value="channel">渠道</option><option value="variant">版本</option><option value="role">岗位</option>
        </select>
      </label>
      <button class="ghost" :disabled="busy || !from || !to" @click="load">统计</button>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="stats" class="muted">统计截止 {{ new Date(stats.cutoff).toLocaleString('zh-CN', { hour12: false }) }}</p>

    <div v-if="stats" class="stat-grid">
      <div><small>投递量</small><b>{{ stats.included }}</b></div>
      <div><small>去重岗位</small><b>{{ stats.distinct_jobs }}</b></div>
      <div><small>待定</small><b>{{ stats.pending }}</b></div>
      <div><small>未知日期</small><b>{{ stats.unknown_date }}</b></div>
      <div><small>明确反馈率</small><b>{{ percent(stats.feedback_rate) }}</b></div>
      <div><small>面试率</small><b>{{ percent(stats.interview_rate) }}</b></div>
      <div><small>录用率</small><b>{{ percent(stats.offer_rate) }}</b></div>
      <div><small>已决录用占比</small><b>{{ percent(stats.decided_offer_ratio) }}</b></div>
    </div>

    <table v-if="stats && stats.groups.length" class="stats-table">
      <thead><tr><th>分组</th><th>数量</th><th>有反馈</th><th>反馈率</th></tr></thead>
      <tbody>
        <tr v-for="group in stats.groups" :key="group.key">
          <td>{{ group.key }}</td>
          <td>{{ group.count }}</td>
          <td>{{ group.numerator }}</td>
          <td>
            <span v-if="group.small_sample" class="muted">{{ group.count }} 次（小样本，隐藏比率）</span>
            <span v-else>{{ percent(group.ratio) }}</span>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="stats && stats.sample_note" class="muted">{{ stats.sample_note }}</p>
  </section>
</template>

<style scoped>
.filters { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end; margin-bottom: 10px; }
.filters label { display: grid; gap: 4px; font-size: 13px; }
.filters input, .filters select { margin: 0; }
.stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; margin: 12px 0; }
.stat-grid > div { padding: 10px 12px; border: 1px solid #e0e7e6; border-radius: 8px; }
.stat-grid small { display: block; color: #546478; font-size: 12px; }
.stat-grid b { font-size: 20px; color: #18212f; }
.stats-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.stats-table th, .stats-table td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #e6eceb; }
.stats-table th { color: #546478; font-weight: 600; }
</style>
