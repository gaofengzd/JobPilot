import { test, expect } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { libraryContracts } from './fixtures/library-contracts'
const fixture = JSON.parse(readFileSync(new URL('./fixtures/report.json', import.meta.url), 'utf-8'))


const sharedResume = { id: '00000000-0000-4000-8000-000000000001', name: 'Current resume', created_at: '2026-12-02T00:00:00Z', has_original_file: false }
const sharedProfile = {
 revision: 0,
 preferences: { city: null, days_per_week: null, months: null, available_from: null },
 contact: { phone: null, email: null, wechat: null, city: null },
 target_roles: [], updated_at: null,
}
const sharedJobs = [
 { id: '00000000-0000-4000-8000-000000000101', text: 'Backend intern\n本科/硕士在读\nPython', source: 'https://example.com/jobs/backend', title: 'Job 0', company: 'Example A', city: '上海', interest: 'pending', note: '', card_label: 'Backend intern', created_at: sharedResume.created_at, updated_at: sharedResume.created_at },
 { id: '00000000-0000-4000-8000-000000000102', text: '仅有标题的岗位', source: null, title: '仅有标题的岗位', company: 'Example B', city: null, interest: 'pending', note: '', card_label: '仅有标题的岗位', created_at: sharedResume.created_at, updated_at: sharedResume.created_at },
]
const cors = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': '*', 'Access-Control-Allow-Headers': '*' }
const skillDefinitions: Record<string, string> = {
 Docker: 'Docker 是用于打包和运行容器的工具。',
 LangGraph: 'LangGraph 是用于构建有状态多步骤流程的编排库。',
}

async function mockSharedLibrary(
 page: import('@playwright/test').Page,
 initial: typeof sharedResume | null = sharedResume,
 options: { jobs?: typeof sharedJobs } = {},
) {
 let current = initial
 await page.route('**/library/**', async route => {
  const req = route.request()
  const path = new URL(req.url()).pathname.replace('/library', '')
  const method = req.method()
  if (method === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
  if ((path === '/resumes' || path === '/resumes/file') && method === 'POST') {
   current = { ...sharedResume, id: '00000000-0000-4000-8000-000000000002', name: 'Updated resume', has_original_file: path.endsWith('/file') }
   return route.fulfill({ json: current, headers: cors })
  }
  if (path === '/resumes/active') return route.fulfill({ json: current, headers: cors })
  if (method === 'GET' && /^\/jobs\/[^/]+\/company-notes$/.test(path)) {
   return route.fulfill({ json: [], headers: cors })
  }
  const responses: Record<string, () => unknown> = {
   '/resumes': () => current ? [current] : [],
   '/jobs': () => options.jobs || [],
   '/runs': () => [],
   '/profile': () => sharedProfile,
   '/facts': () => [],
   '/answers': () => [],
   '/materials': () => [],
   '/interview-sessions': () => [],
   '/kits': () => [],
   '/variants': () => [],
  }
  if (method === 'GET' && responses[path]) {
   return route.fulfill({ json: responses[path](), headers: cors })
  }
  throw new Error(`Unmocked library request: ${method} ${path}`)
 })
}

async function mockApi(page: import('@playwright/test').Page) {
 await page.route('**/library/runs/instant', async route => {
  if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
  return route.fulfill({ json: fixture, headers: cors })
 })
 await mockSkillExplanations(page)
}

async function mockSkillExplanations(page: import('@playwright/test').Page, failFirst = false) {
 let attempts = 0
 await page.route('**/library/skills/explain', async route => {
  if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
  attempts++
  if (failFirst && attempts === 1) return route.fulfill({ status: 503, json: { detail: 'unavailable' }, headers: cors })
  const items: Array<{ skill: string }> = route.request().postDataJSON().items
  return route.fulfill({ headers: cors, json: {
   definitions: items.map(item => skillDefinitions[item.skill] ?? null),
  } })
 })
}
test('Pydantic library fixtures retain typed snapshots, defaults and aliases', () => {
 expect(libraryContracts.profile.preferences.city).toBeNull()
 expect(libraryContracts.saved_run.jobs).toHaveLength(2)
 expect(libraryContracts.variant.revision).toBe(1)
 expect(libraryContracts.application_kit.items[0].status).toBe('ready')
 expect(libraryContracts.attempt.applied_at).toBeNull()
 expect(libraryContracts.timeline.current_stage).toBe('ready')
 expect(libraryContracts.session.plan.questions).toEqual([])
 expect(libraryContracts.stats.from_).toContain('+08:00')
})

test('example input, report, detail, download and immutable resume snapshot', async ({ page }) => {
 await mockSharedLibrary(page)
 await mockApi(page)
 await page.goto('/')
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 await page.getByRole('button', { name: '载入岗位示例' }).click()
 await page.getByRole('button', { name: '开始分析' }).click()
 await expect(page.getByText('全部成功', { exact: true })).toBeVisible()
 const downloadEvent = page.waitForEvent('download')
 await page.getByRole('button', { name: '下载 JSON' }).click()
 expect((await downloadEvent).suggestedFilename()).toMatch(/jobpilot-.*json/)
 await page.getByRole('button', { name: '替换简历' }).click()
 await page.getByRole('textbox', { name: '版本名称' }).fill('Updated resume')
 await page.getByRole('textbox', { name: '简历文字' }).fill('CHANGED RESUME')
 await page.getByRole('button', { name: '保存并设为当前简历' }).click()
 await expect(page.getByText('Updated resume', { exact: true })).toBeVisible()
 const explainEvent = page.waitForRequest(r => r.url().endsWith('/library/skills/explain') && r.method() === 'POST')
 await page.getByRole('button', { name: '查看详情', exact: true }).nth(1).click()
 await expect(page.getByRole('heading', { name: '能力差距（1 项）', exact: true })).toBeVisible()
 await page.getByRole('button', { name: '解释缺失技能' }).click()
 const payload = (await explainEvent).postDataJSON()
 expect(payload.items).toEqual([{ skill: 'LangGraph', jd_context: 'Required skills: Python, LangGraph' }])
 await expect(page.getByText(skillDefinitions.LangGraph)).toBeVisible()
 await expect(page.getByRole('heading', { name: '学习计划', exact: true })).toHaveCount(0)
 await expect(page.getByText(/知识库素材不足|学习任务/)).toHaveCount(0)
 const adviceEvent = page.waitForRequest(r => r.url().endsWith('/library/runs/instant') && r.method() === 'POST' && r.postDataJSON().jobs.length === 1)
 await page.getByRole('button', { name: '生成简历建议', exact: true }).click()
 const advice = (await adviceEvent).postDataJSON()
 expect(advice.resume_id).toBe(sharedResume.id)
 expect(advice.jobs).toHaveLength(1)
 expect(advice).not.toHaveProperty('resume_text')
 await expect(page.getByRole('heading', { name: '简历建议', exact: true })).toBeVisible()
})

test('skill explanations appear once under gaps, survive a failed request, and hide legacy learning plans', async ({ page }) => {
 const legacy = structuredClone(fixture)
 legacy.warnings = ['Docker: 知识库素材不足，该技能差距保留，未生成缺乏依据的学习任务。', '岗位 1 的优缺点提取失败，已省略：Synthetic failure.']
 await mockSharedLibrary(page)
 await page.route('**/library/runs/instant', async route => {
  if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
  return route.fulfill({ json: legacy, headers: cors })
 })
 await mockSkillExplanations(page, true)
 await page.goto('/')
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 await page.getByRole('button', { name: '载入岗位示例' }).click()
 await page.getByRole('button', { name: '开始分析' }).click()
 await expect(page.getByText('全部成功', { exact: true })).toBeVisible()
 await expect(page.getByText('岗位 1 的优缺点提取失败，已省略：Synthetic failure.')).toBeVisible()
 await expect(page.getByText(/知识库素材不足/)).toHaveCount(0)
 await expect(page.getByText('能力差距 1 项', { exact: true })).toHaveCount(2)
 await expect(page.getByText(skillDefinitions.Docker)).toHaveCount(0)
 await page.getByRole('button', { name: '查看详情', exact: true }).first().click()
 await expect(page.getByRole('heading', { name: '能力差距（1 项）', exact: true })).toBeVisible()
 await page.getByRole('button', { name: '解释缺失技能' }).click()
 await expect(page.getByText('技能解释暂不可用，仍可查看差距和 JD 依据。')).toBeVisible()
 await expect(page.getByText('简历中未提及该岗位必需技能。')).toBeVisible()
 await expect(page.getByRole('heading', { name: '简历建议' })).toBeVisible()
 await page.getByRole('button', { name: '重试技能解释' }).click()
 await expect(page.getByText(skillDefinitions.Docker)).toHaveCount(1)
 await expect(page.getByText('掌握岗位要求的 Docker 基础知识')).toHaveCount(0)
 await expect(page.getByRole('heading', { name: '学习计划', exact: true })).toHaveCount(0)
 await expect(page.getByRole('button', { name: '为该岗位生成学习计划' })).toHaveCount(0)
 await expect(page.getByRole('checkbox', { name: '生成学习与简历建议' })).toHaveCount(0)
})

test('uploaded PDF is previewed in a dialog and reused by instant analysis', async ({ page }) => {
 await mockSharedLibrary(page, null)
 await mockApi(page)
 const original = readFileSync(new URL('../../data/sample_resumes/candidate_agent.pdf', import.meta.url))
 await page.route('**/library/resumes/00000000-0000-4000-8000-000000000002/preview', route =>
  route.fulfill({ headers: cors, contentType: 'application/pdf', body: original }))
 await page.goto('/')
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 await page.getByLabel('或上传简历').setInputFiles({ name: 'resume.pdf', mimeType: 'application/pdf', buffer: original })
 const upload = page.waitForRequest(r => r.url().includes('/library/resumes/file?activate=true') && r.method() === 'POST')
 await page.getByRole('button', { name: '保存并设为当前简历' }).click()
 expect((await upload).headers()['content-type']).toContain('multipart/form-data')
 await expect(page.getByText('Updated resume', { exact: true })).toBeVisible()
 await page.getByRole('button', { name: '预览简历' }).click()
 const dialog = page.getByRole('dialog', { name: '简历原文件预览' })
 await expect(dialog.getByTitle('简历 PDF 原文件')).toHaveAttribute('src', /^blob:/)
 await dialog.getByRole('button', { name: '关闭预览' }).click()
 await expect(dialog).toHaveCount(0)
 await page.getByRole('button', { name: '载入岗位示例' }).click()
 const run = page.waitForRequest(r => r.url().endsWith('/library/runs/instant') && r.method() === 'POST')
 await page.getByRole('button', { name: '开始分析' }).click()
 expect((await run).postDataJSON().resume_id).toBe('00000000-0000-4000-8000-000000000002')
 await expect(page.getByText('全部成功', { exact: true })).toBeVisible()
 await page.getByRole('button', { name: '我的岗位', exact: true }).click()
 await expect(page.getByRole('heading', { name: '当前简历' })).toHaveCount(0)
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 await expect(page.getByText('Updated resume', { exact: true })).toBeVisible()
 await expect(page.getByLabel('或上传简历')).toHaveCount(0)
})
test('API failures show safe message and request ID', async ({ page }) => {
 await mockSharedLibrary(page)
 await page.route('**/library/runs/instant', async route => {
  if (route.request().method() === 'OPTIONS') { await route.fulfill({ status: 204, headers: { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*' } }); return }
  await route.fulfill({ status: 502, json: { detail: { message: 'Model unavailable' } }, headers: { 'Access-Control-Allow-Origin': '*', 'Access-Control-Expose-Headers': 'X-Request-ID', 'X-Request-ID': 'test-request' } })
 })
 await page.goto('/')
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 await page.getByRole('button', { name: '载入岗位示例' }).click()
 await page.getByRole('button', { name: '开始分析' }).click()
 await expect(page.getByRole('alert')).toContainText('test-request')
})

test('partial report keeps valid jobs and shows failed posting', async ({ page }) => {
 const partial = structuredClone(fixture)
 partial.status = 'partial'
 partial.job_profiles = partial.job_profiles.slice(0, 1)
 partial.match_results = partial.match_results.slice(0, 1)
 partial.job_errors = { '1': 'Synthetic JD failure' }
 partial.batch_statistics.valid_jobs = 1
 partial.batch_statistics.failed_jobs = 1
 await mockSharedLibrary(page)
 await page.route('**/library/runs/instant', async route => {
  if (route.request().method() === 'OPTIONS') { await route.fulfill({ status: 204, headers: { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*' } }); return }
  await route.fulfill({ json: partial, headers: { 'Access-Control-Allow-Origin': '*' } })
 })
 await page.goto('/')
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 await page.getByRole('button', { name: '载入岗位示例' }).click()
 await page.getByRole('button', { name: '开始分析' }).click()
 await expect(page.getByText('部分成功', { exact: true })).toBeVisible()
 await expect(page.getByText('解析失败：Synthetic JD failure')).toBeVisible()
 await expect(page.getByRole('button', { name: '查看详情', exact: true })).toHaveCount(1)
})


test('library import, original report, preparation, and application columns', async ({ page }) => {
 const jobs: Array<Record<string, unknown>> = []
 const resume = { id: 'resume-a', name: 'Saved English resume', created_at: '2026-12-02T00:00:00Z' }
 const run = { id: 'run-a', resume_id: 'resume-a', resume_name: resume.name,
  created_at: resume.created_at, job_count: 2, status: 'success', report: fixture,
  jobs, detail_reports: {}, conditions: { 0: [{ key: 'city', status: 'unknown', detail: '请确认工作城市', evidence: { source_id: 'job:0', locator: 'line:1', quote: '工作地点：上海优先' }, additional_evidence: [{ source_id: 'job:0', locator: 'line:1', quote: '可远程' }] }] } }
 const tracked: Array<Record<string, unknown>> = []
 let hasRun = false
 await page.route('**/library/**', async route => {
  const request = route.request()
  const path = new URL(request.url()).pathname.replace('/library', '')
  const method = request.method()
  const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': '*', 'Access-Control-Allow-Headers': '*' }
  const send = (json: unknown) => route.fulfill({ headers, json })
  if (method === 'OPTIONS') return route.fulfill({ status: 204, headers })
  if (path === '/jobs' && method === 'POST') {
   const draft = request.postDataJSON()
   const job = { ...draft, id: 'job-' + (jobs.length + 1), interest: 'pending', note: '',
    created_at: resume.created_at, updated_at: resume.created_at }
   jobs.push(job)
   return send(job)
  }
  if (path === '/jobs') return send(jobs)
  if (path === '/resumes/active') return send(resume)
  if (path === '/runs/instant') {
   expect(request.postDataJSON().resume_id).toBe(resume.id)
   return send(fixture)
  }
  if (path === '/resumes') return send([resume])
  if (path === '/runs' && method === 'POST') { hasRun = true; return send(run) }
  if (path === '/runs') return send(hasRun ? [run] : [])
  if (path.includes('/interview/')) return send({ job_title: 'Backend', questions: [
   { question: '如何使用 Python？', outline: ['说明你负责的工作'], resume_evidence: [], jd_evidence: [], needs_personal_example: true },
  ] })
  if (path.includes('/prepare/')) return send({ job_title: 'Backend', source: null, resume_evidence: [], priority_gaps: [], questions: ['确认出勤'], intro: '您好，我想申请后端岗位。' })
  if (path === '/runs/run-a') return send(run)
  if (path === '/applications') return send(tracked)
  if (path.startsWith('/applications/') && method === 'PUT') {
   const record = { ...request.postDataJSON(), job_id: path.split('/').pop(), updated_at: resume.created_at }
   const i = tracked.findIndex(item => item.job_id === record.job_id)
   if (i === -1) tracked.push(record)
   else tracked[i] = record
   return send(record)
  }
  await route.fulfill({ headers, status: 404 })
 })
 await page.goto('/')
 await expect(page.getByRole('heading', { name: '当前简历' })).toHaveCount(0)
 await expect(page.getByRole('button', { name: '截图识别' })).toHaveCount(0)
 await page.getByRole('button', { name: '去即时分析导入岗位' }).click()
 await expect(page.getByText(resume.name, { exact: true })).toBeVisible()
 const text = page.getByPlaceholder('粘贴岗位描述（JD）')
 await text.fill('Backend intern\nPython')
 await page.getByRole('button', { name: '开始分析' }).click()
 await expect(page.getByRole('heading', { name: '岗位清单' })).toBeVisible()
 expect(jobs).toHaveLength(0)
 expect(hasRun).toBe(false)
 await page.getByRole('button', { name: '保存到岗位库' }).click()
 await expect(page.getByText('岗位已保存到「我的岗位」')).toBeVisible()
 await text.fill('QA intern\nTesting')
 await page.getByRole('button', { name: '保存到岗位库' }).click()
 const comparison = page.getByRole('region', { name: '多岗位对比' })
 const backendJob = comparison.getByRole('checkbox', { name: 'Backend intern' })
 const qaJob = comparison.getByRole('checkbox', { name: 'QA intern' })
 await backendJob.check()
 await qaJob.check()
 await expect(comparison.getByRole('button', { name: '比较选中的 2 个岗位' })).toBeEnabled()
 await backendJob.uncheck()
 await expect(comparison.getByRole('button', { name: '比较选中的 1 个岗位' })).toBeDisabled()
 await page.getByRole('button', { name: '我的岗位', exact: true }).click()
 const descriptions = page.getByRole('textbox', { name: '职位描述', exact: true })
 await expect(descriptions).toHaveCount(2)
 const names = await descriptions.evaluateAll(items => items.map(item => (item as HTMLTextAreaElement).value).sort())
 expect(names).toEqual(['Backend intern', 'QA intern'])
 await expect(page.getByRole('button', { name: '分析此岗位' })).toHaveCount(2)
 await page.getByRole('textbox', { name: '搜索岗位' }).fill('QA intern')
 await expect(descriptions).toHaveCount(1)
 await expect(descriptions.first()).toHaveValue('QA intern')
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 await backendJob.check()
 await page.getByRole('button', { name: '比较选中的 2 个岗位' }).click()
 await expect(page.getByRole('button', { name: '查看历史报告' })).toBeVisible()
 await page.getByRole('button', { name: '查看详情', exact: true }).first().click()
 await expect(page.getByText('可远程（JD · line:1）')).toBeVisible()
 await page.getByRole('button', { name: '简历与材料', exact: true }).click()
 await page.getByRole('button', { name: '生成投递准备清单' }).click()
 await expect(page.getByText('确认出勤', { exact: true })).toBeVisible()
 await page.getByRole('button', { name: '面试', exact: true }).click()
 await page.getByRole('button', { name: '生成面试准备卡' }).click()
 await expect(page.getByText('如何使用 Python？')).toBeVisible()
 await page.getByRole('button', { name: '投递看板', exact: true }).click()
 await page.getByLabel('选择加入看板的岗位').selectOption('job-1')
 await page.getByRole('button', { name: '加入待投' }).click()
 await page.getByLabel('投递进度').selectOption('interview')
 await page.getByLabel('跟进备注').fill('准备接口测试案例')
 await page.getByRole('button', { name: '保存进度' }).click()
 const column = page.locator('.application-grid > section').filter({ has: page.getByRole('heading', { name: '面试', exact: true }) })
 await expect(column.getByText('Backend intern', { exact: true })).toBeVisible()
 await page.reload()
 await page.getByRole('button', { name: '投递看板', exact: true }).click()
 await expect(page.getByLabel('跟进备注')).toHaveValue('准备接口测试案例')
})


test('matching failure stays on its card and can be retried from history', async ({ page }) => {
 const partial = structuredClone(fixture)
 partial.status = 'partial'
 const failedIndex = partial.job_profiles[1].job_index
 partial.match_errors = { [failedIndex]: 'Synthetic match failure' }
 partial.match_results = partial.match_results.slice(0, 1)
 const base = { resume_id: 'resume-a', resume_name: 'Saved', created_at: '2026-12-02T00:00:00Z',
  jobs: [], conditions: {}, detail_reports: {} }
 const run = { ...base, id: 'run-partial', job_count: 2, status: 'partial', report: partial }
 const retried = { ...base, id: 'run-retry', job_count: 1, status: 'success',
  report: { ...fixture, job_profiles: fixture.job_profiles.slice(0, 1), match_results: fixture.match_results.slice(0, 1) } }
 let didRetry = false
 await page.route('**/library/**', async route => {
  const request = route.request()
  const path = new URL(request.url()).pathname
  const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': '*', 'Access-Control-Allow-Headers': '*' }
  if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers })
  const send = (value: unknown) => route.fulfill({ headers, json: value })
  if (path === '/library/resumes/active') return send(null)
  if (path === '/library/runs') return send(didRetry ? [retried, run] : [run])
  if (path.endsWith('/retry/' + failedIndex) && request.method() === 'POST') {
   didRetry = true
   return send(retried)
  }
  if (path === '/library/runs/run-partial') return send(run)
  return send([])
 })
 await page.goto('/')
 await page.getByRole('button', { name: '对比历史', exact: true }).click()
 await page.getByRole('button', { name: '查看历史报告' }).click()
 await expect(page.getByText('匹配失败：Synthetic match failure')).toBeVisible()
 await expect(page.getByRole('button', { name: '查看详情', exact: true })).toHaveCount(1)
 await page.getByRole('button', { name: '单独重试', exact: true }).click()
 await expect(page.getByRole('button', { name: '查看历史报告' })).toHaveCount(2)
 await expect(page.getByText('匹配失败：Synthetic match failure')).toHaveCount(0)
})


test('archived cards are managed in the library and analyzed in instant analysis', async ({ page }) => {
 let job = { id: 'archived-job',
  text: ['职位描述', 'Backend intern', 'A'.repeat(180), ...Array(42).fill('负责接口开发与测试。'), '岗位原文末行'].join('\n'),
  source: 'https://example.com/jobs/backend', title: 'Backend intern', company: 'Example', city: 'Shanghai',
  interest: 'archived', note: 'old note', card_label: 'Backend intern', created_at: sharedResume.created_at, updated_at: sharedResume.created_at }
 let analyzed = 0
 await page.route('**/library/**', async route => {
  const req = route.request()
  const path = new URL(req.url()).pathname.replace('/library', '')
  const method = req.method()
  if (method === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
  const send = (value: unknown) => route.fulfill({ json: value, headers: cors })
  if (path === '/jobs/archived-job/label' && method === 'PATCH') {
   job = { ...job, card_label: req.postDataJSON().label }
   return send(job)
  }
  if (path === '/resumes/active') return send(sharedResume)
  if (path === '/resumes') return send([sharedResume])
  if (path === '/jobs') return send([job])
  if (path === '/runs' && method === 'POST') {
   expect(req.postDataJSON()).toMatchObject({ job_ids: [job.id], resume_id: sharedResume.id })
   analyzed++
   return send({ id: 'analysis-' + analyzed, resume_name: sharedResume.name, created_at: sharedResume.created_at,
     job_count: 1, status: 'success', jobs: [job], conditions: {}, detail_reports: {}, report: fixture })
  }
  return send([])
 })
 await page.goto('/')
 await page.getByLabel('筛选意向').selectOption('archived')
 const mark = page.getByRole('textbox', { name: '职位描述', exact: true })
 await expect(mark).toHaveValue('Backend intern')
 await expect(mark).toHaveAccessibleDescription('仅用于区分岗位。分析读取岗位原文。')
 expect(await mark.getAttribute('maxlength')).toBeNull()
 const card = page.getByRole('article').filter({ has: mark })
 const rows = await card.locator(':scope > *').evaluateAll(items =>
  items.slice(0, 4).map(item => item.firstChild?.textContent?.trim().split(/\s/)[0]))
 expect(rows).toEqual(['入库时间', '职位描述', '意向', '岗位原文'])
 const originalButton = card.getByRole('button', { name: '岗位原文', exact: true })
 const originalDialog = page.getByRole('dialog', { name: '岗位原文' })
 const originalBody = originalDialog.getByRole('region', { name: '岗位原文正文' })
 const closeOriginal = originalDialog.getByRole('button', { name: '关闭', exact: true })
 await originalButton.click()
 await expect(originalDialog).toBeVisible()
 await expect(originalDialog.locator('pre')).toHaveJSProperty('textContent', job.text)
 await expect(originalDialog.getByText('Example · Shanghai')).toBeVisible()
 await expect(originalDialog.getByRole('link', { name: '原岗位链接' })).toHaveAttribute('href', job.source)
 const cardBounds = await card.boundingBox()
 const dialogBounds = await originalDialog.boundingBox()
 expect(dialogBounds!.width).toBeGreaterThan(cardBounds!.width)
 await originalBody.focus()
 await originalBody.press('End')
 await expect.poll(() => originalBody.evaluate(body => body.scrollTop)).toBeGreaterThan(0)
 await expect(closeOriginal).toBeInViewport()
 await closeOriginal.click()
 await expect(originalDialog).toHaveCount(0)
 await expect(originalButton).toBeFocused()
 await page.setViewportSize({ width: 390, height: 680 })
 await originalButton.click()
 await expect(originalDialog).toBeVisible()
 expect(await originalBody.evaluate(body => body.scrollWidth <= body.clientWidth)).toBe(true)
 await expect(closeOriginal).toBeInViewport()
 await page.keyboard.press('Escape')
 await expect(originalDialog).toHaveCount(0)
 await expect(originalButton).toBeFocused()
 await page.setViewportSize({ width: 1280, height: 720 })
 await expect(page.getByRole('textbox', { name: '岗位标记' })).toHaveCount(0)
 const description = '后端归档实习\n' + '可补充完整的实习信息。'.repeat(8)
 await mark.fill(description)
 await mark.press('Control+Enter')
 await expect(page.getByText('职位描述已保存')).toBeVisible()
 await page.reload()
 await page.getByLabel('筛选意向').selectOption('archived')
 await expect(mark).toHaveValue(description)
 await expect(page.getByRole('button', { name: '分析此岗位' })).toHaveCount(1)
 await page.getByRole('button', { name: '分析此岗位', exact: true }).click()
 await expect.poll(() => analyzed).toBe(1)
})


test('saved comparison shows education evidence and keeps a title-only job out of the ranking', async ({ page }) => {
 const jdQuote = '本科/硕士在读'
 const degreeQuote = '硕士研究生 2025.09—至今'
 const report = { ...fixture,
  job_profiles: [
   { ...fixture.job_profiles[0], education_requirement: jdQuote },
   { ...fixture.job_profiles[1], title: '仅有标题的岗位', required_skills: [] },
  ],
  match_results: [
   fixture.match_results[0],
   { ...fixture.match_results[1], score: null, required_skill_coverage: 0, matched_required_skills: [], missing_required_skills: [] },
  ],
 }
 const run = { id: '00000000-0000-4000-8000-000000000201', resume_id: sharedResume.id, created_at: sharedResume.created_at, resume_name: sharedResume.name,
  job_count: 2, status: 'success', report, conditions: { 0: [{
   key: 'education', status: 'fit', detail: '简历学历符合 JD（硕士研究生）',
   evidence: { source_id: 'job:0', quote: jdQuote, locator: 'line:4' },
   additional_evidence: [{ source_id: 'resume:text', quote: degreeQuote, locator: 'line:2' }],
  }] }, jobs: sharedJobs, detail_reports: {} }
 await mockSharedLibrary(page)
 await mockSkillExplanations(page)
 await page.route('**/library/runs**', route =>
  route.fulfill({ headers: cors, json: route.request().url().endsWith(`/${run.id}`) ? run : [run] }))
 await page.goto('/')
 await page.getByRole('button', { name: '对比历史', exact: true }).click()
 await page.getByRole('button', { name: '查看历史报告' }).click()
 const unscored = page.getByRole('article').filter({ hasText: '仅有标题的岗位' })
 await expect(unscored.getByText('信息不足', { exact: true })).toBeVisible()
 await expect(unscored.getByText('请补充完整岗位描述', { exact: false })).toBeVisible()
 await expect(page.locator('.delivery-list')).not.toContainText('仅有标题的岗位')
 await expect(page.getByText('简历学历符合 JD（硕士研究生）', { exact: false })).toBeVisible()
 await page.getByRole('article').filter({ has: page.getByRole('heading', { name: 'Job 0', exact: true }) })
  .getByRole('button', { name: '查看详情' }).click()
 await expect(page.locator('.detail-panel')).toContainText(jdQuote + '（line:4）')
 await expect(page.locator('.detail-panel')).toContainText(degreeQuote + '（简历 · line:2）')
})


test('missing job snapshots keep report evidence readable and disable dependent actions', async ({ page }) => {
 const jdQuote = '本科/硕士在读'
 const degreeQuote = '硕士研究生 2025.09—至今'
 const run = {
  id: '00000000-0000-4000-8000-000000000202', resume_id: sharedResume.id,
  created_at: sharedResume.created_at, resume_name: sharedResume.name,
  job_count: 2, status: 'success', report: fixture, jobs: [], detail_reports: {},
  conditions: { 0: [{ key: 'education', status: 'fit', detail: '简历学历符合 JD',
   evidence: { source_id: 'job:0', quote: jdQuote, locator: 'line:4' },
   additional_evidence: [{ source_id: 'resume:text', quote: degreeQuote, locator: 'line:2' }] }] },
 }
 const pageErrors: string[] = []
 page.on('pageerror', error => pageErrors.push(error.message))
 await mockSharedLibrary(page)
 await mockSkillExplanations(page)
 await page.route('**/library/runs**', route =>
  route.fulfill({ headers: cors, json: route.request().url().endsWith(`/${run.id}`) ? run : [run] }))
 await page.goto('/')
 await page.getByRole('button', { name: '对比历史', exact: true }).click()
 await page.getByRole('button', { name: '查看历史报告' }).click()
 await page.getByRole('article').filter({ has: page.getByRole('heading', { name: 'Job 0', exact: true }) })
  .getByRole('button', { name: '查看详情' }).click()
 await expect(page.locator('.detail-panel')).toContainText(jdQuote + '（line:4）')
 await expect(page.locator('.detail-panel')).toContainText(degreeQuote + '（简历 · line:2）')
 await expect(page.getByText('当前历史报告缺少该岗位的存档快照。', { exact: false })).toBeVisible()
 await page.getByRole('button', { name: '简历与材料', exact: true }).click()
 await expect(page.getByRole('button', { name: '生成投递准备清单' })).toBeDisabled()
 await expect(page.getByText('公司资料', { exact: true })).toHaveCount(0)
 expect(pageErrors).toEqual([])
})

test('material generation defaults to local and shows assisted consent only on request', async ({ page }) => {
 const run = {
  id: '00000000-0000-4000-8000-000000000203', resume_id: sharedResume.id,
  created_at: sharedResume.created_at, resume_name: sharedResume.name,
  job_count: 2, status: 'success', report: fixture, jobs: sharedJobs,
  conditions: {}, detail_reports: {},
 }
 await mockSharedLibrary(page)
 await mockSkillExplanations(page)
 await page.route('**/library/runs**', route =>
  route.fulfill({ headers: cors, json: route.request().url().endsWith(`/${run.id}`) ? run : [run] }))
 await page.goto('/')
 await page.getByRole('button', { name: '对比历史', exact: true }).click()
 await page.getByRole('button', { name: '查看历史报告' }).click()
 await page.getByRole('article').filter({ has: page.getByRole('heading', { name: 'Job 0', exact: true }) })
  .getByRole('button', { name: '查看详情' }).click()
 await page.getByRole('button', { name: '简历与材料', exact: true }).click()
 const mode = page.getByLabel('生成方式', { exact: true })
 await expect(mode).toHaveValue('local')
 await expect(page.getByText('本次允许发送的事实', { exact: true })).toHaveCount(0)
 await mode.selectOption('assisted')
 await expect(page.getByText('本次允许发送的事实', { exact: true })).toBeVisible()
 await expect(page.getByRole('checkbox', { name: '我已核对本次发送范围，仅用于当前材料生成请求' })).not.toBeChecked()
})

test('link search and screenshot recognition fill the same editor without replacing existing JD', async ({ page }) => {
 await mockSharedLibrary(page)
 const posting = { text: 'Title: Linked backend role\nRequired skills: Python', title: 'Linked backend role',
  company: 'Example', city: 'Shanghai', source: 'https://jobs.lever.co/example/job-a' }
 let savedDraft: typeof posting | undefined
 await page.route('**/library/import/**', async route => {
  const req = route.request()
  if (req.method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
  const path = new URL(req.url()).pathname
  if (path.endsWith('/search')) {
   expect(req.postDataJSON().query).toBe('backend')
   return route.fulfill({ headers: cors, json: [{ title: posting.title, city: posting.city, url: posting.source }] })
  }
  if (path.endsWith('/link')) {
   expect(req.postDataJSON().url).toBe(posting.source)
   return route.fulfill({ headers: cors, json: posting })
  }
  expect(req.headers()['content-type']).toContain('multipart/form-data')
  return route.fulfill({ headers: cors, json: { text: 'Title: Screenshot role\nRequired skills: SQL' } })
 })
 await page.route('**/library/jobs', async route => {
  if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
  if (route.request().method() !== 'POST') return route.fulfill({ headers: cors, json: [] })
  savedDraft = route.request().postDataJSON()
  return route.fulfill({ headers: cors, json: { ...savedDraft, id: 'saved-link', interest: 'pending', note: '',
   created_at: sharedResume.created_at, updated_at: sharedResume.created_at } })
 })
 await page.goto('/')
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 await expect(page.getByText(sharedResume.name, { exact: true })).toBeVisible()
 const editor = page.getByPlaceholder('粘贴岗位描述（JD）')
 await editor.first().fill('My draft')
 await page.getByRole('button', { name: '链接／搜索' }).click()
 await page.getByRole('textbox', { name: '岗位或招聘板链接' }).fill('https://jobs.lever.co/example')
 await page.getByRole('textbox', { name: '搜索关键词' }).fill('backend')
 await page.getByRole('button', { name: '搜索招聘板' }).click()
 await page.getByRole('button', { name: '填入 JD' }).click()
 await expect(editor.nth(1)).toHaveValue(posting.text)
 await expect(editor.first()).toHaveValue('My draft')
 await page.getByRole('button', { name: '保存到岗位库' }).nth(1).click()
 await expect(page.getByText('岗位已保存到「我的岗位」')).toBeVisible()
 expect(savedDraft).toMatchObject(posting)

 await page.getByRole('button', { name: '截图识别', exact: true }).click()
 await page.getByLabel('上传岗位截图').setInputFiles({ name: 'jd.png', mimeType: 'image/png',
  buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a1ZkAAAAASUVORK5CYII=', 'base64') })
 await page.getByRole('button', { name: '识别截图' }).click()
 await expect(editor.nth(2)).toHaveValue(/Screenshot role/)
 await expect(editor.nth(1)).toHaveValue(posting.text)
})


test('extension draft acknowledgement is idempotent and does not submit data', async ({ page }) => {
 await mockSharedLibrary(page)
 await page.goto('/')
 const acknowledgements = await page.evaluate(async () => {
  const envelope = {
   version: 1, type: 'jobpilot.job-draft', session: 'synthetic-session', expires_at: Date.now() + 60_000,
   draft: { text: 'Synthetic JD', source: 'https://example.com/job', title: 'Synthetic', company: null, city: null },
  }
  const send = () => new Promise(resolve => {
   const listener = (event: MessageEvent) => {
    const data = event.data as { type?: string; accepted?: boolean; session?: string }
    if (data.type !== 'jobpilot.draft-received') return
    window.removeEventListener('message', listener)
    resolve(data)
   }
   window.addEventListener('message', listener)
   window.postMessage(envelope, window.location.origin)
  })
  return [await send(), await send()]
 })
 expect(acknowledgements).toHaveLength(2)
 for (const ack of acknowledgements) expect(ack).toMatchObject({ accepted: true, session: 'synthetic-session' })
 await expect(page.getByText('收到岗位草稿', { exact: true })).toHaveCount(1)
 await expect(page.getByRole('button', { name: '开始分析' })).toHaveCount(0)
})

test('analysis modes stack vertically with actions aligned to the right', async ({ page }) => {
 await mockSharedLibrary(page)
 await page.route('**/library/jobs', route => route.fulfill({
  headers: cors,
  json: [{ id: 'layout-job', title: '示例岗位', text: 'Python', interest: 'pending' }],
 }))
 await page.route(`**/library/resumes/${sharedResume.id}/preview`, route =>
  route.fulfill({ headers: cors, contentType: 'text/plain', body: 'Legacy resume text\n<em>plain text</em>' }))
 await page.setViewportSize({ width: 1280, height: 844 })
 await page.goto('/')
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 const resume = page.getByRole('heading', { name: '当前简历' })
 const analysis = page.getByRole('region', { name: '分析岗位', exact: true })
 expect((await resume.boundingBox())!.y).toBeLessThan((await analysis.boundingBox())!.y)
 const modes = analysis.getByRole('group', { name: '分析方式', exact: true })
 for (const width of [1280, 880, 390]) {
  await page.setViewportSize({ width, height: 844 })
  const cards = await modes.locator(':scope > *').evaluateAll(items => items.map(item => {
   const bounds = item.getBoundingClientRect()
   return { x: bounds.x, y: bounds.y }
  }))
  expect(cards).toHaveLength(3)
  expect(cards[1].x).toBe(cards[0].x)
  expect(cards[2].x).toBe(cards[0].x)
  expect(cards[1].y).toBeGreaterThan(cards[0].y)
  expect(cards[2].y).toBeGreaterThan(cards[1].y)
  for (const [section, target] of [
   ['分析已有岗位', analysis.getByLabel('选择岗位', { exact: true })],
   ['多岗位对比', analysis.getByRole('group', { name: '选择至少两个岗位' })],
  ] as const) {
   const region = analysis.getByRole('region', { name: section })
   const button = (await region.getByRole('button').boundingBox())!
   const input = (await target.boundingBox())!
   if (width > 540) {
    expect(button.x).toBeGreaterThanOrEqual(input.x + input.width)
    expect(button.y + button.height).toBeCloseTo(input.y + input.height, 0)
   } else {
    expect(button.y).toBeGreaterThanOrEqual(input.y + input.height)
    expect(button.x + button.width).toBeCloseTo(input.x + input.width, 0)
   }
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
 }
 await page.getByRole('button', { name: '预览简历' }).click()
 const dialog = page.getByRole('dialog', { name: '简历文本预览' })
 await expect(dialog.getByText(/Legacy resume text/)).toContainText('<em>plain text</em>')
 await expect(dialog.locator('em')).toHaveCount(0)
 await dialog.getByRole('button', { name: '关闭预览' }).click()
 await expect(dialog).toHaveCount(0)
})

test('streamed scores, personal evidence, focus return and readable export', async ({ page }) => {
 await mockSharedLibrary(page)
 await mockSkillExplanations(page)
 const report = structuredClone(fixture)
 for (const match of report.match_results) {
   Object.assign(match, { score_version: '1.3', information_level: '部分', score_components: { 必需技能: 0.8 }, skill_levels: { Python: '项目佐证' } })
 }
 await page.route('**/library/runs/instant', route => {
   if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
   expect(route.request().headers().accept).toBe('text/event-stream')
   return route.fulfill({ headers: cors, contentType: 'text/event-stream', body: [
     { type: 'progress', stage: 'parse_resume' }, { type: 'result', data: report },
   ].map(e => 'data: ' + JSON.stringify(e) + '\n\n').join('') })
 })
 await page.route('**/library/materials/search', route => {
   if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors })
   return route.fulfill({ headers: cors, json: { hits: [{ chunk_id: '1:0', source: '项目日志', line: 1, quote: '用 LangGraph 编排流程' }], reranked: true } })
 })
 await page.goto('/')
 await page.getByRole('button', { name: '即时分析', exact: true }).click()
 await page.getByRole('button', { name: '载入岗位示例' }).click()
 await page.getByRole('button', { name: '开始分析' }).click()
 const trigger = page.getByRole('button', { name: '查看详情', exact: true }).nth(1)
 await trigger.click()
 await expect(page.getByLabel('匹配分解读')).toContainText('80.0%')
 await page.getByRole('button', { name: '简历与材料', exact: true }).click()
 await page.getByText('从个人材料核对经历', { exact: true }).click()
 await page.getByRole('button', { name: '查找 LangGraph' }).click()
 await expect(page.getByText('用 LangGraph 编排流程')).toBeVisible()
 await page.getByLabel('本次已核对，确为本人实践').check()
 await expect(page.getByText(/可在对应项目下补充/)).toBeVisible()
 await page.getByRole('button', { name: '返回清单' }).click()
 await expect(trigger).toBeFocused()
 const download = page.waitForEvent('download')
 await page.getByRole('button', { name: '下载 Markdown' }).click()
 const content = readFileSync(await (await download).path(), 'utf-8')
 expect(content).toContain('### 能力差距')
 expect(content).not.toContain('用 LangGraph 编排流程')
})
