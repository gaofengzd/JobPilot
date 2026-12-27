import type { FinalReport } from './types'
import { streamResult, type OnProgress } from './progress'
import type { JobDraft } from './library'

export const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://127.0.0.1:8000' : window.location.origin)).replace(/\/$/, '')
export type JobRow = Omit<JobDraft, 'source'> & { source: string }
export type AnalysisSnapshot = { resumeId: string; rows: JobRow[]; advice: boolean; preferences?: Record<string, unknown> }

export async function requestAnalysis(snapshot: AnalysisSnapshot, signal?: AbortSignal, progress?: OnProgress): Promise<FinalReport> {
  const payload = {
    resume_id: snapshot.resumeId,
    jobs: snapshot.rows.map(row => ({ text: row.text, source: row.source || null })),
    need_advice: snapshot.advice, preferences: snapshot.preferences,
  }
  const response = await fetch(`${apiBaseUrl}/library/runs/instant`, {
    method: 'POST', headers: { Accept: progress ? 'text/event-stream' : 'application/json', 'Content-Type': 'application/json' }, body: JSON.stringify(payload), signal,
  })
  if (response.ok && progress && response.headers.get('content-type')?.includes('text/event-stream')) return streamResult<FinalReport>(response, progress)
  const data: unknown = await response.json().catch(() => null)
  const requestId = response.headers.get('X-Request-ID') || ''
  if (!response.ok) {
    const detail = data && typeof data === 'object' && 'detail' in data ? data.detail : null
    let message = `HTTP ${response.status}`
    if (Array.isArray(detail)) message = detail.map(item => item.msg || '参数有误').join('；')
    else if (detail && typeof detail === 'object' && 'message' in detail) message = String(detail.message)
    else if (typeof detail === 'string') message = detail
    throw new Error(`${message}${requestId ? `（请求编号：${requestId}）` : ''}`)
  }
  if (!data || typeof data !== 'object' || !('request_id' in data) || !('job_profiles' in data) || !('status' in data)) throw new Error('API 返回格式不符合报告契约')
  return data as FinalReport
}
