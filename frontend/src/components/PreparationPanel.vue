<script setup lang="ts">
import { ref } from 'vue'
import type { Preparation } from '../library'
const props = defineProps<{ prep: Preparation }>()
const copied = ref('')
async function copy() {
  try {
    await navigator.clipboard.writeText(props.prep.intro)
    copied.value = '已复制'
  } catch {
    copied.value = '可选中下方文字手动复制'
  }
}
</script>
<template>
  <div class="result-block">
    <h3>投递准备清单</h3>
    <h4>可以突出的经历</h4>
    <blockquote v-for="item in prep.resume_evidence" :key="item.locator + item.quote">{{ item.quote }}（{{ item.locator }}）</blockquote>
    <p v-if="!prep.resume_evidence.length">当前简历没有足够证据，建议先核对经历。</p>
    <h4>值得优先弥补的差距</h4>
    <p v-if="!prep.priority_gaps.length">没有可列出的差距。</p>
    <ul><li v-for="item in prep.priority_gaps" :key="item.skill">{{ item.skill }} · {{ item.jd_evidence[0]?.quote }}</li></ul>
    <h4>投递前确认</h4>
    <p v-if="!prep.questions.length">没有从当前筛选条件发现需要确认的事项。</p>
    <ul><li v-for="question in prep.questions" :key="question">{{ question }}</li></ul>
    <h4>自我介绍草稿</h4>
    <blockquote>{{ prep.intro }}</blockquote>
    <button class="ghost" @click="copy">复制自我介绍</button>
    <span v-if="copied" role="status">{{ copied }}</span>
    <p v-if="prep.source"><a :href="prep.source" target="_blank" rel="noreferrer noopener">打开原岗位</a></p>
  </div>
</template>
