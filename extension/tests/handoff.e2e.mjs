import { chromium, expect } from '../../frontend/node_modules/@playwright/test/index.mjs'

const workbenchUrl = process.env.JOBPILOT_TEST_URL
const extensionPath = process.env.JOBPILOT_EXTENSION_DIR
const profile = process.env.JOBPILOT_PROFILE_TEMP
if (!workbenchUrl || !extensionPath || !profile) throw new Error('Missing extension test environment')
const jdText = '负责 Python 接口开发。参与需求分析、接口设计、自动化测试与性能优化，编写了可复用的检索服务和相关文档。'.repeat(3)

const context = await chromium.launchPersistentContext(profile, {
  headless: false,
  args: [`--disable-extensions-except=${extensionPath}`, `--load-extension=${extensionPath}`, '--no-first-run'],
})
const writes = []
try {
  const source = await context.newPage()
  source.on('request', request => {
    if (request.method() === 'POST' && request.url().includes('/library/')) writes.push(request.url())
  })
  await source.route('**/synthetic-job', route => route.fulfill({
    contentType: 'text/html; charset=utf-8',
    body: `<!doctype html><html><head><title>合成岗位</title><script type="application/ld+json">${JSON.stringify({
      '@type': 'JobPosting', title: '合成后端实习',
      hiringOrganization: { name: '合成公司' },
      jobLocation: { address: { addressLocality: '上海' } },
      description: jdText,
    })}</script></head><body><h1>合成后端实习</h1></body></html>`,
  }))
  await source.goto(`${workbenchUrl}/synthetic-job`)
  const worker = context.serviceWorkers()[0] || await context.waitForEvent('serviceworker')
  const extensionId = new URL(worker.url()).host
  const cdp = await context.newCDPSession(source)
  await cdp.send('Target.createTarget', {
    url: `chrome-extension://${extensionId}/popup.html`, background: true,
  })
  const popup = await context.waitForEvent('page', page => page.url().includes('/popup.html'), { timeout: 20_000 })
  await popup.waitForLoadState('domcontentloaded')
  await expect(popup.locator('#meta-title')).toHaveText('合成后端实习')
  await popup.locator('#workbench').fill(workbenchUrl)
  await popup.locator('#save-workbench').click()
  await popup.locator('#deliver').click()
  await expect(popup.locator('#status')).toContainText('工作台已收到预览', { timeout: 20_000 })
  const workbench = context.pages().find(page => page.url() === `${workbenchUrl}/`)
  if (!workbench) throw new Error('Workbench tab missing')
  await expect(workbench.getByText('收到岗位草稿', { exact: true })).toBeVisible()
  await workbench.getByRole('button', { name: '带入编辑器' }).click()
  await expect(workbench.getByPlaceholder('粘贴岗位描述（JD）')).toHaveValue(jdText)
  if (writes.length) throw new Error(`Unexpected write/model requests: ${writes.join(', ')}`)
  console.log(JSON.stringify({ status: 'passed', extraction: true, acknowledgement: true, user_accepted: true, write_requests: 0 }))
} finally {
  await context.close()
}
