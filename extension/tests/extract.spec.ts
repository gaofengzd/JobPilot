import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { JSDOM } from 'jsdom'
import { describe, expect, it } from 'vitest'
import {
  MAX_TEXT,
  cleanImportUrl,
  cleanLocationText,
  parseJobPostings,
  scrape,
  visibleText,
  type ExtractEnv,
} from '../src/extract'

const here = dirname(fileURLToPath(import.meta.url))
const fixture = (name: string) => readFileSync(resolve(here, 'fixtures', name), 'utf-8')

function envFor(html: string, url = 'https://jobs.example.com/jd/1', selection: string | null = null): ExtractEnv {
  const dom = new JSDOM(html, { url })
  return { document: dom.window.document, location: dom.window.location, selection }
}

const longJd =
  '负责核心业务模块的设计与开发，参与需求评审与技术方案设计，编写高质量、可维护的代码，与产品、测试团队协作保障交付质量。持续优化系统性能与稳定性，定位并解决线上问题，沉淀技术文档与最佳实践。'

describe('cleanImportUrl（URL 参数清理）', () => {
  it('清除跟踪与会话参数，保留岗位身份参数', () => {
    expect(
      cleanImportUrl('https://jobs.example.com/jd/123?utm_source=x&jobId=abc&token=SECRET&gclid=1#frag'),
    ).toBe('https://jobs.example.com/jd/123?jobId=abc')
  })
  it('拒绝非 http(s)、带凭据或超长 URL', () => {
    expect(cleanImportUrl('ftp://x/y')).toBeNull()
    expect(cleanImportUrl('https://user:pass@host/x')).toBeNull()
    expect(cleanImportUrl('https://x/' + 'a'.repeat(2100))).toBeNull()
    expect(cleanImportUrl('')).toBeNull()
  })
})

describe('parseJobPostings（结构化数据解析，不执行脚本）', () => {
  it('解析数组与 @graph 嵌套', () => {
    const postings = parseJobPostings([
      JSON.stringify([
        { '@graph': [{ '@type': 'JobPosting', title: 'A', hiringOrganization: { name: '甲' }, jobLocation: { address: { addressLocality: '北京市' } }, description: 'dA' }] },
      ]),
    ])
    expect(postings).toHaveLength(1)
    expect(postings[0].title).toBe('A')
    expect(postings[0].company).toBe('甲')
    expect(postings[0].location).toBe('北京市')
  })
  it('跳过非法 JSON 与超长脚本', () => {
    expect(parseJobPostings(['{not json'])).toHaveLength(0)
    expect(parseJobPostings(['x'.repeat(200_001)])).toHaveLength(0)
  })
})

describe('cleanLocationText（中文城市与空结果）', () => {
  it('识别中文城市', () => {
    expect(cleanLocationText('深圳市南山区')).toBe('深圳市南山区')
    expect(cleanLocationText('北京市')).toBe('北京市')
    expect(cleanLocationText('杭州')).toBe('杭州')
  })
  it('清洗工作模式与时间噪声，返回空结果', () => {
    expect(cleanLocationText('远程')).toBe('')
    expect(cleanLocationText('Full-time')).toBe('')
    expect(cleanLocationText('Singapore, Singapore · Reposted 4 hours ago · Over 100 people clicked apply')).toBe('Singapore, Singapore')
  })
})

describe('visibleText（脚本文本不进入正文）', () => {
  it('跳过 script/style/noscript', () => {
    const dom = new JSDOM('<div><p>你好岗位</p><script>var token="SECRET";</script><style>.a{}</style><noscript>禁用</noscript></div>')
    const out = visibleText(dom.window.document.querySelector('div'))
    expect(out).toContain('你好岗位')
    expect(out).not.toContain('SECRET')
    expect(out).not.toContain('.a{}')
    expect(out).not.toContain('禁用')
  })
})

describe('scrape 汇总（选区优先 / 多岗位 / 超长 / 中文 / 缺失）', () => {
  it('用户选区优先于可见区域', () => {
    const html = `<main><div class="job-description">${longJd}</div></main>`
    const r = scrape(envFor(html, undefined, '用户选中的一段正文'))
    expect(r.text).toBe('用户选中的一段正文')
  })
  it('多个 JobPosting 不拼接，正文留空', () => {
    const r = scrape(envFor(fixture('multi-posting.html')))
    expect(r.multi).toBe(true)
    expect(r.text).toBe('')
  })
  it('超长 JD 截断到上限', () => {
    const html = `<main><div id="job_description">${'岗'.repeat(MAX_TEXT + 500)}</div></main>`
    const r = scrape(envFor(html))
    expect(r.text.length).toBeLessThanOrEqual(MAX_TEXT)
  })
  it('中文岗位详情：标题/公司/城市，且不含联系方式与导航', () => {
    const r = scrape(envFor(fixture('zh-job-detail.html')))
    expect(r.title).toBe('Python 后端开发工程师')
    expect(r.company).toBe('某某科技有限公司')
    expect(r.city).toBe('深圳市南山区')
    expect(r.text).toContain('FastAPI')
    expect(r.text).not.toContain('13800138000')
    expect(r.text).not.toContain('招聘热线')
    expect(r.text).not.toContain('登录')
  })
  it('BOSS 直聘详情页：标题/公司/城市/正文，且不含导航与登录', () => {
    const r = scrape(envFor(fixture('boss-job-detail.html'), 'https://www.zhipin.com/job_detail/abc123.html'))
    expect(r.title).toBe('Python 后端开发工程师')
    expect(r.company).toBe('某技术有限公司')
    expect(r.city).toBe('深圳')
    expect(r.text).toContain('FastAPI')
    expect(r.text).not.toContain('登录')
    expect(r.text).not.toContain('北京')
  })
  it('BOSS 直聘搜索页右侧详情面板：正文来自面板而非左侧导航', () => {
    const r = scrape(envFor(fixture('boss-search-panel.html'), 'https://www.zhipin.com/web/geek/jobs?city=101010100&query=agent'))
    expect(r.title).toBe('Python 后端开发工程师')
    expect(r.company).toBe('某技术有限公司')
    expect(r.text).toContain('FastAPI')
    expect(r.text).not.toContain('朝阳区')
    expect(r.text).not.toContain('登录')
  })
  it('唯一 JobPosting 提取标题/公司/城市/描述', () => {
    const r = scrape(envFor(fixture('jobposting-jsonld.html')))
    expect(r.title).toBe('数据工程师')
    expect(r.company).toContain('数智云')
    expect(r.city).toBe('北京市')
    expect(r.text).toContain('数据管道')
  })
  it('通用页面：标题与公司来自页面标题，正文来自 JD 容器', () => {
    const r = scrape(envFor(fixture('generic-page.html')))
    expect(r.title).toBe('Frontend Engineer')
    expect(r.company).toBe('Acme Corp')
    expect(r.text).toContain('TypeScript')
  })
  it('登录提示页不返回正文', () => {
    const r = scrape(envFor(fixture('login-wall.html')))
    expect(r.text).toBe('')
  })
  it('缺字段页：有正文但元数据留空', () => {
    const r = scrape(envFor(fixture('missing-fields.html')))
    expect(r.text.length).toBeGreaterThan(0)
    expect(r.title).toBeNull()
    expect(r.company).toBeNull()
    expect(r.city).toBeNull()
  })
  it('来源 URL 在汇总时被清理', () => {
    const r = scrape(envFor('<main></main>', 'https://jobs.example.com/jd/9?token=abc&jobId=9&utm_source=newsletter#x'))
    expect(r.source).toBe('https://jobs.example.com/jd/9?jobId=9')
  })
})
