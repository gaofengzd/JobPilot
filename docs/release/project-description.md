# 求职简历项目描述

## 中文简历条目

**JobPilot：基于 LangGraph 的求职岗位分析 Agent**

技术栈：Python、FastAPI、LangGraph、Pydantic、GLM-4.7、BGE、FAISS、Vue 3、TypeScript、uv、Docker、Playwright。

- 将简历和岗位抽取、匹配、差距分析、报告校验组织为 LangGraph 工作流，实现有界并发、单岗失败隔离、SSE 进度与结果复用。
- 基于 Pydantic 统一前后端数据契约，支持 TXT/Markdown/文本层 PDF 内存解析、行级证据定位和 Python grounding；确定性计算技能覆盖率、差距和加权分数。
- 基于本地 BGE、FAISS 与重排模型检索个人项目材料，为待核实技能返回可定位的原文。按必需与加分技能、逐条职责相关性、实践及经历证据计算可解释匹配分。
- 实现 Vue 多岗位工作台、输入快照、按需详情、报告导出及 FastAPI 单地址托管，配套结构化日志、离线/真实评测、浏览器回归和容器交付。

测试数量、成功率、耗时应从同版本 acceptance.json 和评测报告复制；未实际通过的 Docker/模型项目不得写成通过，不能使用小样本结果宣称普遍准确率。

## 工作台验收依据

见 `docs/progress.md` 第六和第七轮。技能集合、合成排序、真实 API 和浏览器模拟测试使用不同口径，不能相互替代。

## v1.1 历史数据

297 项离线测试通过；4 项浏览器 fixture 回归与 2 项真实网页验收通过；五场景真实 API 5/5 成功。小型完整评测中 JD 精确 11/12，required/preferred F1 约 0.971/0.977；匹配集合 10/10、真实本地 RAG Hit@1/4 均 5/5；真实 Tool 2/2、Workflow 1/1。Docker 已实际构建并运行完整分析。

这些是固定样例与本轮运行结果，不能写成面向任意行业的普遍准确率或可靠性保证。存在一条标签差异和首轮 provider 失败，详见保留报告。

## 面试时讲清楚的个人工作

可用一个实际请求说明 Python 计分、原文核对、缓存失效和关联日志。举例解释为什么材料需人工确认，以及哪些情况会导致评分信息有限。
AI 辅助编程应如实说明，不能把不理解的生成代码包装成独立设计能力。演示前需亲自运行并阅读至少一个完整 request_id 的日志。

## 历史可量化证据位置

- 当前验证清单：`docs/release/acceptance.json`
- 当前完整评测：`eval/reports/v1.1-full.json` / `.md`
- 真实 API：`eval/reports/v1.1-live/summary.json`
- 历史冻结基线：`eval/reports/day9-v0.6.json`（不是本轮结果）
- 浏览器脚本：`frontend/e2e/`；演示截图/录屏：本目录 `demo.png` / `demo.webm`
