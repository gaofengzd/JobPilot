<script setup lang="ts">
import type { FinalReport } from '../types'
defineProps<{ report: FinalReport }>()
</script>
<template>
<section class="panel report-panel">
 <h2>候选人画像与批量统计</h2>
 <p class="muted">请求编号：{{ report.request_id }} · 本报告使用提交时的输入快照</p>
 <template v-if="report.candidate_profile">
  <p>已体现技能：{{ report.candidate_profile.skills.join('、') || '未提取到明确技能' }}</p>
  <details><summary>教育、经历、项目与原文证据</summary>
   <p v-for="(e, i) in report.candidate_profile.education" :key="`edu-${i}`">{{ e.school }} · {{ e.degree }} · {{ e.major }}</p>
   <article v-for="(e, i) in report.candidate_profile.experiences" :key="`exp-${i}`"><h3>{{ e.company }} · {{ e.role }}</h3><p>{{ e.description }}</p></article>
   <article v-for="project in report.candidate_profile.projects" :key="project.name"><h3>{{ project.name }}</h3><p>{{ project.description }}</p></article>
   <blockquote v-for="e in report.candidate_profile.evidence" :key="e.locator + e.quote">{{ e.quote }}（{{ e.locator }}）</blockquote>
  </details>
 </template>
 <template v-if="report.batch_statistics">
  <p>高频未体现技能：{{ report.batch_statistics.high_frequency_missing_skills.join('、') || '无' }}</p>
  <details><summary>技能频率（分母为成功解析岗位数）</summary><ul><li v-for="f in report.batch_statistics.frequencies" :key="f.skill">{{ f.skill }}：{{ f.any_count }} / {{ report.batch_statistics.valid_jobs }}（{{ (f.ratio * 100).toFixed(0) }}%）</li></ul></details>
 </template>
</section>
</template>
