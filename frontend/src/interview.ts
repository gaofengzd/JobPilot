import { apiBaseUrl } from './api'
import { libraryRequest } from './library'
import type { EvidenceRef } from './types'

export type NoteCategory = 'company_fact' | 'job_text' | 'personal_judgment' | 'unverified'
export type CompanyNote = {
  id: string; job_id: string; title: string; source_url: string | null; excerpt: string;
  observed_on: string; category: NoteCategory; revision: number; created_at: string;
}
export type StarStep = { label: string; prompt: string; evidence: EvidenceRef[]; needs_input: boolean }
export type PlanQuestion = {
  question_id: string; category: string; prompt: string; jd_refs: EvidenceRef[];
  fact_refs: Array<{ fact_id: string; revision: number }>; outline: string[]; star: StarStep[];
  missing_fields: string[];
}
export type Feedback = { grounded: string[]; suggestions: string[]; unverified: string[]; follow_up: string | null }
export type InterviewTurn = {
  id: string; session_id: string; question_id: string; answer: string; feedback: Feedback;
  requested_mode: 'local' | 'assisted'; effective_mode: 'local' | 'assisted'; degraded_reason: string | null; created_at: string;
}
export type Debrief = {
  actual_questions: string[]; reflection: string; todos: string[];
  save_as_fact: unknown | null; save_as_answer: unknown | null;
  saved_fact_id: string | null; saved_answer_id: string | null;
}
export type InterviewSession = {
  id: string; attempt_id: string | null; run_id: string; job_index: number; job_id: string;
  variant_id: string | null; variant_revision: number | null; status: string; revision: number;
  plan: { session_id: string; job_id: string; job_title: string; source_label: string; variant_id: string | null; questions: PlanQuestion[] };
  turns: InterviewTurn[]; debrief: Debrief | null; created_at: string;
}

export const noteCategoryLabels: Record<NoteCategory, string> = {
  company_fact: '公司公开事实', job_text: '岗位原文', personal_judgment: '本人判断', unverified: '待核实',
}
export const starLabels: Record<string, string> = {
  situation: '情境', task: '任务', action: '本人行动', result: '结果', reflection: '反思',
}

export function listCompanyNotes(jobId: string) {
  return libraryRequest<CompanyNote[]>(`/jobs/${jobId}/company-notes`)
}
export function addCompanyNote(jobId: string, payload: Record<string, unknown>) {
  return libraryRequest<CompanyNote>(`/jobs/${jobId}/company-notes`, 'POST', payload)
}
export function patchCompanyNote(id: string, payload: Record<string, unknown>) {
  return libraryRequest<CompanyNote>(`/company-notes/${id}`, 'PATCH', payload)
}
export function deleteCompanyNote(id: string) {
  return libraryRequest<void>(`/company-notes/${id}`, 'DELETE')
}
export function listSessions(filters: { job_id?: string | null; attempt_id?: string | null; run_id?: string | null }) {
  const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value) as string[][])
  return libraryRequest<InterviewSession[]>(`/interview-sessions${query.size ? `?${query}` : ''}`)
}
export function createSession(payload: Record<string, unknown>) {
  return libraryRequest<InterviewSession>('/interview-sessions', 'POST', payload)
}
export function getSession(id: string) {
  return libraryRequest<InterviewSession>(`/interview-sessions/${id}`)
}
export function deleteSession(id: string) {
  return libraryRequest<void>(`/interview-sessions/${id}`, 'DELETE')
}
export function addAnswer(id: string, questionId: string, answer: string, mode: 'local' | 'assisted' = 'local', modelAuthorized = false) {
  return libraryRequest<InterviewTurn>(`/interview-sessions/${id}/answers`, 'POST', {
    question_id: questionId, answer, mode, model_authorized: modelAuthorized,
  })
}
export function debriefSession(id: string, payload: Record<string, unknown>) {
  return libraryRequest<InterviewSession>(`/interview-sessions/${id}/debrief`, 'POST', payload)
}
export function exportSessionUrl(id: string) {
  return `${apiBaseUrl}/library/interview-sessions/${id}/export.md`
}
