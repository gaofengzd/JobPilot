import { apiBaseUrl } from './api'
import { libraryRequest } from './library'

export type EventKind =
  | 'prepared' | 'submitted' | 'replied' | 'written_test' | 'interview'
  | 'offer' | 'rejected' | 'withdrawn' | 'closed' | 'corrected'

export type Attempt = {
  id: string; job_id: string; source_type: 'variant' | 'other' | 'unknown'; ordinal: number; variant_id: string | null;
  variant_revision: number | null; kit_id: string | null; applied_at: string | null;
  channel: string | null; outcome: string | null; closed_at: string | null; revision: number;
}
export type ApplicationEvent = {
  id: string; attempt_id: string; kind: string; occurred_at: string; recorded_at: string;
  source: 'manual' | 'feedback'; effective_stage: string; note: string;
  idempotency_key: string | null; supersedes_id: string | null;
}
export type Timeline = { job_id: string; attempts: Attempt[]; events: ApplicationEvent[]; current_stage: string }
export type ReminderStatus = 'open' | 'done' | 'postponed' | 'cancelled'
export type Reminder = { id: string; attempt_id: string; due_at: string; timezone: string; status: ReminderStatus; needs_reschedule: boolean; revision: number }
export type FeedbackCandidate = {
  company: string | null; title: string | null; date: string | null;
  event_kind: EventKind | null; quote: string; ambiguous: boolean;
}
export type FeedbackPreview = { candidates: FeedbackCandidate[]; matched_job_ids: string[]; ambiguous_fields: string[] }
export type StatGroup = { key: string; count: number; numerator: number; denominator: number; ratio: number | null; small_sample: boolean }
export type ApplicationStats = {
  from_: string; to: string; cutoff: string; included: number; unknown_date: number;
  distinct_jobs: number; excluded_reasons: string[]; pending: number;
  feedback_numerator: number; feedback_rate: number | null; interview_numerator: number;
  interview_rate: number | null; offer_numerator: number; offer_rate: number | null;
  decided_offer_numerator: number; decided_offer_denominator: number; decided_offer_ratio: number | null;
  groups: StatGroup[]; sample_note: string | null;
}

export const eventKindLabels: Record<string, string> = {
  prepared: '准备', submitted: '已投递', replied: '收到回复', written_test: '笔试',
  interview: '面试', offer: '录用', rejected: '拒绝', withdrawn: '主动撤回',
  closed: '结束', corrected: '更正', legacy_snapshot: '历史记录',
}
export const reminderStatusLabels: Record<ReminderStatus, string> = {
  open: '待办', done: '已完成', postponed: '延后', cancelled: '已取消',
}

export function createAttempt(jobId: string, payload: Record<string, unknown> = {}) {
  return libraryRequest<Attempt>(`/applications/${jobId}/attempts`, 'POST', payload)
}
export function addEvent(attemptId: string, payload: Record<string, unknown>) {
  return libraryRequest<ApplicationEvent>(`/attempts/${attemptId}/events`, 'POST', payload)
}
export function fetchTimeline(jobId: string) {
  return libraryRequest<Timeline>(`/applications/${jobId}/timeline`)
}
export function listReminders(from: string, to: string) {
  return libraryRequest<Reminder[]>(`/reminders?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`)
}
export function addReminder(attemptId: string, dueAt: string, timezone = 'Asia/Shanghai') {
  return libraryRequest<Reminder>(`/attempts/${attemptId}/reminders`, 'POST', { due_at: dueAt, timezone })
}
export function patchReminder(id: string, expectedRevision: number, status: ReminderStatus, dueAt?: string) {
  return libraryRequest<Reminder>(`/reminders/${id}`, 'PATCH', {
    expected_revision: expectedRevision, status, due_at: dueAt || null,
  })
}
export function reminderIcsUrl(id: string) {
  return `${apiBaseUrl}/library/reminders/${id}/calendar.ics`
}
export function previewFeedback(text: string) {
  const form = new FormData()
  form.append('text', text)
  return libraryRequest<FeedbackPreview>('/feedback/preview', 'POST', form)
}
export function applicationStats(from: string, to: string, groupBy = 'channel') {
  return libraryRequest<ApplicationStats>(
    `/application-stats?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}&group_by=${encodeURIComponent(groupBy)}`,
  )
}

export function isoFromLocal(value: string) {
  if (!value) return ''
  const date = new Date(value)
  return isNaN(date.getTime()) ? '' : date.toISOString()
}
