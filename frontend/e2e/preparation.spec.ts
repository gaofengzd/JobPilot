import { test, expect } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { libraryContracts } from './fixtures/library-contracts'

const fixture = JSON.parse(readFileSync(new URL('./fixtures/report.json', import.meta.url), 'utf-8'))
const cors = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': '*', 'Access-Control-Allow-Headers': '*' }

test('approved variant refreshes the material picker without reloading', async ({ page }) => {
  const run = structuredClone(libraryContracts.saved_run)
  run.report = fixture
  const baseVariant = structuredClone(libraryContracts.variant)
  let variants: Array<Record<string, unknown>> = []
  let notes: Array<Record<string, unknown>> = []
  await page.route('**/library/**', async route => {
    const request = route.request()
    const method = request.method()
    const path = new URL(request.url()).pathname.replace('/library', '')
    if (method === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
    const send = (json: unknown) => route.fulfill({ json, headers: cors })
    if (path === '/resumes/active') return send(libraryContracts.saved_run.jobs.length ? {
      id: run.resume_id, name: run.resume_name, created_at: run.created_at, has_original_file: false,
    } : null)
    if (path === '/resumes') return send([{ id: run.resume_id, name: run.resume_name, created_at: run.created_at }])
    if (path === '/jobs') return send(run.jobs)
    if (path === '/runs' && method === 'GET') return send([run])
    if (path === `/runs/${run.id}` && method === 'GET') return send(run)
    if (path === '/profile') return send(libraryContracts.profile)
    if (['/facts', '/answers', '/materials', '/kits', '/interview-sessions'].includes(path)) return send([])
    if (path === '/variants' && method === 'GET') {
      return send(variants.map(({ document, changes, fact_refs, template_id, ...summary }) => summary))
    }
    if (path === `/runs/${run.id}/variants/0` && method === 'POST') {
      const created = { ...baseVariant, state: 'draft', revision: 1, finalized_at: null }
      variants = [created]
      return send(created)
    }
    if (path === `/variants/${baseVariant.id}/approve` && method === 'POST') {
      const approved = { ...variants[0], state: 'approved', finalized_at: '2026-12-28T02:00:00Z' }
      variants = [approved]
      return send(approved)
    }
    if (path === `/variants/${baseVariant.id}/ats-review` && method === 'GET') {
      return send({ variant_id: baseVariant.id, variant_revision: 1, job_id: baseVariant.job_id,
        job_title: 'Job 0', version: 'synthetic', checks: [], comparison: [] })
    }
    if (path === `/variants/${baseVariant.id}` && method === 'GET') return send(variants[0])
    if (/^\/jobs\/[^/]+\/company-notes$/.test(path)) {
      if (method === 'POST') {
        const payload = request.postDataJSON()
        const note = { ...payload, id: '00000000-0000-4000-8000-000000000901',
          job_id: run.jobs[0].id, revision: 1, created_at: run.created_at }
        notes = [note]
        return send(note)
      }
      return send(notes)
    }
    if (path === '/skills/explain') {
      const items = request.postDataJSON().items as Array<{ skill: string }>
      return send({ definitions: items.map(() => null) })
    }
    throw new Error(`Unmocked library request: ${method} ${path}`)
  })
  await page.goto('/')
  await page.getByRole('button', { name: '对比历史', exact: true }).click()
  await page.getByRole('button', { name: '查看历史报告' }).click()
  await page.getByRole('article').filter({ has: page.getByRole('heading', { name: 'Job 0', exact: true }) })
    .getByRole('button', { name: '查看详情' }).click()
  await page.getByRole('button', { name: '简历与材料', exact: true }).click()
  const picker = page.getByLabel('简历版本（可选）')
  await expect(picker.locator('option')).toHaveCount(1)
  await page.getByRole('button', { name: '生成岗位版简历' }).click()
  await page.getByRole('button', { name: '定稿', exact: true }).click()
  await expect(picker.locator('option')).toHaveCount(2)
  await expect(picker.locator('option').nth(1)).toContainText(run.resume_name)
  await expect(picker.locator('option').nth(1)).toContainText('rev 1')
  await picker.selectOption(baseVariant.id)
  await expect(picker).toHaveValue(baseVariant.id)
  await page.getByRole('button', { name: '面试', exact: true }).click()
  await page.getByText('新增资料', { exact: true }).click()
  await page.getByLabel('标题', { exact: true }).fill('合成公司资料')
  await page.getByLabel('查阅日期', { exact: true }).fill('2026-12-28')
  await page.getByLabel('内容', { exact: true }).fill('公开展示用的合成资料')
  await page.getByRole('button', { name: '保存资料' }).click()
  await expect(page.getByText('合成公司资料', { exact: true })).toBeVisible()
  await expect(page.getByText('资料已保存', { exact: true })).toBeVisible()
  await expect(page.getByText('还没有公司资料。', { exact: true })).toHaveCount(0)
})
