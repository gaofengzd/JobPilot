import { apiBaseUrl } from './api'
import { libraryRequest } from './library'
import type { EvidenceRef } from './types'

export type VariantState = 'draft' | 'approved' | 'archived'
export type TemplateId = 'general' | 'tech-first'
export type ChangeDecision = 'pending' | 'accepted' | 'rejected' | 'edited'

export type ResumeBullet = { bullet_id: string; order: number; text: string; locator?: string | null }
export type ResumeEntry = {
  entry_id: string; order: number; kind: string; heading: string;
  protected: Record<string, string>; bullets: ResumeBullet[]; hidden: boolean
}
export type ResumeSection = { section_id: string; title: string; order: number; entries: ResumeEntry[] }
export type ResumeDocument = { sections: ResumeSection[] }

export type GuardResult = { verdict: 'pass' | 'block' | 'needs_confirmation'; reasons: string[] }
export type VariantChange = {
  change_id: string; entry_id: string; bullet_id: string; before: string; after: string;
  reason: string; evidence: EvidenceRef[]; guard: GuardResult; decision: ChangeDecision; edited_text?: string | null;
  source_text?: string | null; source_digest?: string | null; source_locator?: string | null;
  rule_version?: string | null; confirmation_digest?: string | null
}

export type Variant = {
  id: string; parent_id: string | null; run_id: string; job_index: number; job_id: string;
  resume_id: string; jd_digest: string; source_digest: string; state: VariantState;
  revision: number; created_at: string; finalized_at: string | null
}
export type VariantDetail = Variant & {
  document: ResumeDocument; changes: VariantChange[]; fact_refs: unknown[]; template_id: TemplateId
}
export type VariantSummary = Variant

export const guardVerdictLabels: Record<GuardResult['verdict'], string> = {
  pass: '通过', block: '冲突', needs_confirmation: '待核实',
}
export const changeDecisionLabels: Record<ChangeDecision, string> = {
  pending: '待审核', accepted: '已接受', rejected: '已拒绝', edited: '已编辑',
}
export const variantStateLabels: Record<VariantState, string> = {
  draft: '草稿', approved: '已定稿', archived: '已归档',
}

export function createVariant(runId: string, index: number, payload: Record<string, unknown> = {}) {
  return libraryRequest<VariantDetail>(`/runs/${runId}/variants/${index}`, 'POST', payload)
}
export function listVariants(jobId?: string) {
  return libraryRequest<VariantSummary[]>(`/variants${jobId ? `?job_id=${encodeURIComponent(jobId)}` : ''}`)
}
export function getVariant(id: string) { return libraryRequest<VariantDetail>(`/variants/${id}`) }
export function patchVariant(id: string, payload: { expected_revision: number; operations: Array<Record<string, unknown>> }) {
  return libraryRequest<VariantDetail>(`/variants/${id}`, 'PATCH', payload)
}
export function approveVariant(id: string, expectedRevision?: number) {
  return libraryRequest<VariantDetail>(`/variants/${id}/approve`, 'POST', expectedRevision ? { expected_revision: expectedRevision } : undefined)
}
export function forkVariant(id: string) { return libraryRequest<VariantDetail>(`/variants/${id}/fork`, 'POST') }
export function deleteVariant(id: string) { return libraryRequest<void>(`/variants/${id}`, 'DELETE') }
export function exportUrl(id: string, fmt: string) { return `${apiBaseUrl}/library/variants/${id}/export?fmt=${encodeURIComponent(fmt)}` }
