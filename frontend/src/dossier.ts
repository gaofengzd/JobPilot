import { libraryRequest } from './library'
import type { EvidenceRef } from './types'

export type Preferences = { city: string | null; days_per_week: number | null; months: number | null; available_from: string | null }
export type ContactInfo = { phone?: string | null; email?: string | null; wechat?: string | null; city?: string | null }
export type UserProfile = { revision: number; preferences: Preferences; contact: ContactInfo; target_roles: string[]; updated_at: string | null }

export type FactKind = 'project' | 'experience' | 'education' | 'skill' | 'achievement'
export type FactState = 'pending' | 'confirmed' | 'revoked'
export type FactContent = {
  summary: string; role?: string | null; start_date?: string | null; end_date?: string | null;
  technologies?: string[]; results?: string[]; notes?: string | null;
}
export type FactRevision = {
  fact_id: string; revision: number; content: FactContent; source_type: 'resume' | 'material' | 'manual';
  resume_id?: string | null; material_id?: string | null; evidence?: EvidenceRef | null; state: FactState; confirmed_at?: string | null;
}
export type Fact = { id: string; kind: FactKind; group_id: string; active_revision: number; archived_at?: string | null; current: FactRevision; revisions: FactRevision[] }

export type FactCandidate = {
  kind: FactKind; group_id: string; content: FactContent; source_type: 'resume' | 'material' | 'manual';
  resume_id?: string | null; material_id?: string | null; evidence?: EvidenceRef | null; provenance: string;
}
export type AnswerScope = 'job' | 'company' | 'general'
export type AnswerEntry = {
  id: string; question_key: string; question: string; answer: string; scope: AnswerScope; scope_ref?: string | null;
  sensitivity: 'normal' | 'sensitive'; state: 'active' | 'revoked'; revision: number; valid_until?: string | null; updated_at: string;
}
export type AnswerResolution = { status: 'resolved' | 'needs_confirmation' | 'missing'; question: string; answer?: AnswerEntry | null; reason?: string | null }

export const factKindLabels: Record<FactKind, string> = { project: '项目', experience: '经历', education: '教育', skill: '技能', achievement: '成果' }
export const factStateLabels: Record<FactState, string> = { pending: '待核实', confirmed: '已确认', revoked: '已撤销' }

export function getProfile() { return libraryRequest<UserProfile>('/profile') }
export function saveProfile(payload: { expected_revision: number; preferences: Preferences; contact: ContactInfo; target_roles: string[] }) {
  return libraryRequest<UserProfile>('/profile', 'PUT', payload)
}

export function listFacts() { return libraryRequest<Fact[]>('/facts') }
export function listFactCandidates(runId: string) { return libraryRequest<FactCandidate[]>(`/runs/${runId}/fact-candidates`) }
export function createFact(payload: Record<string, unknown>) { return libraryRequest<Fact>('/facts', 'POST', payload) }
export function confirmFact(id: string) { return libraryRequest<Fact>(`/facts/${id}/confirm`, 'POST') }
export function revokeFact(id: string) { return libraryRequest<Fact>(`/facts/${id}/revoke`, 'POST') }
export function updateFact(id: string, payload: { expected_revision: number; content: FactContent }) {
  return libraryRequest<Fact>(`/facts/${id}`, 'PATCH', payload)
}
export function deleteFact(id: string) { return libraryRequest<void>(`/facts/${id}`, 'DELETE') }

export function listAnswers() { return libraryRequest<AnswerEntry[]>('/answers') }
export function createAnswer(payload: Record<string, unknown>) { return libraryRequest<AnswerEntry>('/answers', 'POST', payload) }
export function updateAnswer(id: string, payload: Record<string, unknown>) { return libraryRequest<AnswerEntry>(`/answers/${id}`, 'PATCH', payload) }
export function deleteAnswer(id: string) { return libraryRequest<void>(`/answers/${id}`, 'DELETE') }
export function resolveAnswer(question: string, jobId?: string | null, company?: string | null) {
  return libraryRequest<AnswerResolution>('/answers/resolve', 'POST', { question, job_id: jobId || null, company: company || null })
}
