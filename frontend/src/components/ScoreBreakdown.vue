<script setup lang="ts">
import type { MatchResult } from '../types'
defineProps<{ match: MatchResult }>()
</script>

<template>
  <section v-if="match.information_level" class="breakdown" aria-label="匹配分解读">
    <div class="overview">
      <strong>{{ match.score == null ? '暂不评分' : match.score.toFixed(2) + ' 分' }}</strong>
      <span>信息{{ match.information_level }} · 评分版本 {{ match.score_version }}</span>
    </div>
    <div v-for="(value, name) in match.score_components" :key="name" class="metric">
      <span>{{ name }}</span>
      <meter :value="value" min="0" max="1" :aria-label="String(name)" />
      <b>{{ (value * 100).toFixed(1) }}%</b>
    </div>
    <small>仅计入有依据的维度。信息有限时请先核对 JD 和简历，学历和到岗要求另行判断。</small>
  </section>
</template>

<style scoped>
.breakdown { padding: 18px; margin: 16px 0; border-radius: 12px; background: #f3f8f7; color: #26483e; }
.overview { display: flex; flex-wrap: wrap; gap: 6px 16px; align-items: baseline; margin-bottom: 12px; }
.overview strong { color: #007762; font-size: 22px; }
.metric { display: grid; grid-template-columns: 6em minmax(0, 1fr) 4.5em; align-items: center; gap: 8px; margin: 8px 0; font-size: 14px; }
.metric b { text-align: right; font-variant-numeric: tabular-nums; }
meter { width: 100%; height: 16px; accent-color: #00846c; }
meter::-webkit-meter-optimum-value { background: #00846c; }
small { display: block; margin-top: 12px; color: #50645f; }
</style>
