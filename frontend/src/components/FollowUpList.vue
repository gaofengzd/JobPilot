<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { localDate } from '../library'
import { isoFromLocal, listReminders, patchReminder, reminderIcsUrl, reminderStatusLabels } from '../tracking'
import type { Reminder, ReminderStatus } from '../tracking'

const reminders = ref<Reminder[]>([])
const busy = ref(false)
const error = ref('')
const message = ref('')

const actionable = computed(() => reminders.value.filter(item => !item.needs_reschedule))
const rescheduling = computed(() => reminders.value.filter(item => item.needs_reschedule))
const overdue = computed(() => actionable.value.filter(item => new Date(item.due_at) < new Date() && !isToday(item.due_at)))
const today = computed(() => actionable.value.filter(item => isToday(item.due_at)))
const upcoming = computed(() => actionable.value.filter(item => new Date(item.due_at) > new Date() && !isToday(item.due_at)))
const sections = computed(() => [
  { label: '需重新安排', items: rescheduling.value },
  { label: '逾期', items: overdue.value },
  { label: '今天', items: today.value },
  { label: '未来七天', items: upcoming.value },
])

function isToday(value: string) {
  const date = new Date(value)
  const now = new Date()
  return date.getFullYear() === now.getFullYear() && date.getMonth() === now.getMonth() && date.getDate() === now.getDate()
}

async function load() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    const now = new Date()
    const from = new Date(now.getTime() - 365 * 24 * 3600 * 1000).toISOString()
    const to = new Date(now.getTime() + 8 * 24 * 3600 * 1000).toISOString()
    reminders.value = await listReminders(from, to)
  }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}
onMounted(load)

async function setStatus(item: Reminder, status: ReminderStatus) {
  if (busy.value) return
  let dueAt: string | undefined
  if (status === 'postponed') {
    const value = window.prompt('请输入新的提醒时间（YYYY-MM-DDTHH:mm）')
    if (!value) return
    dueAt = isoFromLocal(value)
    if (!dueAt) { error.value = '请输入有效的新提醒时间'; return }
  }
  busy.value = true; error.value = ''; message.value = ''
  try {
    const updated = await patchReminder(item.id, item.revision, status, dueAt)
    reminders.value = updated.status === 'open'
      ? reminders.value.map(item => item.id === updated.id ? updated : item)
      : reminders.value.filter(item => item.id !== updated.id)
    message.value = '提醒状态已更新'
  }
  catch (cause) { error.value = cause instanceof Error ? cause.message : String(cause) }
  finally { busy.value = false }
}

function shortId(value: string) {
  return value.slice(0, 8)
}
</script>

<template>
  <section class="panel report-panel">
    <h2>跟进提醒</h2>
    <p class="muted">展示逾期、今天与未来七天的待办提醒。首版仅在打开页面时计算，不后台推送。</p>
    <div class="toolbar">
      <button class="ghost" :disabled="busy" @click="load">刷新</button>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="message" role="status">{{ message }}</p>
    <p v-if="!reminders.length" class="muted">暂无待办提醒。</p>

    <template v-for="section in sections" :key="section.label">
      <h3>{{ section.label }}</h3>
      <p v-if="!section.items.length" class="muted">无</p>
      <ul v-else class="reminder-list">
        <li v-for="item in section.items" :key="item.id" class="reminder-item">
          <div>
            <b>{{ localDate(item.due_at) }}</b>
            <small class="muted"> · 投递轮次 {{ shortId(item.attempt_id) }} · {{ reminderStatusLabels[item.status] }}</small>
          </div>
          <div class="reminder-actions">
            <button class="link-button" :disabled="busy" @click="setStatus(item, 'done')">完成</button>
            <button class="link-button" :disabled="busy" @click="setStatus(item, 'postponed')">延后</button>
            <button class="link-button" :disabled="busy" @click="setStatus(item, 'cancelled')">取消</button>
            <a class="source-link" :href="reminderIcsUrl(item.id)">导出日历</a>
          </div>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.toolbar { margin-bottom: 8px; }
.reminder-list { list-style: none; padding: 0; margin: 0; }
.reminder-item { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; padding: 8px 0; border-top: 1px dashed #e0e7e6; }
.reminder-actions { display: flex; gap: 10px; align-items: center; }
</style>
