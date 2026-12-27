import { readFileSync } from 'node:fs'
import { test as base, expect } from '@playwright/test'

const test = base.extend<{ useSavedResume: (pdf?: boolean) => Promise<void> }>({
 useSavedResume: async ({ page }, use) => {
  let id: string | undefined
  try {
   await use(async (pdf = false) => {
    const response = pdf
     ? await page.request.post('/library/resumes/file', { multipart: { file: {
       name: 'candidate_agent.pdf', mimeType: 'application/pdf',
       buffer: readFileSync('../data/sample_resumes/candidate_agent.pdf'),
      } } })
     : await page.request.post('/library/resumes', { data: {
       name: 'Synthetic browser acceptance',
       text: 'Skills: Python, FastAPI\nProject: Search API\nBuilt a Search API using Python and FastAPI.',
      } })
    expect(response.status()).toBe(201)
    const resume = await response.json()
    id = resume.id
    // Select the synthetic fixture in this browser only. Never replace the user's current version.
    await page.route('**/library/resumes/active', route => route.fulfill({ json: resume }))
   })
  } finally {
   if (id) expect((await page.request.delete('/library/resumes/' + id)).status()).toBe(204)
  }
 },
})

test('real GLM + BGE through production webpage', async ({ page, useSavedResume }) => {
 await useSavedResume()
 const errors: string[] = []
 page.on('pageerror', e => errors.push(e.message))
 await page.goto('/')
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 await page.getByRole('button', { name: '载入岗位示例' }).click()
 await page.getByRole('button', { name: '开始分析' }).click()
 await expect(page.getByText('全部成功', { exact: true })).toBeVisible({ timeout: 300000 })
 await expect(page.getByRole('button', { name: '查看详情', exact: true })).toHaveCount(2)
 await page.getByRole('button', { name: '查看详情', exact: true }).first().click()
 await expect(page.getByRole('heading', { name: /^能力差距/ })).toBeVisible()
 await expect(page.getByRole('status').filter({ hasText: '正在生成技能解释' })).toHaveCount(0, { timeout: 180000 })
 await expect(page.getByRole('heading', { name: '学习计划', exact: true })).toHaveCount(0)
 await page.screenshot({ path: '../log/workbench-demo.png', fullPage: true })
 const downloadEvent = page.waitForEvent('download')
 await page.getByRole('button', { name: '下载 JSON' }).click()
 const exported = await downloadEvent
 expect(exported.suggestedFilename()).toMatch(/jobpilot-.*json/)
 const saved = JSON.parse(readFileSync(await exported.path(), 'utf-8')).report
 for (const item of saved.resume_suggestions) {
   expect(item.suggested_text).not.toMatch(/Pydantic|RESTful/i)
 }
 expect(saved).not.toHaveProperty('detail_token')
 await page.getByRole('button', { name: '查看详情', exact: true }).nth(1).click()
 await expect(page.getByRole('heading', { name: /^能力差距/ })).toBeVisible()
 await expect(page.getByRole('status').filter({ hasText: '正在生成技能解释' })).toHaveCount(0, { timeout: 180000 })
 await expect(page.getByRole('heading', { name: '学习计划', exact: true })).toHaveCount(0)
 expect(errors).toEqual([])
 await expect(page.getByRole('alert')).toHaveCount(0)
})


test('real saved PDF through production page', async ({ page, useSavedResume }) => {
 await useSavedResume(true)
 await page.goto('/')
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 await page.getByRole('button', { name: '载入岗位示例' }).click()
 await page.getByRole('button', { name: '删除', exact: true }).nth(1).click()
 await page.getByRole('checkbox', { name: '生成简历建议' }).uncheck()
 const requestEvent = page.waitForResponse(r => r.url().endsWith('/library/runs/instant') && r.request().method() === 'POST')
 await page.getByRole('button', { name: '开始分析' }).click()
 const response = await requestEvent
 expect(response.status()).toBe(200)
 expect(response.headers()['content-type']).toContain('text/event-stream')
 await expect(page.getByText('全部成功', { exact: true })).toBeVisible({ timeout: 300000 })
 const download = page.waitForEvent('download')
 await page.getByRole('button', { name: '下载 JSON' }).click()
 const result = JSON.parse(readFileSync(await (await download).path(), 'utf-8')).report
 expect(result.status).toBe('success')
 expect(result.resume_suggestions).toEqual([])
 expect(result.candidate_profile.evidence.some((e: { locator: string }) => e.locator.startsWith('page:'))).toBe(true)
 await expect(page.getByText('全部成功', { exact: true })).toBeVisible()
})
