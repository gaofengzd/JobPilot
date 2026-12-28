/**
 * 交接信封与向工作台页投递的逻辑。
 * 与 frontend/src/importDraft.ts 对齐信封格式。
 */
import type { JobDraftData } from './extract'

export interface HandoffEnvelope {
  version: 1
  type: 'jobpilot.job-draft'
  session: string
  expires_at: number
  draft: JobDraftData
}

/** 会话有效期（毫秒），与 chrome.storage.session 的 60 秒过期一致。 */
export const SESSION_TTL_MS = 60_000

/** 回环地址允许列表：交付只允许本机工作台。 */
const LOOPBACK_HOSTS = new Set(['127.0.0.1', 'localhost'])

export function isLoopbackOrigin(origin: string): boolean {
  try {
    const url = new URL(origin)
    return LOOPBACK_HOSTS.has(url.hostname)
  } catch {
    return false
  }
}

/** 读取用户配置的工作台源，默认 http://127.0.0.1:8000/ 。 */
export const DEFAULT_WORKBENCH = 'http://127.0.0.1:8000/'

export function normalizeWorkbench(value: string): string {
  let s = (value || DEFAULT_WORKBENCH).trim()
  if (!s) s = DEFAULT_WORKBENCH
  if (!/^https?:\/\//i.test(s)) s = 'http://' + s
  if (!s.endsWith('/')) s += '/'
  return s
}

export function validateWorkbench(value: string): string {
  const normalized = normalizeWorkbench(value)
  const url = new URL(normalized)
  if (url.protocol !== 'http:' || !LOOPBACK_HOSTS.has(url.hostname)) {
    throw new Error('工作台仅支持本机 HTTP 回环地址')
  }
  if (url.username || url.password || url.search || url.hash || url.pathname !== '/') {
    throw new Error('工作台必须是无凭据、无查询参数的根路径')
  }
  if (url.port && (Number(url.port) < 1 || Number(url.port) > 65535)) {
    throw new Error('工作台端口无效')
  }
  return normalized
}

/** 校验源必须为回环地址，否则退回默认，避免把草稿投到外网。 */
export function safeWorkbench(value: string): string {
  try {
    return validateWorkbench(value)
  } catch {
    return DEFAULT_WORKBENCH
  }
}

export function newSessionId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') return crypto.randomUUID()
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

export function buildEnvelope(draft: JobDraftData): HandoffEnvelope {
  return {
    version: 1,
    type: 'jobpilot.job-draft',
    session: newSessionId(),
    expires_at: Date.now() + SESSION_TTL_MS,
    draft,
  }
}
