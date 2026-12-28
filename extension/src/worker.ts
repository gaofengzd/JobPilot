import { buildEnvelope, safeWorkbench, type HandoffEnvelope } from './deliver'
import type { JobDraftData } from './extract'

interface DeliverRequest {
  type: 'jobpilot.deliver'
  draft: JobDraftData
}

type Pending = { envelope: HandoffEnvelope; origin: string }
type DeliveryResult = { received: boolean; reason?: string }

const pendingByTab = new Map<number, Pending>()
const delivered = new Set<number>()
const MAX_ATTEMPTS = 3

function draftKey(tabId: number): string {
  return `draft:${tabId}`
}

async function getOrigin(): Promise<string> {
  const stored = await chrome.storage.local.get('workbench')
  return new URL(safeWorkbench(String(stored.workbench || ''))).origin
}

async function persist(tabId: number, pending: Pending): Promise<void> {
  await chrome.storage.session.set({
    [draftKey(tabId)]: { ...pending, expires_at: pending.envelope.expires_at },
  })
}

async function clear(tabId: number): Promise<void> {
  pendingByTab.delete(tabId)
  await chrome.storage.session.remove(draftKey(tabId))
}

async function loadPending(tabId: number): Promise<Pending | null> {
  const memory = pendingByTab.get(tabId)
  if (memory) return memory
  const stored = await chrome.storage.session.get(draftKey(tabId))
  const pending = stored[draftKey(tabId)] as Pending | undefined
  if (pending?.envelope) pendingByTab.set(tabId, pending)
  return pending || null
}

function postEnvelope(tabId: number, envelope: HandoffEnvelope): Promise<DeliveryResult> {
  return chrome.scripting.executeScript({
    target: { tabId },
    world: 'MAIN',
    func: async (data: HandoffEnvelope): Promise<DeliveryResult> => {
      return new Promise<DeliveryResult>(resolve => {
        const timer = setTimeout(() => finish({ received: false, reason: 'timeout' }), 1200)
        const finish = (result: DeliveryResult) => {
          clearTimeout(timer)
          window.removeEventListener('message', onMessage)
          resolve(result)
        }
        const onMessage = (event: MessageEvent) => {
          if (event.origin !== window.location.origin || event.source !== window) return
          const message = event.data as { type?: string; session?: string; accepted?: boolean; reason?: string }
          if (message.type !== 'jobpilot.draft-received' || message.session !== data.session) return
          finish({ received: message.accepted === true, reason: message.reason })
        }
        window.addEventListener('message', onMessage)
        window.postMessage(data, window.location.origin)
      })
    },
    args: [envelope],
  }).then(results => results[0]?.result || { received: false, reason: 'no-response' })
}

async function deliver(tabId: number, pending: Pending, attempt = 1): Promise<{ status: string; reason?: string }> {
  if (delivered.has(tabId)) return { status: 'received' }
  const tab = await chrome.tabs.get(tabId).catch(() => null)
  if (!tab?.url || tab.id === undefined) {
    await clear(tabId)
    return { status: 'failed', reason: 'tab-missing' }
  }
  if (Date.now() > pending.envelope.expires_at) {
    await clear(tabId)
    return { status: 'expired', reason: 'expired' }
  }
  let url: URL
  try {
    url = new URL(tab.url)
  } catch {
    await clear(tabId)
    return { status: 'failed', reason: 'invalid-target' }
  }
  if (url.origin !== pending.origin || url.pathname !== '/') {
    await clear(tabId)
    return { status: 'failed', reason: 'wrong-target' }
  }
  let result: DeliveryResult
  try {
    result = await postEnvelope(tabId, pending.envelope)
  } catch {
    result = { received: false, reason: 'injection-failed' }
  }
  console.debug('[import.delivery_result]', { status: result.received ? 'received' : 'pending', attempt })
  if (result.received) {
    delivered.add(tabId)
    await clear(tabId)
    return { status: 'received' }
  }
  if (attempt < MAX_ATTEMPTS) {
    setTimeout(() => { void deliver(tabId, pending, attempt + 1) }, 250 * attempt)
    return { status: 'opened', reason: result.reason }
  }
  return { status: 'failed', reason: result.reason || 'unconfirmed' }
}

chrome.runtime.onMessage.addListener((message: DeliverRequest, _sender, sendResponse) => {
  if (message?.type !== 'jobpilot.deliver' || !message.draft) return undefined
  void (async () => {
    try {
      const origin = await getOrigin()
      const pending: Pending = { envelope: buildEnvelope(message.draft), origin }
      const tab = await chrome.tabs.create({ url: origin })
      if (tab.id === undefined) {
        sendResponse({ status: 'failed', reason: 'tab-create-failed' })
        return
      }
      pendingByTab.set(tab.id, pending)
      await persist(tab.id, pending)
      if (tab.status === 'complete') sendResponse(await deliver(tab.id, pending))
      else sendResponse({ status: 'opened' })
    } catch (cause) {
      sendResponse({ status: 'failed', reason: cause instanceof Error ? cause.message : String(cause) })
    }
  })()
  return true
})

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status !== 'complete' || !tab.url) return
  void (async () => {
    const pending = await loadPending(tabId)
    if (pending) {
      const result = await deliver(tabId, pending)
      await chrome.runtime.sendMessage({ type: 'jobpilot.delivery-result', ...result }).catch(() => {})
    }
  })()
})

chrome.tabs.onRemoved.addListener(tabId => {
  delivered.delete(tabId)
  void clear(tabId)
})
