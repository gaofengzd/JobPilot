import { apiBaseUrl } from './api'
import { libraryRequest } from './library'

export type PriorityBucket = 'followup' | 'conflict' | 'needs_info' | 'confirm' | 'ready'
export type JobPriority = {
  job_index: number; bucket: PriorityBucket; reasons: string[]; next_action: string;
  interested: boolean; deadline: string | null; deadline_status: 'past' | 'upcoming' | 'unknown';
  score: number | null; evaluated_at: string;
}
export type AtsStatus = 'pass' | 'warn' | 'unknown'
export type AtsCheck = { check_id: string; status: AtsStatus; message: string; evidence: string }
export type AtsComparisonItem = {
  check_id: string; original_status: AtsStatus; selected_status: AtsStatus;
  original_detail: string; selected_detail: string;
}
export type AtsReview = {
  variant_id: string; variant_revision: number; job_id: string; job_title: string;
  version: string; checks: AtsCheck[]; comparison: AtsComparisonItem[];
}
export type ChannelKind = 'greeting' | 'email' | 'cover_letter' | 'qa'
export type KitItemStatus = 'ready' | 'needs_confirmation' | 'failed'
export type AnswerRef = { answer_id: string; revision: number }
export type KitItem = {
  item_id: string; kind: ChannelKind; body: string;
  fact_refs: Array<{ fact_id: string; revision: number }>;
  answer_refs: AnswerRef[]; question: string | null;
  status: KitItemStatus; needs_confirmation: string[]; revision: number;
}
export type ApplicationKit = {
  id: string; run_id: string; job_index: number; job_id: string;
  variant_id: string | null; variant_revision: number | null;
  revision: number; state: 'draft' | 'approved'; created_at: string;
  requested_mode: 'local' | 'assisted'; effective_mode: 'local' | 'assisted'; degraded_reason: string | null;
  selected_item_ids: string[]; items: KitItem[];
}

export const priorityLabels: Record<PriorityBucket, string> = {
  followup: '跟进', conflict: '存在冲突', needs_info: '补充信息', confirm: '待确认', ready: '可准备',
}
export const atsStatusLabels: Record<AtsStatus, string> = { pass: '通过', warn: '需注意', unknown: '未知' }
export const channelLabels: Record<ChannelKind, string> = {
  greeting: '招呼语', email: '邮件', cover_letter: '求职信', qa: '申请问答',
}
export const kitItemStatusLabels: Record<KitItemStatus, string> = {
  ready: '可发送', needs_confirmation: '待确认', failed: '缺失信息',
}

export function listPriorities(runId: string) {
  return libraryRequest<JobPriority[]>(`/runs/${runId}/priorities`)
}
export function atsReview(variantId: string) {
  return libraryRequest<AtsReview>(`/variants/${variantId}/ats-review`)
}
export function createKit(runId: string, index: number, payload: Record<string, unknown>) {
  return libraryRequest<ApplicationKit>(`/runs/${runId}/kits/${index}`, 'POST', payload)
}
export function listKits(runId?: string, jobId?: string) {
  const query = runId ? `run_id=${encodeURIComponent(runId)}` : jobId ? `job_id=${encodeURIComponent(jobId)}` : ''
  return libraryRequest<ApplicationKit[]>(`/kits${query ? `?${query}` : ''}`)
}
export function getKit(id: string) {
  return libraryRequest<ApplicationKit>(`/kits/${id}`)
}
export function patchKitItem(id: string, itemId: string, expectedRevision: number, body: string, confirm = false) {
  return libraryRequest<ApplicationKit>(`/kits/${id}/items/${itemId}`, 'PATCH', {
    expected_revision: expectedRevision, body, confirm,
  })
}
export function approveKit(id: string, expectedRevision?: number, selectedItemIds?: string[]) {
  return libraryRequest<ApplicationKit>(`/kits/${id}/approve`, 'POST', {
    expected_revision: expectedRevision ?? null,
    selected_item_ids: selectedItemIds ?? null,
  })
}
export function exportKitUrl(id: string) {
  return `${apiBaseUrl}/library/kits/${id}/export`
}
