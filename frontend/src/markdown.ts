import type { FinalReport } from './types'
import { conditionLabels, type SavedRun } from './library'

// Render untrusted JD and resume text as plain text in the exported document.
function plain(text: string) {
  return text.replace(/\s+/g, ' ').replace(/[\\\x60*_{}\[\]()<>#!|~]/g, '\\$&')
}

export function markdown(report: FinalReport, details: Record<number, FinalReport>, checks: SavedRun['conditions'], status: string) {
  const lines = ['# JobPilot 岗位分析报告', '', '请求编号 ' + plain(report.request_id) + ' · ' + status,
    '', '分数仅衡量材料中的匹配证据。投递前请核实硬条件，分数不表示录用概率。']
  for (const job of report.job_profiles) {
    const i = job.job_index
    const match = report.match_results.find(m => m.job_index === i)
    lines.push('', '## ' + (i + 1) + '. ' + plain(job.title), '')
    if (job.company) lines.push(plain(job.company), '')
    if (match) {
      lines.push('**匹配分** ' + (match.score?.toFixed(2) ?? '信息不足') + ' · 评分版本 ' + (match.score_version || '历史') +
        (match.information_level ? ' · 信息' + match.information_level : ''), '')
      for (const [key,value] of Object.entries(match.score_components || {})) lines.push('- ' + plain(key) + ' ' + (value * 100).toFixed(1) + '%')
      for (const [key,value] of Object.entries(match.skill_levels || {})) lines.push('- ' + plain(key) + ' · ' + plain(value))
    } else lines.push('匹配失败，请查看原报告并重试。')
    for (const check of checks[i] || []) lines.push('- ' + conditionLabels[check.status] + ' · ' + plain(check.detail))
    const gaps = report.job_gaps[i] || []
    if (gaps.length) lines.push('', '### 能力差距', '')
    for (const gap of gaps) {
      lines.push('- ' + plain(gap.skill) + ' · ' + plain(gap.reason))
      for (const ref of gap.jd_evidence) lines.push('  - JD ' + plain(ref.locator) + ' · ' + plain(ref.quote))
    }
    const suggestions = (details[i] || (i === report.selected_job_index ? report : null))?.resume_suggestions || []
    if (suggestions.length) lines.push('', '### 简历建议', '')
    for (const item of suggestions) lines.push('- 原文 ' + plain(item.original_text), '  - 建议 ' + plain(item.suggested_text))
  }
  for (const [i, message] of Object.entries(report.job_errors)) lines.push('', '岗位 ' + (Number(i) + 1) + ' 解析失败 · ' + plain(message))
  return lines.join('\n') + '\n'
}
