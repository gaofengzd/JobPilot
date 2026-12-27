/**
 * 岗位字段提取（M3，迁移自 JobForgeX，MIT）。
 *
 * 上游：https://github.com/KunalScriptz/jobforgex (commit 37316382552518f2d2ff93bcb326c74cd74c0144)
 * 源文件：extension/content.js 的 `text` / `pickMeta` / `guessTitle` / `guessCompany` /
 *         `guessDescription` / `guessLocation` / `prettify` / `cleanCompany` / `scrape`。
 *
 * 与上游的差异：
 * - 拆掉 DOM 写操作、自动展开（"Show more" 点击）、悬浮窗与网络请求。
 * - 增加「用户选区优先」与「多岗位不拼接」两层判断。
 * - 增加中文城市识别与中文工作模式后缀清洗。
 * - 结构化数据只做 JSON 解析（不执行脚本），限制递归深度与字符串长度。
 * - 增加来源 URL 清理（清除用户名/密码/片段/跟踪与会话参数）。
 * 详见 docs/third-party.md（R10 / M3）。
 */

export type JobDraftData = {
  text: string
  source: string | null
  title: string | null
  company: string | null
  city: string | null
}

export type ScrapeResult = JobDraftData & { multi: boolean }

/** 交接信封版本与类型（与 frontend/src/importDraft.ts 对齐）。 */
export const ENVELOPE_TYPE = 'jobpilot.job-draft'

export interface ExtractEnv {
  document: Document
  location: { hostname: string; href: string; pathname: string }
  /** 用户在当前页面选中的文本（若存在）。 */
  selection?: string | null
}

export const MAX_TEXT = 50_000
export const MAX_META = 240
export const MAX_URL = 2048
const MAX_JSON_DEPTH = 8
const MAX_JSON_STRING = 200_000

// ---------------------------------------------------------------------------
// 纯文本与清洗（无 DOM 依赖，可直接单测）
// ---------------------------------------------------------------------------

/** 去空白 + 折叠换行，供描述/公司/地点共用的基础清洗。 */
export function collapseText(value: string): string {
  return String(value || '')
    .replace(/\r/g, '\n')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n[ \t]+/g, '\n')
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}

export function cleanDescriptionText(value: string): string {
  let s = collapseText(value)
  s = s.replace(/^About the job\s*/i, '').trim()
  s = s.replace(/\b(?:Show more|Show less|See more|See less)\b\s*$/i, '').trim()
  return s
}

export function goodDescription(value: string): string {
  const s = cleanDescriptionText(value)
  if (s.length < 120) return ''
  // 搜索结果/侧栏外壳文本，拒绝而不是保存噪声。
  if (/99\+ results/i.test(s) || /How promoted jobs are ranked/i.test(s) || /Selected,\s+/i.test(s)) return ''
  return s
}

/** 公司名：去掉评分/评论数等拼接噪声。 */
export function cleanCompany(name: string): string {
  if (!name) return ''
  let s = String(name).replace(/\s+/g, ' ').trim()
  s = s.replace(/\d+(\.\d+)?\s*K?\+?\s*(Ratings?|Reviews?)\s*$/i, '').trim()
  s = s.replace(/\s*[\d.]+\s*(★|stars?)?\s*$/i, '').trim()
  s = s.replace(/\d+(\.\d+)?$/, '').trim()
  return s
}

export function prettify(slug: string): string {
  return (slug || '').replace(/[-_]+/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
}

// ---------------------------------------------------------------------------
// 结构化数据解析（纯函数，只解析 JSON，不执行脚本）
// ---------------------------------------------------------------------------

export interface Posting {
  title: string
  company: string
  location: string
  description: string
}

/** 简易 HTML→纯文本（供 JSON-LD 内嵌 HTML 描述使用；不含 DOM 依赖）。 */
export function htmlToText(html: string): string {
  let s = String(html || '')
  s = s.replace(/<(script|style|noscript|template)[\s\S]*?<\/\1>/gi, ' ')
  s = s.replace(/<br\s*\/?>/gi, '\n')
  s = s.replace(/<\/(p|div|li|h[1-6]|section|article|tr)>/gi, '\n')
  s = s.replace(/<[^>]*>/g, ' ')
  s = s
    .replace(/&nbsp;/gi, ' ')
    .replace(/&amp;/gi, '&')
    .replace(/&lt;/gi, '<')
    .replace(/&gt;/gi, '>')
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n)))
    .replace(/&#x([0-9a-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16)))
  return collapseText(s)
}

function locationOf(loc: unknown): string {
  if (typeof loc === 'string') return loc.trim()
  if (!loc || typeof loc !== 'object') return ''
  const a = (loc as Record<string, unknown>).address
  if (typeof a === 'string') return a.trim()
  if (a && typeof a === 'object') {
    const addr = a as Record<string, unknown>
    const str = (v: unknown) => (typeof v === 'string' && v.trim() ? v.trim() : '')
    const locality = str(addr.addressLocality)
    const region = str(addr.addressRegion)
    const country = str(addr.addressCountry)
    const parts: string[] = []
    if (locality) parts.push(locality)
    if (region && region !== locality) parts.push(region)
    // 只保留完整国家名，跳过 "CN"/"US" 这类两位代码。
    if (country && country.length > 2) parts.push(country)
    return parts.join(', ')
  }
  return ''
}

function companyOf(node: Record<string, unknown>): string {
  const org = node.hiringOrganization
  if (typeof org === 'string') return org.trim()
  if (org && typeof org === 'object') {
    const name = (org as Record<string, unknown>).name
    if (typeof name === 'string') return name.trim()
  }
  return ''
}

/** 把一串 <script type="application/ld+json"> 的文本解析为 JobPosting 列表（不执行脚本）。 */
export function parseJobPostings(scripts: string[], maxDepth = MAX_JSON_DEPTH): Posting[] {
  const postings: Posting[] = []
  const seen = new Set<unknown>()
  const walk = (node: unknown, depth: number) => {
    if (depth > maxDepth) return
    if (node === null || typeof node !== 'object' || seen.has(node)) return
    seen.add(node)
    if (Array.isArray(node)) {
      node.forEach(item => walk(item, depth + 1))
      return
    }
    const record = node as Record<string, unknown>
    const graph = record['@graph']
    if (Array.isArray(graph)) graph.forEach(item => walk(item, depth + 1))
    if (record['@type'] === 'JobPosting') {
      postings.push({
        title: typeof record.title === 'string' ? String(record.title).trim() : '',
        company: companyOf(record),
        location: locationOf(record.jobLocation),
        description: typeof record.description === 'string' ? String(record.description) : '',
      })
    }
  }
  for (const script of scripts) {
    if (!script || script.length > MAX_JSON_STRING) continue
    let parsed: unknown
    try {
      parsed = JSON.parse(script)
    } catch {
      continue
    }
    walk(parsed, 0)
  }
  return postings
}

// ---------------------------------------------------------------------------
// 来源 URL 清理
// ---------------------------------------------------------------------------

/**
 * 清理岗位来源 URL：只接受 http(s)，去掉用户名/密码、片段，以及跟踪/会话参数。
 * 保留可确定岗位身份的参数。长度超限或无法解析时返回 null。
 */
export function cleanImportUrl(url: string): string | null {
  if (!url || url.length > MAX_URL) return null
  let parsed: URL
  try {
    parsed = new URL(url)
  } catch {
    return null
  }
  if (!['http:', 'https:'].includes(parsed.protocol)) return null
  if (parsed.username || parsed.password) return null
  const deny = (key: string) =>
    key.toLowerCase().startsWith('utm_') ||
    /^(gclid|fbclid|msclkid|mc_cid|mc_eid|_ga|token|access_token|refresh_token|session|sessionid|sid|auth|apikey|api_key|signature|sig|sign|nonce|verification|password|passwd|credential)$/i.test(
      key,
    )
  const kept = Array.from(parsed.searchParams.entries()).filter(([key]) => !deny(key))
  const search = kept.length ? '?' + kept.map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`).join('&') : ''
  const path = parsed.pathname || '/'
  return `${parsed.protocol}//${parsed.host}${path}${search}`
}

// ---------------------------------------------------------------------------
// 地点识别（含中文城市）
// ---------------------------------------------------------------------------

const WORK_MODE_TAIL =
  /\s*\((?:Hybrid|On-site|Onsite|Remote)\)\s*$/i

const EN_WORK_MODE =
  /\b(?:Hybrid|On-site|Onsite|Remote|Full-time|Part-time|Contract|Internship)\b\s*$/i

const CN_WORK_MODE = /(全职|兼职|实习|远程|现场|混合办公|弹性|居家|在校|应届)\s*$/g

const EN_JUNK =
  /(applicant|apply|ago|reposted|promoted|school alumni|works here|response insights|job poster|hiring team|premium|match details|tailor my resume|posted|viewed|actively hiring|over \d+ people)/i

const CN_JUNK =
  /(申请|投递|回复|发布|更新|招聘|猎头|内推|薪资|待遇|经验不限|学历不限|招\d+|招满|小时前|分钟前|天前|周前|月前)/

const CN_LOCATION = /[\u4e00-\u9fff]/

const KNOWN_CITY_RE =
  /^(北京|上海|广州|深圳|杭州|成都|武汉|西安|南京|苏州|重庆|天津|长沙|郑州|青岛|大连|厦门|合肥|福州|济南|沈阳|长春|哈尔滨|昆明|贵阳|南宁|南昌|太原|石家庄|兰州|海口|香港|澳门|台北)(市|省)?$/

/** 是否像中文地点：带市/省/区/县等后缀，或是常见城市名。 */
function isChineseLocation(s: string): boolean {
  if (!CN_LOCATION.test(s)) return false
  if (/(市|省|区|县|新区|经济开发区|产业园)$/.test(s)) return true
  return KNOWN_CITY_RE.test(s)
}

/** 识别并清洗一段地点文本；不满足地点特征时返回空串。 */
export function cleanLocationText(raw: string): string {
  if (!raw) return ''
  let s = String(raw).replace(/\s+/g, ' ').trim()
  s = s.replace(WORK_MODE_TAIL, '').replace(EN_WORK_MODE, '').replace(CN_WORK_MODE, '').trim()
  // 分段：优先取第一个像地点的片段（LinkedIn 的 "城市 · 4 小时前 · 100 人申请" 形态）。
  const parts = s.split(/[·•|]/).map(p => p.trim()).filter(Boolean)
  const hasCjk = CN_LOCATION.test(s)
  for (const part of parts) {
    const cleaned = part
      .replace(/\s+(?:\d+\s+)?(?:minutes?|hours?|days?|weeks?|months?)\s+ago\b.*$/i, '')
      .replace(/\s+reposted\b.*$/i, '')
      .replace(/\s+\d+\s+applicants?\b.*$/i, '')
      .replace(/\s+over\s+\d+\s+people\b.*$/i, '')
      .replace(/\s+promoted\b.*$/i, '')
      .replace(/\s+no response insights\b.*$/i, '')
      .replace(/\s*[（(](?:Hybrid|On-site|Onsite|Remote)[)）]\s*$/i, '')
      .replace(CN_WORK_MODE, '')
      .replace(/\s*(全职|兼职|实习|远程|现场)\s*$/, '')
      .trim()
    if (!cleaned) continue
    if (cleaned.length > 80) continue
    if (EN_JUNK.test(cleaned) || CN_JUNK.test(cleaned)) continue
    if (isChineseLocation(cleaned)) return cleaned
    if (!hasCjk) {
      if (/,/.test(cleaned) || /^(remote)$/i.test(cleaned)) return cleaned
      if (
        /(singapore|malaysia|india|indonesia|philippines|australia|new zealand|united states|united kingdom|canada|germany|france|netherlands|uae|dubai|bay area|remote)/i.test(
          cleaned,
        )
      )
        return cleaned
    }
  }
  // 中文直取：形如「北京市」「深圳市南山区」且无明显噪声。
  if (hasCjk && !CN_JUNK.test(s) && isChineseLocation(s) && s.length <= 80) return s
  return ''
}

// ---------------------------------------------------------------------------
// DOM 依赖的文本与元数据读取
// ---------------------------------------------------------------------------

/** 跳过 script/style/hidden 的可见文本，保留块级换行。 */
export function visibleText(root: Element | null | undefined): string {
  if (!root) return ''
  const parts: string[] = []
  const block = new Set(['BR', 'P', 'DIV', 'LI', 'H1', 'H2', 'H3', 'H4', 'SECTION', 'ARTICLE', 'TR', 'UL', 'OL', 'BLOCKQUOTE', 'PRE'])
  const walk = (node: Node) => {
    if (node.nodeType === 3) {
      parts.push(node.nodeValue || '')
      return
    }
    if (node.nodeType !== 1) return
    const el = node as Element
    const tag = el.tagName.toUpperCase()
    if (['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE'].includes(tag)) return
    if (el.hasAttribute('hidden') || el.getAttribute('aria-hidden') === 'true') return
    const isBlock = block.has(tag)
    if (isBlock) parts.push('\n')
    el.childNodes.forEach(walk)
    if (isBlock) parts.push('\n')
  }
  walk(root)
  return parts.join('')
}

function pickMeta(doc: Document, name: string): string {
  const el = doc.querySelector(`meta[property="${name}"], meta[name="${name}"]`)
  return el ? el.getAttribute('content') || '' : ''
}

function hostOf(loc: { hostname: string }): string {
  return loc.hostname.replace(/^www\./, '')
}

// ---------------------------------------------------------------------------
// 各字段推断（沿用上游顺序，站点选择器 → JSON-LD → meta → 通用）
// ---------------------------------------------------------------------------

function guessTitle(env: ExtractEnv, postings: Posting[]): string {
  const host = hostOf(env.location)
  if (host.includes('zhipin.com')) {
    // 详情页 `.job-banner .name h1`；搜索页右侧详情面板 `.job-detail-box .job-name`。
    const el = env.document.querySelector(
      '.job-banner .name h1, .job-detail-box .job-name, .job-banner h1, .job-name h2',
    )
    const v = el && collapseText(visibleText(el))
    if (v) return v.replace(/\s+/g, ' ').trim()
  }
  if (host.includes('jobstreet.') || host.includes('seek.co')) {
    const el = env.document.querySelector('[data-automation="job-detail-title"], [data-automation="jobTitle"]')
    const v = el && visibleText(el)
    if (v) return v.trim()
  }
  if (postings.length === 1 && postings[0].title) return postings[0].title
  return (
    visibleText(env.document.querySelector('h1')).trim() ||
    pickMeta(env.document, 'og:title') ||
    env.document.title.split(/[|\-–]/)[0].trim()
  )
}

function guessCompany(env: ExtractEnv, postings: Posting[]): string {
  const host = hostOf(env.location)
  if (host.includes('zhipin.com')) {
    // 详情页公司侧栏 `.sider-company`；搜索页面板 `.job-detail-box .boss-info-attr`。
    const selectors = [
      '.sider-company .company-info .name',
      '.sider-company .name',
      '.job-banner .company-info .name',
      '.job-banner .company-name',
      '.job-detail-box .boss-info-attr .name',
      '.job-detail-box .company-name',
      '.company-info .company-name',
    ]
    for (const sel of selectors) {
      const el = env.document.querySelector(sel)
      const n = el && visibleText(el)
      if (n) {
        const cleaned = cleanCompany(n)
        if (cleaned) return cleaned
      }
    }
  }
  if (host.includes('naukri.com')) {
    const n = env.document.querySelector('.styles_jd-header-comp-name__MvqAI a, .jd-header-comp-name a, .comp-name, [class*="companyName"] a, [class*="comp-name"]')
    if (n && visibleText(n)) return cleanCompany(visibleText(n))
  }
  if (host.includes('indeed.com')) {
    const n = env.document.querySelector('[data-testid="inlineHeader-companyName"] a, [data-testid="inlineHeader-companyName"], [data-company-name="true"]')
    if (n && visibleText(n)) return cleanCompany(visibleText(n))
  }
  if (host.includes('glassdoor.')) {
    const n = env.document.querySelector('[data-test="employer-name"], [class*="EmployerProfile_employerName"]')
    if (n && visibleText(n)) return cleanCompany(visibleText(n))
  }
  if (host.includes('jobstreet.') || host.includes('seek.co')) {
    const n = env.document.querySelector('[data-automation="advertiser-name"], [data-automation="job-detail-company"]')
    if (n && visibleText(n)) return cleanCompany(visibleText(n))
  }
  if (postings.length === 1 && postings[0].company) return cleanCompany(postings[0].company)
  if (host.includes('linkedin.com')) {
    const selectors = [
      '.job-details-jobs-unified-top-card__company-name a',
      '.job-details-jobs-unified-top-card__company-name',
      '.jobs-unified-top-card__company-name a',
      '.jobs-unified-top-card__company-name',
      '.topcard__org-name-link',
      '.topcard__flavor a',
      'a[data-tracking-control-name*="topcard-org-name"]',
      'a[href*="/company/"]',
    ]
    for (const sel of selectors) {
      const el = env.document.querySelector(sel)
      const n = el && visibleText(el)
      if (n && n.length < 100 && !/linkedin/i.test(n)) return cleanCompany(n)
    }
  }
  const metaCompany =
    pickMeta(env.document, 'twitter:data1') ||
    env.document.querySelector('meta[name="twitter:label1"][content*="ompany"]')?.nextElementSibling?.getAttribute('content') ||
    ''
  if (metaCompany && !/salary|location|linkedin/i.test(metaCompany)) return cleanCompany(metaCompany.trim())
  if (host.includes('greenhouse.io')) {
    const gh = env.document.querySelector('.company-name, [class*="company"]')
    if (gh && visibleText(gh)) return cleanCompany(visibleText(gh).replace(/^at\s+/i, ''))
    const m = env.location.pathname.match(/^\/([^/]+)/)
    if (m) return prettify(m[1])
  }
  if (host.includes('lever.co')) {
    const lv = env.document.querySelector('.main-header-logo img, .main-header-text')
    if (lv) {
      const n = lv.getAttribute('alt') || visibleText(lv)
      if (n) return cleanCompany(n.trim())
    }
    const m = env.location.pathname.match(/^\/([^/]+)/)
    if (m) return prettify(m[1])
  }
  if (host.includes('ashbyhq.com') || host.includes('workable.com')) {
    const m = env.location.pathname.match(/^\/([^/]+)/)
    if (m) return prettify(m[1])
  }
  const li = env.document.querySelector('a[href*="/company/"], a[data-tracking-control-name*="company"]')
  if (li && visibleText(li)) return cleanCompany(visibleText(li))
  const generic = env.document.querySelector(
    '[data-company-name], [data-testid*="company" i], [class*="company" i], [class*="employer" i]',
  )
  if (generic && visibleText(generic)) return cleanCompany(visibleText(generic))
  const og = pickMeta(env.document, 'og:site_name')
  if (og && og.toLowerCase() !== 'linkedin') return cleanCompany(og)
  const atMatch = env.document.title.match(/\s+at\s+([^|\-–—]+)/i)
  if (atMatch) return cleanCompany(atMatch[1].trim())
  const pipeMatch = env.document.title.split(/[|\-–—]/).map(s => s.trim()).filter(Boolean)
  if (pipeMatch.length >= 2) return cleanCompany(pipeMatch[pipeMatch.length - 1])
  return ''
}

function guessLocation(env: ExtractEnv, postings: Posting[]): string {
  const host = hostOf(env.location)
  if (postings.length === 1 && postings[0].location) {
    const cleaned = cleanLocationText(postings[0].location)
    if (cleaned) return cleaned
  }
  const siteSelectors: Record<string, string[]> = {
    'linkedin.com': [
      '.job-details-jobs-unified-top-card__primary-description-container',
      '.job-details-jobs-unified-top-card__tertiary-description-container',
      '.jobs-unified-top-card__bullet',
      '.topcard__flavor--bullet',
    ],
    'indeed.com': ['[data-testid="inlineHeader-companyLocation"]', '[data-testid="jobsearch-JobInfoHeader-companyLocation"]'],
    'glassdoor.': ['[data-test="location"]', '[class*="JobDetails_location"]'],
    'naukri.com': ['.styles_jhc__location__W_pVs a', '.loc a', '[class*="location"] a'],
    'greenhouse.io': ['.location', '.job__location', '[class*="location"]'],
    'lever.co': ['.location', '.posting-categories .location', '[class*="location"]'],
    'ashbyhq.com': ['[class*="location"]'],
    'jobstreet.': ['[data-automation="job-detail-location"]', '[data-automation="job-location"]'],
    'seek.co': ['[data-automation="job-detail-location"]'],
    'workable.com': ['[data-ui="job-location"]', '[class*="location"]'],
    'zhipin.com': ['.job-banner [class*="location"]', '.job-detail-box [class*="location"]', '.job-banner .job-info', '[class*="job-location"]'],
  }
  for (const key of Object.keys(siteSelectors)) {
    if (!host.includes(key)) continue
    for (const sel of siteSelectors[key]) {
      const el = env.document.querySelector(sel)
      const v = el && visibleText(el)
      if (v) {
        const cleaned = cleanLocationText(v)
        if (cleaned && cleaned.length < 120) return cleaned
      }
    }
  }
  const generic = env.document.querySelector('[data-testid*="location" i], [class*="location" i]')
  if (generic && visibleText(generic)) {
    const cleaned = cleanLocationText(visibleText(generic))
    if (cleaned && cleaned.length < 120) return cleaned
  }
  return ''
}

function guessDescription(env: ExtractEnv, postings: Posting[], multi: boolean): string {
  const host = hostOf(env.location)
  const siteSelectors: Record<string, string[]> = {
    'naukri.com': ['.styles_JDC__dang-inner-html__h0K4t', '.job-desc', 'section.styles_job-desc-container__txpYf', '[class*="JDC__dang-inner-html"]'],
    'glassdoor.': ['[class*="JobDetails_jobDescription"]', '.jobDescriptionContent', '#JobDescriptionContainer'],
    'linkedin.com': ['#job-details', '.jobs-description__content', '.show-more-less-html__markup', '.description__text', '.jobs-description-content__text'],
    'indeed.com': ['#jobDescriptionText'],
    'jobstreet.': ['[data-automation="jobAdDetails"]', '[data-automation="jobDescription"]'],
    'seek.co': ['[data-automation="jobAdDetails"]'],
    'workable.com': ['[data-ui="job-description"]', '#job-description', '.job-description', 'section[class*="description"]'],
    'zhipin.com': ['.job-sec-text', '.job-detail-box .job-sec-text', '.job-detail-box .desc', '.job-desc', '.job-detail-box .text'],
  }
  for (const key of Object.keys(siteSelectors)) {
    if (!host.includes(key)) continue
    for (const sel of siteSelectors[key]) {
      const el = env.document.querySelector(sel)
      const v = el && goodDescription(visibleText(el))
      if (v) return v
    }
  }
  // 唯一 JobPosting 才用结构化描述；多岗位不拼接。
  if (!multi && postings.length === 1) {
    const cleaned = goodDescription(htmlToText(postings[0].description))
    if (cleaned) return cleaned
  }
  const metaDescription = goodDescription(pickMeta(env.document, 'og:description') || pickMeta(env.document, 'description'))
  if (metaDescription) return metaDescription
  for (const sel of ['[data-testid*="job-description"]', '#job_description', '.job-description', '.jobs-description__content', '#content', 'main']) {
    const el = env.document.querySelector(sel)
    if (el) {
      const v = goodDescription(visibleText(el))
      if (v) return v
    }
  }
  // 找不到可见岗位详情区域时留空，由用户补录；不倾倒整个页面（避免导航/多岗位拼接）。
  return ''
}

// ---------------------------------------------------------------------------
// 汇总入口
// ---------------------------------------------------------------------------

export function scrape(env: ExtractEnv): ScrapeResult {
  const scripts: string[] = []
  env.document.querySelectorAll('script[type="application/ld+json"]').forEach(s => scripts.push(s.textContent || ''))
  const postings = parseJobPostings(scripts)
  const multi = postings.length > 1
  const selection = (env.selection || '').trim()

  // 用户选区优先作为正文。
  let text = selection ? collapseText(selection) : ''
  if (!text) {
    text = guessDescription(env, postings, multi)
  }
  text = text.slice(0, MAX_TEXT)

  const source = cleanImportUrl(env.location.href)
  const title = (guessTitle(env, postings) || '').slice(0, MAX_META) || null
  const company = (guessCompany(env, postings) || '').slice(0, MAX_META) || null
  const city = (guessLocation(env, postings) || '').slice(0, MAX_META) || null

  return { text, source, title, company, city, multi }
}

/** 供扩展注入脚本调用：读取当前页面可见内容与用户选区。 */
export function scrapeCurrentPage(selection?: string | null): ScrapeResult {
  return scrape({ document, location: window.location, selection })
}
