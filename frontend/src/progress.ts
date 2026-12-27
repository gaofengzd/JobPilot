export type OnProgress = (message: string) => void
const stages: Record<string, string> = {
  validate_input: '核对输入', parse_resume: '解析简历', analyze_jobs: '解析岗位',
  analyze_pros_cons: '提取岗位优缺点', calculate_matches: '匹配岗位',
  calculate_statistics: '汇总技能', analyze_gap: '核对差距', optimize_resume: '检查简历建议',
  reflection: '校验证据', repair_outputs: '修复报告', final_report: '生成报告',
}
export async function streamResult<T>(response: Response, update: OnProgress): Promise<T> {
  const reader = response.body!.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  const scores = new Map<number, string>()
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) throw new Error('分析连接已中断，请查看对比历史或重试。')
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      for (const line of lines) {
        if (!line.startsWith('data:')) continue
        const event = JSON.parse(line.slice(5))
        if (event.type === 'result') return event.data as T
        if (event.type === 'error') throw new Error(`${event.detail?.message || event.detail}（请求编号 ${event.request_id}）`)
        const index = event.index == null ? '' : ` #${event.index + 1}`
        if ('score' in event) scores.set(event.index, index + ' ' + (event.score ?? '信息不足'))
        update([ (stages[event.stage] || '分析中') + index + (event.status === 'failed' ? ' 失败' : ''), ...scores.values()].join(' · '))
      }
    }
  } finally { reader.releaseLock() }
}
