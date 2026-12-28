import { apiBaseUrl } from './api'
import { streamResult, type OnProgress } from './progress'
import type { EvidenceRef, FinalReport, SkillGap } from './types'

export const interestLabels = { pending: '待考虑', interested: '有意向', deferred: '暂缓', archived: '已归档' }
export type Interest = keyof typeof interestLabels
export type JobDraft = { text: string; source: string | null; title?: string | null; company?: string | null; city?: string | null }
export type LibraryJob = JobDraft & {
  id: string; text: string; source: string | null; interest: Interest; note: string; card_label?: string | null;
  created_at: string; updated_at: string;
}
export type SavedResume = { id: string; name: string; created_at: string; has_original_file?: boolean }
export type RunSummary = { id: string; resume_name: string; created_at: string; job_count: number; status: FinalReport['status'] }
export const conditionLabels = { fit: '符合', conflict: '有冲突', unknown: '待确认' }
export type Condition = { key: string; status: keyof typeof conditionLabels; detail: string; evidence: EvidenceRef | null; additional_evidence?: EvidenceRef[] }
export const applicationLabels = { ready: '待投', applied: '已投', interview: '面试', closed: '结束' }
export type ApplicationStage = keyof typeof applicationLabels
export type ApplicationRecord = { job_id: string; stage: ApplicationStage; deadline: string | null; note: string; updated_at: string }
export type InterviewCard = { job_title: string; questions: Array<{ question: string; outline: string[]; resume_evidence: EvidenceRef[]; jd_evidence: EvidenceRef[]; needs_personal_example: boolean }> }
export type Preparation = { job_title: string; source: string | null; resume_evidence: EvidenceRef[]; priority_gaps: SkillGap[]; questions: string[]; intro: string }
export type SavedRun = RunSummary & { jobs: LibraryJob[]; report: FinalReport; conditions: Record<number, Condition[]>; detail_reports: Record<number, FinalReport> }

export class LibraryError extends Error {
  constructor(message: string, readonly status: number, readonly requestId: string | null = null) { super(message) }
}

export async function libraryRequest<T>(path: string, method = 'GET', data?: unknown, signal?: AbortSignal, progress?: OnProgress): Promise<T> {
  const form = data instanceof FormData
  const response = await fetch(`${apiBaseUrl}/library${path}`, {
    method, signal,
    body: data === undefined ? undefined : form ? data : JSON.stringify(data),
    headers: data === undefined || form ? undefined : { Accept: progress ? 'text/event-stream' : 'application/json', 'Content-Type': 'application/json' },
  })
  if (response.ok && progress && response.headers.get('content-type')?.includes('text/event-stream')) return streamResult<T>(response, progress)
  if (response.status === 204) return undefined as T
  if (!response.ok) throw await libraryError(response)
  try {
    return await response.json() as T
  } catch {
    throw new LibraryError('服务器返回了无法解析的响应', response.status)
  }
}

async function libraryError(response: Response) {
  const detail = (await response.json().catch(() => null))?.detail
  const message = Array.isArray(detail) ? detail.map(item => item.msg).join('；')
    : typeof detail === 'string' ? detail : detail?.message || `请求失败 (${response.status})`
  const id = response.headers.get('X-Request-ID')
  return new LibraryError(id ? `${message}（请求编号 ${id}）` : message, response.status, id)
}

export async function fetchResumePreview(id: string, signal: AbortSignal): Promise<Blob> {
  const response = await fetch(`${apiBaseUrl}/library/resumes/${encodeURIComponent(id)}/preview`, {
    signal, cache: 'no-store',
  })
  if (!response.ok) throw await libraryError(response)
  return response.blob()
}

export function compactCardDescription(value: string) {
  const line = value.trim().replace(/\s+/g, ' ')
  return line.length > 64 ? line.slice(0, 64) + '…' : line
}

export function localDate(value: string) {
  return new Date(value).toLocaleString('zh-CN', { hour12: false })
}
