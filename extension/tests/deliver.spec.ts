import { describe, expect, it } from 'vitest'
import { buildEnvelope, DEFAULT_WORKBENCH, safeWorkbench, validateWorkbench } from '../src/deliver'

const draft = { text: '合成岗位正文', source: 'https://example.com/job', title: '岗位', company: '公司', city: '上海' }

describe('workbench validation', () => {
  it('accepts only loopback HTTP root URLs', () => {
    expect(validateWorkbench('127.0.0.1:8000')).toBe(DEFAULT_WORKBENCH)
    expect(validateWorkbench('http://localhost:8765/')).toBe('http://localhost:8765/')
  })

  it.each([
    'https://example.com', 'https://127.0.0.1:8000', 'http://127.0.0.1:8000/jobs',
    'http://user:pass@127.0.0.1:8000', 'http://127.0.0.1:8000/?token=secret',
    'http://127.0.0.1:99999',
  ])('rejects unsafe configuration %s', value => {
    expect(() => validateWorkbench(value)).toThrow()
    expect(safeWorkbench(value)).toBe(DEFAULT_WORKBENCH)
  })
})

describe('handoff envelope', () => {
  it('creates an expiring session without embedding workbench data', () => {
    const envelope = buildEnvelope(draft)
    expect(envelope.type).toBe('jobpilot.job-draft')
    expect(envelope.session).toBeTruthy()
    expect(envelope.expires_at).toBeGreaterThan(Date.now())
    expect(envelope.expires_at).toBeLessThanOrEqual(Date.now() + 60_000)
    expect(envelope.draft).toEqual(draft)
  })
})
