/** 注入到目标页面的内容脚本入口：暴露提取函数供弹窗二次调用。 */
import { scrapeCurrentPage } from './extract'

;(globalThis as unknown as { __jobpilotScrape: typeof scrapeCurrentPage }).__jobpilotScrape = scrapeCurrentPage
