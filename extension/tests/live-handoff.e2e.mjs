import { chromium, expect } from '../../frontend/node_modules/@playwright/test/index.mjs'

const workbenchUrl = process.env.JOBPILOT_TEST_URL
const extensionPath = process.env.JOBPILOT_EXTENSION_DIR
const profile = process.env.JOBPILOT_PROFILE_TEMP
const sourceUrl = process.env.JOBPILOT_SOURCE_URL
const channel = process.env.JOBPILOT_BROWSER_CHANNEL
if (!workbenchUrl || !extensionPath || !profile || !sourceUrl || channel !== 'msedge') {
  throw new Error('Live handoff requires a workbench, extension, temporary profile, source URL and Edge')
}
const parsedSource = new URL(sourceUrl)
if (
  parsedSource.protocol !== 'https:' || parsedSource.username || parsedSource.password ||
  !(parsedSource.hostname === 'zhipin.com' || parsedSource.hostname.endsWith('.zhipin.com'))
) {
  throw new Error('Live handoff only accepts a public HTTPS BOSS job URL without credentials')
}

const context = await chromium.launchPersistentContext(profile, {
  channel: 'msedge',
  headless: false,
  args: [
    `--disable-extensions-except=${extensionPath}`,
    `--load-extension=${extensionPath}`,
    '--no-first-run',
    '--no-default-browser-check',
  ],
})
const writes = []
let report = { status: 'running', browser: 'msedge', site_url: sourceUrl }
try {
  context.on('request', request => {
    const url = new URL(request.url())
    if (
      ['127.0.0.1', 'localhost'].includes(url.hostname) &&
      url.pathname.startsWith('/library/') && !['GET', 'OPTIONS'].includes(request.method())
    ) writes.push(`${request.method()} ${url.pathname}`)
  })
  let source = await context.newPage()
  const navigation = await source.goto(sourceUrl, { waitUntil: 'domcontentloaded', timeout: 60_000 })
  const rawHtml = await navigation?.text().catch(() => '') || ''
  await source.waitForTimeout(5000)
  const actualJobPage = context.pages().find(page => {
    const url = new URL(page.url())
    return url.hostname.endsWith('.zhipin.com') && url.pathname.startsWith('/job_detail/')
  })
  if (actualJobPage) source = actualJobPage
  await source.bringToFront()
  const bodyText = await source.locator('body').innerText({ timeout: 15_000 }).catch(() => '')
  const finalUrl = new URL(source.url())
  const securityRedirect = /\/web\/passport\/.*\/security\.html/.test(navigation?.url() || '')
  report = {
    ...report,
    http_status: navigation?.status() ?? null,
    navigation_url: navigation ? `${new URL(navigation.url()).origin}${new URL(navigation.url()).pathname}` : null,
    raw_html_length: rawHtml.length,
    page_title: await source.title(),
    final_url: `${finalUrl.origin}${finalUrl.pathname}`,
    page_urls: context.pages().map(page => {
      const url = new URL(page.url())
      return `${url.origin}${url.pathname}`
    }),
    page_text_length: bodyText.length,
    platform_limit: securityRedirect || /安全验证|滑动验证|验证码|登录后查看|请先登录|扫码登录|访问受限|操作频繁|异常流量/.test(bodyText + rawHtml),
  }
  if (report.platform_limit) {
    const limitation = new Error('Public BOSS page requires security verification')
    limitation.name = 'PlatformLimit'
    throw limitation
  }
  const worker = context.serviceWorkers()[0] || await context.waitForEvent('serviceworker')
  const extensionId = new URL(worker.url()).host
  const cdp = await context.newCDPSession(source)
  const popupEvent = context.waitForEvent('page', page => page.url().includes('/popup.html'), { timeout: 20_000 })
  const actionError = await worker.evaluate(async () => {
    try {
      if (typeof chrome.action.openPopup !== 'function') return 'chrome.action.openPopup unavailable'
      await chrome.action.openPopup()
      return null
    } catch (cause) {
      return String(cause)
    }
  })
  report.edge_action_open_error = actionError
  let popup = await Promise.race([popupEvent, source.waitForTimeout(4000).then(() => null)])
  if (!popup) {
    await cdp.send('Target.createTarget', {
      url: `chrome-extension://${extensionId}/popup.html`, background: true,
    })
    popup = await popupEvent
  }
  await popup.waitForLoadState('domcontentloaded')
  await expect(popup.locator('#busy')).toBeHidden({ timeout: 20_000 })
  const tabId = await popup.evaluate(async () => {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
    return tab?.id ?? null
  })
  if (tabId === null) throw new Error('Source tab is unavailable')
  const extracted = await popup.evaluate(async id => {
    try {
      const results = await chrome.scripting.executeScript({
        target: { tabId: id },
        func: () => globalThis.__jobpilotScrape?.(null) ?? null,
      })
      return { draft: results[0]?.result ?? null }
    } catch (cause) {
      return { error: String(cause) }
    }
  }, tabId)
  const draft = extracted.draft
  report = {
    ...report,
    extraction: Boolean(draft?.text),
    title: draft?.title ?? null,
    company: draft?.company ?? null,
    city: draft?.city ?? null,
    text_length: draft?.text?.length ?? 0,
    source: draft?.source ?? null,
    multi: draft?.multi ?? null,
    extraction_error: extracted.error ?? null,
  }
  if (!draft?.text || draft.text.length < 120 || draft.multi) {
    report.status = report.platform_limit ? 'platform_limited' : 'extraction_failed'
    process.exitCode = report.platform_limit ? 2 : 1
  } else {
    await popup.locator('#workbench').fill(workbenchUrl)
    await popup.locator('#save-workbench').click()
    await popup.locator('#deliver').click()
    await expect(popup.locator('#status')).toContainText('工作台已收到预览', { timeout: 20_000 })
    const workbench = context.pages().find(page => page.url() === `${workbenchUrl}/`)
    if (!workbench) throw new Error('Workbench tab missing')
    await expect(workbench.getByText('收到岗位草稿', { exact: true })).toBeVisible()
    await workbench.getByRole('button', { name: '带入编辑器' }).click()
    await expect(workbench.getByPlaceholder('粘贴岗位描述（JD）')).toHaveValue(draft.text)
    if (writes.length) throw new Error(`Unexpected local write/model requests: ${writes.join(', ')}`)
    report = {
      ...report,
      status: 'passed',
      acknowledgement: true,
      user_accepted: true,
      imported_text_matches: true,
      write_requests: writes.length,
    }
  }
} catch (cause) {
  if (cause?.name === 'PlatformLimit') {
    report = { ...report, status: 'platform_limited', limitation: 'boss_security_redirect', extension_handoff: false }
    process.exitCode = 2
  } else {
    report = { ...report, status: 'error', error: String(cause).slice(0, 800) }
    process.exitCode = 1
  }
} finally {
  console.log(JSON.stringify(report))
  await context.close()
}
