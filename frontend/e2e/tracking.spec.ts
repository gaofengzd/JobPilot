import { test, expect } from '@playwright/test'
import { libraryContracts } from './fixtures/library-contracts'

const cors = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': '*', 'Access-Control-Allow-Headers': '*' }

test('legacy board stage creates a visible unknown-date history record', async ({ page }) => {
  const job = libraryContracts.saved_run.jobs[0]
  const attempt = { ...libraryContracts.attempt, job_id: job.id }
  const legacyEvent = {
    id: '00000000-0000-4000-8000-000000000701', attempt_id: attempt.id,
    kind: 'legacy_snapshot', occurred_at: '2026-12-28T02:00:00Z', recorded_at: '2026-12-28T02:00:00Z',
    source: 'manual', effective_stage: 'applied', note: '{"actual_time_unknown":true}',
    idempotency_key: 'legacy:test', supersedes_id: null,
  }
  let record: Record<string, unknown> | null = null
  let reminders = [{
    id: '00000000-0000-4000-8000-000000000801', attempt_id: attempt.id,
    due_at: '2026-12-28T09:00:00+08:00', timezone: 'Asia/Shanghai', status: 'open',
    needs_reschedule: false, revision: 1,
  }]
  await page.route('**/library/**', async route => {
    const request = route.request()
    const method = request.method()
    const path = new URL(request.url()).pathname.replace('/library', '')
    if (method === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
    const send = (json: unknown) => route.fulfill({ json, headers: cors })
    if (path === '/jobs') return send([job])
    if (path === '/resumes/active') return send(null)
    if (path === '/resumes' || path === '/runs') return send([])
    if (path === '/profile') return send(libraryContracts.profile)
    if (path === '/applications' && method === 'GET') return send(record ? [record] : [])
    if (path === `/applications/${job.id}` && method === 'PUT') {
      const payload = request.postDataJSON()
      record = { ...payload, job_id: job.id, updated_at: '2026-12-28T02:00:00Z' }
      return send(record)
    }
    if (path === `/applications/${job.id}/timeline`) {
      return send({ job_id: job.id, attempts: record ? [attempt] : [], events: record ? [legacyEvent] : [], current_stage: record?.stage || 'ready' })
    }
    if (path === '/application-stats') {
      return send({ ...libraryContracts.stats, unknown_date: record ? 1 : 0 })
    }
    if (path === '/reminders' && method === 'GET') return send(reminders)
    if (path === `/reminders/${reminders[0].id}` && method === 'PATCH') {
      const payload = request.postDataJSON()
      reminders = [{ ...reminders[0], status: 'open', due_at: payload.due_at, needs_reschedule: false, revision: 2 }]
      return send(reminders[0])
    }
    if (['/facts', '/answers', '/materials', '/variants', '/kits', '/interview-sessions'].includes(path)) return send([])
    throw new Error(`Unmocked library request: ${method} ${path}`)
  })
  await page.goto('/')
  await page.getByRole('button', { name: '投递看板', exact: true }).click()
  await page.getByLabel('选择加入看板的岗位').selectOption(job.id)
  await page.getByRole('button', { name: '加入待投' }).click()
  await page.getByLabel('跟进备注').fill('保留备注')
  await page.getByLabel('投递进度').selectOption('applied')
  await page.getByRole('button', { name: '保存进度' }).click()
  const applied = page.locator('.application-grid > section').filter({ has: page.getByRole('heading', { name: '已投', exact: true }) })
  await expect(applied.getByText(job.title!, { exact: true })).toBeVisible()
  await applied.getByRole('button', { name: '查看时间线' }).click()
  await expect(page.getByText('历史记录', { exact: true })).toBeVisible()
  await expect(page.getByText('未知日期', { exact: true })).toBeVisible()
  const patch = page.waitForRequest(request => request.url().includes(`/library/reminders/${reminders[0].id}`) && request.method() === 'PATCH')
  page.once('dialog', dialog => dialog.accept('2026-12-30T09:00'))
  await page.getByRole('button', { name: '延后', exact: true }).click()
  expect((await patch).postDataJSON().due_at).toBeTruthy()
  await expect(page.getByText('提醒状态已更新', { exact: true })).toBeVisible()
})
