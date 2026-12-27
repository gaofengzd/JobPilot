/**
 * Service Worker：接收弹窗「带入 JobPilot」请求，新建工作台标签，
 * 通过 chrome.storage.session（60 秒过期）暂存草稿，加载完成后向页面投递一次。
 */
import { buildEnvelope, safeWorkbench, type HandoffEnvelope } from './deliver'
import type { JobDraftData } from './extract'

interface DeliverRequest {
  type: 'jobpilot.deliver'
  draft: JobDraftData
}

type Pending = { envelope: HandoffEnvelope; origin: string }

const pendingByTab = new Map<number, Pending>()
const delivered = new Set<number>()

async function getOrigin(): Promise<string> {
  const stored = await chrome.storage.local.get('workbench')
  // safeWorkbench 返回带尾斜杠的完整地址（供 tabs.create 导航），
  // 此处取 `.origin` 用于与加载后 tab.url 的 origin 精确比对。
  return new URL(safeWorkbench(String(stored.workbench || ''))).origin
}

function draftKey(tabId: number): string {
  return `draft:${tabId}`
}

async function persist(tabId: number, envelope: HandoffEnvelope): Promise<void> {
  await chrome.storage.session.set({ [draftKey(tabId)]: { envelope, expires_at: envelope.expires_at } })
}

async function clear(tabId: number): Promise<void> {
  await chrome.storage.session.remove(draftKey(tabId))
}

function postEnvelope(tabId: number, envelope: HandoffEnvelope): Promise<unknown> {
  return chrome.scripting.executeScript({
    target: { tabId },
    world: 'MAIN',
    func: (data: unknown) => {
      ;(window as Window).postMessage(data, window.location.origin)
      return true
    },
    args: [envelope],
  })
}

async function deliver(tabId: number, pending: Pending): Promise<void> {
  if (delivered.has(tabId)) return
  const tab = await chrome.tabs.get(tabId).catch(() => null)
  if (!tab || !tab.url || tab.id === undefined) return
  if (Date.now() > pending.envelope.expires_at) {
    await clear(tabId)
    delivered.add(tabId)
    return
  }
  // 校验顶层窗口、准确 origin 与路径。
  if (tab.windowId !== undefined) {
    const win = await chrome.windows.get(tab.windowId).catch(() => null)
    if (win && win.type && win.type !== 'normal') return
  }
  try {
    const url = new URL(tab.url)
    if (url.origin !== pending.origin) return
  } catch {
    return
  }
  delivered.add(tabId)
  await postEnvelope(tabId, pending.envelope).catch(() => {})
  await clear(tabId)
}

chrome.runtime.onMessage.addListener((message: DeliverRequest, _sender, sendResponse) => {
  if (message && message.type === 'jobpilot.deliver' && message.draft) {
    void (async () => {
      const origin = await getOrigin()
      const envelope = buildEnvelope(message.draft)
      const tab = await chrome.tabs.create({ url: origin })
      if (tab.id === undefined) return
      pendingByTab.set(tab.id, { envelope, origin })
      await persist(tab.id, envelope)
      // 竞态：标签可能已先于本回调完成加载。
      if (tab.status === 'complete') await deliver(tab.id, pendingByTab.get(tab.id)!)
      sendResponse({ ok: true })
    })()
    return true // 异步响应
  }
  return undefined
})

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === 'complete' && pendingByTab.has(tabId) && tab.url) {
    void deliver(tabId, pendingByTab.get(tabId)!)
  }
})

chrome.tabs.onRemoved.addListener(tabId => {
  if (pendingByTab.has(tabId)) {
    pendingByTab.delete(tabId)
    void clear(tabId)
  }
  delivered.delete(tabId)
})
