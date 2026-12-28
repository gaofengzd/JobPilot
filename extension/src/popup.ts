/**
 * 弹窗：读取当前标签页、提取岗位、预览，并提供「带入 JobPilot」与「复制纯文本」。
 */
import { DEFAULT_WORKBENCH, validateWorkbench } from './deliver'
import type { ScrapeResult } from './extract'

const $ = (id: string) => document.getElementById(id) as HTMLElement

function setText(id: string, value: string) {
  $(id).textContent = value
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

async function activeTabId(): Promise<number | null> {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
  return tab && tab.id != null ? tab.id : null
}

async function runExtraction(tabId: number): Promise<ScrapeResult | null> {
  await chrome.scripting.executeScript({ target: { tabId }, files: ['extract-injected.js'] })
  const results = await chrome.scripting.executeScript({
    target: { tabId },
    func: () => {
      const fn = (globalThis as { __jobpilotScrape?: (sel?: string | null) => unknown }).__jobpilotScrape
      if (typeof fn !== 'function') return null
      const selection = window.getSelection()?.toString() || ''
      return fn(selection) as unknown
    },
  })
  const result = results[0]?.result
  return result && typeof result === 'object' ? (result as ScrapeResult) : null
}

function render(draft: ScrapeResult | null) {
  const busy = $('busy')
  const preview = $('preview')
  const actions = $('actions')
  const empty = $('empty')
  const multi = $('multi')
  busy.hidden = true
  if (!draft) {
    preview.hidden = true
    actions.hidden = true
    empty.hidden = false
    multi.hidden = true
    return
  }
  empty.hidden = true
  preview.hidden = false
  actions.hidden = false
  multi.hidden = !draft.multi

  setText('meta-title', draft.title || '（未识别标题）')
  setText('meta-company', draft.company || '（未识别公司）')
  setText('meta-city', draft.city || '（未识别城市）')
  setText('meta-source', draft.source || '（来源已清理或不可用）')
  const excerpt = draft.text.length > 600 ? draft.text.slice(0, 600) + ' …' : draft.text
  const bodyEl = $('body-preview')
  bodyEl.innerHTML = escapeHtml(excerpt).replace(/\n/g, '<br>')
  const lenEl = $('text-len')
  lenEl.textContent = `正文 ${draft.text.length} 字`
  ;($('deliver') as HTMLButtonElement).disabled = !draft.text.trim()
}

async function main() {
  chrome.runtime.onMessage.addListener(message => {
    if (message?.type !== 'jobpilot.delivery-result') return
    if (message.status === 'received') setText('status', '工作台已收到预览，请确认带入。')
    else if (message.status === 'opened') setText('status', '已打开标签，等待工作台接收确认。')
    else setText('status', `交接待处理：${message.reason || '请重试或复制纯文本。'}`)
  })
  const input = $('workbench') as HTMLInputElement
  const stored = await chrome.storage.local.get('workbench')
  input.value = String(stored.workbench || DEFAULT_WORKBENCH)

  $('save-workbench').addEventListener('click', async () => {
    try {
      const workbench = validateWorkbench(input.value)
      await chrome.storage.local.set({ workbench })
      input.value = workbench
      setText('status', '工作台地址已保存。')
    } catch (cause) {
      setText('status', `配置无效：${cause instanceof Error ? cause.message : String(cause)}`)
    }
  })

  const tabId = await activeTabId()
  if (tabId === null) {
    render(null)
    return
  }
  let draft: ScrapeResult | null = null
  try {
    draft = await runExtraction(tabId)
  } catch {
    draft = null
  }
  render(draft)
  currentDraft = draft

  $('deliver').addEventListener('click', async () => {
    if (!currentDraft || !currentDraft.text.trim()) return
    try {
      const result = await chrome.runtime.sendMessage({ type: 'jobpilot.deliver', draft: currentDraft })
      if (result?.status === 'received') setText('status', '工作台已收到预览，请确认带入。')
      else if (result?.status === 'opened') setText('status', '已打开标签，等待工作台接收确认。')
      else setText('status', `交接待处理：${result?.reason || '请重试或复制纯文本。'}`)
    } catch (cause) {
      setText('status', `交付失败：${cause instanceof Error ? cause.message : String(cause)}`)
    }
  })

  $('copy').addEventListener('click', async () => {
    if (!currentDraft || !currentDraft.text.trim()) return
    try {
      await navigator.clipboard.writeText(currentDraft.text)
      setText('status', '已复制纯文本，可到工作台粘贴。')
    } catch {
      setText('status', '复制失败，请手动选择复制。')
    }
  })
}

let currentDraft: ScrapeResult | null = null
void main()
