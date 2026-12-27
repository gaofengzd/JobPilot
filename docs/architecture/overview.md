# 工作台七轮优化后的调用关系

- Vue 通过 `/library/runs/instant` 与 `/library/runs` 调用 FastAPI。默认 JSON，携带 `Accept: text/event-stream` 可接收 progress、result 或 error。流建立后的错误由事件表达。日志与最终报告按请求编号关联。
- 路由处理存档与快照，`app/services/analysis.py` 统一组装原始 JD、当前简历和用户偏好，LangGraph 负责节点与条件路由。每批最多 JOB_WORKERS 个抽取任务并发，按原序汇总，向量计算在模型锁内复用。
- Python 计算评分、条件和批量统计。工作台关闭学习分支，按需解释术语、生成简历建议。即时详情通过临时令牌复用报告，存档详情只向 run_details 写差异，兼容旧完整报告。
- `/library/materials` 支持列出、增加和按 ID 删除。POST `/library/materials/search` 接收 skill 与可选 context。检索只使用独立的本地材料表，返回来源、片段编号、起始行和原文。不会更新候选人画像。
- 详见 ADR-076 至 ADR-082。下文保留初始架构记录。

## v1.1 历史交付入口（2026-11-27）

- 开发：Vite 5173 → FastAPI；发布：FastAPI 同源托管 Vue 静态文件，只暴露一个端口。
- `/agent/run` 接收 JSON 文本；`/agent/run-file` 接收 multipart file/payload，内存解析为 ResumeDocument 后复用同一 Graph，保留 PDF 页/行。
- 前端请求使用不可变输入快照；类型从 Pydantic 生成；报告和详情只在内存中保留，显式下载保存。
- API 请求编号通过 ContextVar 串联模型/检索/Graph 日志，并返回 X-Request-ID。默认不记录原文预览。
- 模型、知识库和 FAISS 按进程延迟初始化并复用，初始化互斥；没有数据库、任务队列或开放多 Agent 循环。
- Docker 多阶段构建前端，使用 Linux CPU Torch 与只读模型挂载；requirements 来源为带 index 的 uv export。

以下为历史架构说明；发生冲突时以上述当前入口、开发文档覆盖决策及 decisions.md 为准。

# JobPilot v1.0 Architecture

```mermaid
flowchart TD
    UI[Vue 3 + TypeScript UI :5173] -->|HTTP JSON| API[FastAPI API :8000]
    API --> INPUT[Pydantic input contracts]
    INPUT --> GRAPH[LangGraph workflow]
    GRAPH --> AGENTS[Parser / Gap / Advice / Reflection]
    GRAPH --> BUSINESS[Deterministic matching and batch statistics]
    GRAPH --> TOOLS[Thin tools]
    TOOLS --> RAG[Local BGE + FAISS retrieval]
    AGENTS --> LLM[GLM-4.7 via OpenAI-compatible SDK]
    GRAPH --> REPORT[FinalReport]
    REPORT --> API
    API --> UI
```

The UI only collects input and renders `FinalReport`. Parsing, matching, scoring,
grounding, retrieval, and reflection remain in the backend. Python owns all
deterministic calculations; the LLM extracts structured data and requests the
bounded retrieval tool when the selected job has skill gaps.

The API service lazily constructs shared model and workflow dependencies. Each
request creates a fresh `JobPilotState`, so candidate, job, and report data do
not cross request boundaries. `/health` is transport-only and does not load a
model or the vector index.

The v1.0 boundary excludes crawling, automatic applications, email actions,
persistent human-in-the-loop, queues, authentication, and multi-agent
orchestration. Those are Future Work and are not required to run this demo.
