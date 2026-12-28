<script setup lang="ts">
import { computed } from 'vue'
import type { ResumeDocument } from '../variants'

const props = defineProps<{ document: ResumeDocument }>()

const sections = computed(() => [...props.document.sections]
  .map(section => ({ ...section, entries: section.entries.filter(entry => !entry.hidden) }))
  .sort((a, b) => a.order - b.order))
</script>

<template>
  <div class="variant-doc">
    <section v-for="section in sections" :key="section.section_id" class="variant-section">
      <h4>{{ section.title }}</h4>
      <div
        v-for="entry in [...section.entries].sort((a, b) => a.order - b.order)"
        :key="entry.entry_id"
        class="variant-entry"
      >
        <p v-if="entry.kind === 'skill'">
          <span v-for="bullet in entry.bullets" :key="bullet.bullet_id">{{ bullet.text }}</span>
        </p>
        <template v-else>
          <strong>{{ entry.heading }}</strong>
          <p v-if="Object.keys(entry.protected).length" class="variant-meta">
            {{ Object.values(entry.protected).join(' · ') }}
          </p>
          <ul>
            <li v-for="bullet in [...entry.bullets].sort((a, b) => a.order - b.order)" :key="bullet.bullet_id">
              {{ bullet.text }}
            </li>
          </ul>
        </template>
      </div>
    </section>
  </div>
</template>

<style scoped>
.variant-doc { display: grid; gap: 10px; }
.variant-section { border-top: 1px solid #e6ede9; padding-top: 8px; }
.variant-section h4 { margin: 0 0 6px; font-size: 14px; }
.variant-entry { margin: 0 0 8px; font-size: 13px; }
.variant-entry.hidden { opacity: 0.45; }
.variant-meta { margin: 2px 0 4px; color: #546478; font-size: 12px; }
.variant-entry ul { margin: 4px 0 0; padding-left: 18px; }
</style>
