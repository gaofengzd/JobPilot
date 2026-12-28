import { onMounted, onUnmounted, ref } from 'vue'
import type { JobDraft } from './library'

/**
 * 接收浏览器扩展投递的岗位草稿（显式交接）。
 *
 * 扩展在用户点击「带入 JobPilot」后，由 service worker 新建本机工作台标签，
 * 通过 chrome.scripting.executeScript(world: 'MAIN') 向本页 postMessage 一次。
 * 这里的载荷一律视为不可信草稿：只做结构校验与转义展示，不自动保存、不调用模型。
 */

const MAX_TEXT = 50_000
const MAX_META = 240
const MAX_URL = 2048
const ENVELOPE_TYPE = 'jobpilot.job-draft'

export interface ReceivedDraft {
  draft: JobDraft
  session: string
  receivedAt: number
}

type DraftFields = { text: string; source: string | null; title: string | null; company: string | null; city: string | null }

function isHttpUrl(value: string): boolean {
  try {
    return ['http:', 'https:'].includes(new URL(value).protocol)
  } catch {
    return false
  }
}

function bounded(value: unknown, max: number): string | null {
  return typeof value === 'string' && value.trim() && value.length <= max ? value.trim() : null
}

function validateDraft(raw: unknown): DraftFields | null {
  if (!raw || typeof raw !== 'object') return null
  const d = raw as Record<string, unknown>
  const text = typeof d.text === 'string' ? d.text.trim() : ''
  if (!text || text.length > MAX_TEXT) return null
  const source =
    d.source == null
      ? null
      : typeof d.source === 'string' && d.source.length <= MAX_URL && isHttpUrl(d.source)
        ? d.source
        : null
  return {
    text,
    source,
    title: bounded(d.title, MAX_META),
    company: bounded(d.company, MAX_META),
    city: bounded(d.city, MAX_META),
  }
}

/** 脱敏事件日志：不记录正文与完整 URL 查询串。 */
function logImport(event: string, extra: Record<string, unknown> = {}): void {
  console.debug(`[import] ${event}`, extra)
}

export function useImportDraft() {
  const pending = ref<ReceivedDraft | null>(null)
  const seen = new Set<string>()

  function acknowledge(event: MessageEvent, session: string, accepted: boolean, reason?: string) {
    const message = { type: 'jobpilot.draft-received', version: 1, session, accepted, reason }
    ;(event.source as Window).postMessage(message, window.location.origin)
  }

  function onMessage(event: MessageEvent) {
    if (event.origin !== window.location.origin || event.source !== window) return
    const data = event.data as Record<string, unknown> | null
    if (!data || typeof data !== 'object' || data.type !== ENVELOPE_TYPE) return
    const session = typeof data.session === 'string' ? data.session : ''
    const expiresAt = typeof data.expires_at === 'number' ? data.expires_at : 0
    if (data.version !== 1 || !session) {
      logImport('import.invalid_draft', { reason: 'version/session' })
      return
    }
    if (Date.now() > expiresAt) {
      logImport('import.invalid_draft', { reason: 'expired' })
      return
    }
    if (seen.has(session)) {
      logImport('import.invalid_draft', { reason: 'duplicate' })
      acknowledge(event, session, true)
      return
    }
    const draft = validateDraft(data.draft)
    if (!draft) {
      logImport('import.invalid_draft', { reason: 'draft' })
      return
    }
    seen.add(session)
    logImport('import.draft_received', { textLength: draft.text.length, hasSource: !!draft.source })
    if (pending.value && !window.confirm('已有未确认的岗位草稿，用新草稿替换预览？')) {
      acknowledge(event, session, false, 'existing-pending')
      return
    }
    pending.value = { draft, session, receivedAt: Date.now() }
    acknowledge(event, session, true)
  }

  onMounted(() => window.addEventListener('message', onMessage))
  onUnmounted(() => window.removeEventListener('message', onMessage))

  /** 用户确认带入：消费当前草稿并返回（不落库、不调模型，只填入编辑器）。 */
  function accept(): JobDraft | null {
    const value = pending.value
    pending.value = null
    return value?.draft ?? null
  }

  function dismiss(): void {
    pending.value = null
  }

  return { pending, accept, dismiss }
}
