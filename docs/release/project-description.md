# 求职简历项目描述

## 中文简历条目

**JobPilot：基于 LangGraph 的求职岗位分析 Agent**

技术栈：Python、FastAPI、LangGraph、Pydantic、GLM-4.7、BGE、FAISS、Vue 3、TypeScript、uv、Docker、Playwright。

- 设计显式 LangGraph 工作流，将简历/JD 抽取、逐岗位匹配、批量统计、学习检索和报告生成组合为可追踪流程，保留逐岗位失败与有界 Reflection 修复。
- 基于 Pydantic 统一前后端数据契约，支持 TXT/Markdown/文本层 PDF 内存解析、行级证据定位和 Python grounding；确定性计算技能覆盖率、差距和加权分数。
- 使用本地 BGE + FAISS 构建仅服务能力差距的学习检索分支，接入真实 Tool Calling；建议附可追溯引用，未覆盖技能明确降级，防止将缺失技能写成已有经历。
- 实现 Vue 多岗位工作台、输入快照、按需详情、报告导出及 FastAPI 单地址托管，配套结构化日志、离线/真实评测、浏览器回归和容器交付。

测试数量、成功率、耗时应从同版本 acceptance.json 和评测报告复制；未实际通过的 Docker/模型项目不得写成通过，不能使用小样本结果宣称普遍准确率。

## 本轮可引用的实际数据

297 项离线测试通过；4 项浏览器 fixture 回归与 2 项真实网页验收通过；五场景真实 API 5/5 成功。小型完整评测中 JD 精确 11/12，required/preferred F1 约 0.971/0.977；匹配集合 10/10、真实本地 RAG Hit@1/4 均 5/5；真实 Tool 2/2、Workflow 1/1。Docker 已实际构建并运行完整分析。

这些是固定样例与本轮运行结果，不能写成面向任意行业的普遍准确率或可靠性保证。存在一条标签差异和首轮 provider 失败，详见保留报告。

## 面试时讲清楚的个人工作

说明你理解并能够复现的模块和取舍：Python 为什么计分，为什么只用小型学习 RAG，为什么显式 Graph 优于开放工具循环，为什么模型和用户输入不可信，为什么输入快照防止串用。
AI 辅助编程应如实说明，不能把不理解的生成代码包装成独立设计能力。演示前需亲自运行并阅读至少一个完整 request_id 的日志。

## 可量化证据位置

- 当前验证清单：`docs/release/acceptance.json`
- 当前完整评测：`eval/reports/v1.1-full.json` / `.md`
- 真实 API：`eval/reports/v1.1-live/summary.json`
- 历史冻结基线：`eval/reports/day9-v0.6.json`（不是本轮结果）
- 浏览器脚本：`frontend/e2e/`；演示截图/录屏：本目录 `demo.png` / `demo.webm`
