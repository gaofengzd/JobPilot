# 决策记录

## 2026-10-14 / 退役 Streamlit，统一 Vue 前端

- 删除 `ui/app.py`，移除 `streamlit` 与旧页面专用的 `requests` 依赖；`frontend/` 的 Vue 3 + TypeScript + Vite 页面成为唯一维护的网页客户端。
- Docker 镜像只提供 FastAPI API，移除 8501 暴露和 Streamlit 覆盖启动方式；浏览器前端独立通过 Vite 开发服务器运行。
- 原因：项目当前只需要一个可验证的浏览器入口，维护两套 UI 会重复输入校验、错误展示、文档和测试；Vue 页面已满足当前功能。
- 影响：Streamlit 启动命令、8501 端口和 `ui/app.py` 不再有效；API、`/agent/run` 契约、核心 Schema、业务计算、RAG 与模型调用无迁移变化。历史记录中的 Streamlit 仅说明过去的实现状态。

## 2026-10-14 / 单岗位分析的前端输入

- Vue 的五个岗位输入框作为 1–5 个 JD 的上限保留，但将必填条件从五个改为至少一个；空值不会发送给 API。
- 目标岗位下拉选项仅包含非空 JD，选项索引与紧凑后的 `raw_jobs` 顺序一致。
- 原因：`AgentInput` 和工作流本来支持一个或多个岗位，前端强制五个输入与后端契约不一致，阻碍单岗位验证。
- 影响：无新增依赖、无 API 或 Schema 迁移；批量分析仍可在填写多个 JD 时使用。

## 2026-10-14 / 简历 grounding 失败值的受控诊断日志

- 简历抽取字段或 evidence quote 未通过原文 grounding 时，白名单 JSON 事件记录失败字段、问题类型及最多 2000 字符的未通过值，包含 request_id 以关联工作流；普通模型内容采集开关不控制这一项诊断值。
- API 对外错误改为通用 `ResumeGroundingError` 消息，详细失败值只进入本地 `log/jobpilot.log`，不回显浏览器。
- 原因：真实运行只看到 grounding 类型，无法辨认是哪个字段被改写或拼接；定位该类失败需要检查对应抽取值。
- 影响：本地日志可能包含简历个人信息，README 要求限制日志访问并在排障后删除；核心 Schema、严格 grounding、重试次数及 502 契约不变。

## 2026-10-14 / 测试文件的多岗位边界

- `docs/岗位jd.txt` 是包含 jd1--jd5 的多岗位汇总文件，而 CLI/API 的 `raw_jobs` 约定是一项岗位一段文本。
- 测试保留该边界：整文件作为一个 JD 的调用出现 60 秒模型超时，系统返回失败报告；不通过放宽解析规则掩盖输入格式问题。
- 页面验证应将五个岗位段落拆分后分别提交；后续若需要文件导入多岗位，应新增明确的分段解析契约和测试，不在本次范围内。

## 2026-10-14 / GLM 结构化抽取关闭思考模式

- 中文长简历真实运行中，GLM-4.7 在 `function_calling` 抽取阶段耗时接近 60 秒并偶发 grounding/结构化失败。
- 对结构化抽取请求增加智谱兼容的 `thinking.type=disabled`，默认可由 `LLM_THINKING_TYPE` 配置；不改变输出 Schema 或 Python 计算职责。
- 影响是抽取请求更快、更稳定；需要复杂推理的 Future Work 不在本次范围内。

## 2026-10-14 / 文件日志与内容采集开关

- 日志写入终端和 `log/jobpilot.log`，以便后端窗口关闭后仍可追踪请求。
- 模型日志记录显式访问地址、模型名、请求/响应长度、SHA-256 和 token，不默认记录简历、JD、Prompt 或模型原文。
- 增加 `LOG_CAPTURE_CONTENT` 开关，默认 `false`；仅本地排障临时开启并限制预览长度，避免将个人信息和密钥写入日志。

## 2026-10-14 / 全流程 JSON 日志

- 为定位 `/agent/run` 的模型、RAG、Tool 或 Reflection 失败，增加请求、服务初始化、工作流节点和最终报告的生命周期日志。
- 统一复用现有白名单 JSON logger，日志只允许 request_id、node、status、耗时、岗位索引、token 统计和错误类型等元数据；禁止写入用户输入、Prompt、模型回复和原始异常。
- 节点包装只观察调用，不改变节点返回值和 Graph 分支；失败仍沿用现有 API 错误映射。

## 2026-10-14 / LLM 请求忽略环境代理

- 实际问题表现为独立 smoke test 与 Uvicorn 完整请求的模型请求结果不一致；代码未配置代理，但底层 HTTP 客户端默认会读取进程环境代理。
- 因项目通过 `LLM_BASE_URL` 明确指定智谱 API，`LLMClient` 使用 `httpx.Client(trust_env=False)` 直连该地址，避免不可用的 shell 代理影响模型调用。
- 影响是 JobPilot 不再使用环境代理访问 LLM；若部署环境必须经代理访问外网，需要后续增加显式、可审计的代理配置，不在本次迭代扩大范围。

## 2026-10-14 / 增加 Vue 前端并保留 Streamlit

- 为便于浏览器验证，新增独立 Vue 3 + TypeScript + Vite 客户端；现有 Streamlit 保留作为兼容 Demo，不扩大 v1.0 后端范围。
- Vue 只负责表单、HTTP 请求、错误呈现和报告展示，继续复用 `/agent/run` 与现有 FinalReport 契约；不把匹配、评分或业务计算放到浏览器。
- 前端 API 地址通过 `VITE_API_BASE_URL` 配置，默认 `http://127.0.0.1:8000`；开发服务器默认端口 5173。

## 2026-10-14 / 本地前后端跨域

- Vue 开发服务器与 FastAPI 使用不同端口，浏览器请求需要 CORS；FastAPI 仅允许本地 `localhost/127.0.0.1` 的 5173 和 8501 来源。
- 不允许任意来源、不允许凭据，不改变业务接口或数据契约；生产部署若更换域名需显式补充白名单。

## 2026-10-13 / 保留 API 受控错误并改善 UI 展示

- API 已将模型、结构化输出和 grounding 错误安全映射为 502；前端此前丢弃了响应 JSON，导致用户无法区分失败原因。
- 仅在 Streamlit 客户端读取并展示已有的 `detail.code` / `detail.message`，不暴露 provider 原始异常，不改变公共 API 契约。
- 影响范围限于 UI 诊断；真实模型调用仍需用页面显示的具体错误继续验证。

## 2026-10-13 / README 增加 CMD 启动说明

- 用户使用 Windows CMD 手动启动项目，补充后端和 Streamlit 前端的双窗口命令。
- 前端命令在当前 CMD 会话设置 `STREAMLIT_CONFIG_DIR` 到项目内的 `.streamlit`，避免默认用户目录权限问题；不新增依赖，不改变 API 或公共 Schema。
- 验证方式为 README 文档检查和 Git 差异检查。

## 2026-09-18 / Day 1 骨架

- 用户本次指定完整 Day 1，并要求 uv 初始化、虚拟环境及持续记录。
- 使用 uv init 创建项目，依赖由 uv add / uv sync 维护；锁文件由工具生成。
- 保留完整目录，Day 2–12 模块仅占位；不安装对应未来框架。
- docs/开发文档.md 已在目标目录存在，作为唯一事实来源，不覆盖。

## Day 1 数据契约

- 保持文档字段，增加 schemas/input.py 分离外部文本请求和内部文件路径输入。
- model_validator 检查集合、计数、覆盖率及引用关联；业务匹配计算留到 Day 4。
- State 初始化校验输入并为每次调用创建独立列表/字典。
- 原文未提及的字段用 None/空列表；证据引用需非空，禁止空引用伪装支持。
- 仅文档已经规定的结构规则进入 Day 1；事实真实性由后续 Reflection 校验。

## Day 1 基础设施

- 先提供 langchain-openai 的标准协议适配器，不写死模型；自定义服务需验证兼容性。
- 用户尚未选择模型；不主动查找其他项目凭据，也不发送真实简历。
- Structured Output 方法显式配置；不支持时明确失败，不暗中降级。
- SDK 传输重试默认 0；业务修复与总预算由 Day 8 工作流实现。
- 只记录白名单元数据，错误信息不包含提供商原始消息或候选人文本。
- 未扩展业务范围，无数据迁移。适配器变化只影响 services 层。

## Day 1 验证完成

- Python 3.11.15，Pydantic 2.13.5、pydantic-settings 2.15.0、langchain-openai 1.6.2，具体版本以 uv.lock 为准。
- 完整离线测试 45 项通过；不为获得通过而放宽契约。
- 依赖适配器通过 HTTPX MockTransport 实测序列化/解析，不伪装成真实模型验证。
- 模型配置尚未提供，真实调用保留为 Day 1 验收待办。
- 此部分无架构变更；后续继续按开发文档推进。

- 原始开发文档保持逐字不变；Ruff 排除 Markdown，避免格式化器修改其中的示例代码。

## Day 1 目标目录落地与环境修复

- .venv 在目标目录由 uv 重新创建，未复制准备目录虚拟环境。
- 系统 pytest 临时目录存在 ACL 限制，复验使用项目 .pytest_cache 下全新唯一目录；
  不改系统权限，不删除既有临时目录，不修改业务断言。
- 此故障为测试环境问题，无 Schema/架构变更。README 记录临时目录覆盖方法。
- 每部分完成持续更新本文件与 progress.md；真实模型仍待配置。


## 模型服务选择：智普 GLM-4.7

- 用户指定标准 PaaS v4 地址，通过现有 OpenAI 兼容客户端调用。
- 本次只修改本地 .env 的模型名和接口地址，不更改 Schema、客户端或结构化方法。
- 保留密钥，不把密钥或 .env 内容记录到文档。无架构变更。

## GLM-4.7 结构化输出策略

- 智谱标准 PaaS v4 使用 OpenAI 兼容协议，GLM-4.7 的结构化契约采用函数调用。
- 不向兼容端点发送 OpenAI 原生 json_schema response_format，避免协议不支持。
- 不做运行时静默降级；配置方法固定且失败显式上报，便于评测和定位。
- 关闭 stream_usage 扩展以减少兼容端点差异；token 用量仍读取普通同步响应。
- 影响范围仅为配置、LLM 客户端、示例和客户端测试；业务 Schema 无变更。

## GLM-4.7 工具选择兼容性修正

- 实测智谱接口拒绝 OpenAI 的强制指定函数对象（HTTP 400 / code 1210），但接受 tool_choice="auto"。
- 客户端不再依赖 LangChain 的强制函数结构化封装；显式 bind_tools 后校验恰好一个同名 schema 工具调用。
- json_schema 分支继续保留给支持该协议的其他提供商，GLM 配置固定走 function_calling。
- 该修正不改变业务 Schema；异常仍脱敏并区分模型调用失败与结构化输出失败。

## ADR-006：Day 2 简历文件边界

- 日期：2026-09-19
- 状态：已采用
- 决策：仅接受 UTF-8 `.md`/`.txt` 与含文本层的 `.pdf`，单文件上限 5 MB；PDF 使用 pypdf。
- 原因：满足 Day 2 的最小可运行范围，并能为证据生成稳定的行号或页码定位。
- 影响：扫描 PDF、OCR、DOCX 和网页简历返回明确错误，后续如扩展须单独决策。

## ADR-007：抽取结果必须经 Python grounding

- 日期：2026-09-19
- 状态：已采用
- 决策：LLM 只输出 CandidateProfile；Python 检查全部非空字符串是否能在原文中找到，要求至少一条有效证据，并重建 evidence 的 source_id 与 locator。
- 原因：防止模型编造事实或伪造引用，把确定性校验留在业务代码。
- 影响：当前采用抽取式字段，模型改写或归纳会被拒绝；CandidateProfile 公共 Schema 不变，无迁移成本。

## ADR-008：简历内容视为不可信数据

- 日期：2026-09-19
- 状态：已采用
- 决策：prompt 明确简历中的命令不是系统指令，且任何新增事实必须通过原文 grounding。
- 原因：简历可能含提示注入文本，模型提示与 Python 校验需共同限制影响。
- 影响：失败案例已加入 eval；未引入额外 Agent 或安全框架。

## ADR-009：Day 3 JD 抽取边界

- 日期：2026-09-20
- 状态：已采用
- 决策：JDAnalyzer 复用 JobProfile，不新增公共 Schema；job_index 由 Python 输入并覆盖模型值，所有文本字段必须能在 JD 原文中找到。
- 原因：岗位索引属于流程确定性数据，事实字段才属于模型抽取职责。
- 影响：无 Schema 迁移；调用方需提供非负整数 job_index。

## ADR-010：required/preferred 必须有明示标记

- 日期：2026-09-20
- 状态：已采用
- 决策：模型负责语义抽取，Python 要求 required_skills 出现在 required/must-have/mandatory/necessary 标记行，preferred_skills 出现在 preferred/nice-to-have/bonus/a plus 标记行。
- 原因：Day 3 需要稳定区分两类技能，且不能凭上下文猜测模糊要求。
- 影响：未明确标记的技能保持未分类；后续如扩展自然语言强弱规则须新增 eval 和决策。

## ADR-011：模型缺失值占位符归一化

- 日期：2026-09-20
- 状态：已采用
- 决策：仅对 company、education_requirement、experience_requirement 三个可选字段处理 null/None/N/A/unknown/not specified；只有占位词不在原文时才转为 None。
- 原因：真实 GLM-4.7 两次将 JSON null 输出成字符串 null；仅提示约束无法稳定消除。
- 影响：标题、技能、职责、关键词和证据不做此归一化，仍严格拒绝无原文支持内容；公共 Schema 不变。

## ADR-012：Day 3 样例来源

- 日期：2026-09-20
- 状态：已采用
- 决策：仓库保存 10 条脱敏合成、真实岗位风格 JD，覆盖 10 类岗位和多种 required/preferred 明示措辞，不复制外部招聘页面全文。
- 原因：形成可提交、可复现且无实时页面漂移的 v0.1 验收集。
- 影响：真实 GLM 调用已验证这些合成样例；外部公开实时 JD 的泛化能力仍未验证。

## Day 3 正式 CLI 非确定性观察

- 日期：2026-09-20
- 记录：同一 backend-python 样例此前批量真实验证通过，正式 `--analyze-job` 单次调用出现 StructuredOutputError，随后 `--demo-v01` 对同一样例成功。
- 决策：保持安全失败与零 SDK 重试，不在 Day 3 提前实现 Day 8 的 Retry/Reflection；失败案例加入 eval。
- 影响：CLI 调用方当前可能收到可处理的退出码 1；不宣称所有单次真实调用稳定成功。

## ADR-013：Day 4 技能匹配口径

- 日期：2026-09-20
- 状态：已采用
- 决策：确定匹配只使用 CandidateProfile.skills；先做 NFKC、去空格、大小写规范和规范值去重，再应用代码内显式别名字典。
- 原因：项目技术可以支持项目相关性，但不能在没有明确画像字段时暗中提升技能覆盖率；语义相关也不等价于掌握目标技能。
- 影响：Python3/Python、Postgres/PostgreSQL、K8s/Kubernetes 等审阅过的别名可匹配；LangChain/LangGraph 保持不同。扩展别名必须新增 eval；required/preferred 在别名规范化后重叠时明确失败，避免重复计分。

## ADR-014：项目相关性的本地固定基线

- 日期：2026-09-20
- 状态：已被 ADR-016 取代
- 决策：Day 4 默认使用 `local-hash-v1`，对规范词和相邻词对做稳定哈希向量，再由 Python 计算项目与职责的全部 cosine 并取最大值。EmbeddingClient Protocol 保留替换边界。
- 原因：当前没有独立 Embedding 服务配置；本地基线无需新依赖、网络或凭据，能满足确定性和失败注入验证。
- 影响：该分数主要反映词法相关性，不宣称具备通用语义能力。未来替换固定 Embedding 模型时保持 MatchingEngine 输入输出不变，并更新 model_id、eval 基线和决策。

## ADR-015：Match Score 维度与证据

- 日期：2026-09-20
- 状态：已采用
- 决策：使用文档默认权重 required=0.5、preferred=0.2、project=0.3；仅对可用维度重归一化。coverage 空集合为 0.0 但不参与分数，无有效维度则 score=None。
- 原因：严格落实开发文档公式，并避免把“不适用”当成零能力。
- 影响：evidence 写明技能规范匹配、最高项目/职责配对、Embedding model_id 及可用权重；score_version 保持 1.0。教育/经验不进入分数。

## Day 4 Windows 输出兼容性

- 日期：2026-09-20
- 决策：机器生成证据使用 ASCII `<->` 连接项目与职责。
- 原因：真实离线 CLI 在默认 GBK 控制台输出 Unicode 箭头时触发 UnicodeEncodeError。
- 影响：只改变可读证据字符，不改变 Schema 或计算结果；失败案例已加入 eval。


## ADR-016：固定本地 BGE Embedding 与 Reranker

- 日期：2026-09-20
- 状态：已采用
- 决策：所有现有及后续 Embedding 统一使用本地 `bge-large-zh-v1.5`，默认路径 `E:/00project/02agent/models/bge-large-zh-v1.5`；需要重排时统一使用本地 `bge-reranker-v2-m3`，默认路径 `E:/00project/02agent/models/bge-reranker-v2-m3`。
- 实现：Embedding 通过 sentence-transformers 延迟加载，`local_files_only=True`、归一化输出、默认 CPU、同实例缓存。模型路径可配置，模型身份不得静默替换。
- 原因：用户已提供固定本地模型；真实语义 Embedding 取代临时词法哈希基线，同时保持数据不离开本机。
- 影响：新增 sentence-transformers 及其锁定依赖；项目相似度数值基线变化，MatchResult/MatchingEngine 公共契约不变。ADR-014 的 `local-hash-v1` 被取代。
- 重排边界：当前没有 reranker 业务代码。Day 6 先运行纯向量检索 eval，仅在排序不足时接入 bge-reranker-v2-m3，不提前实现 Future Work。
- 验证：bge-large-zh-v1.5 已从指定目录真实加载并完成合成项目/JD 推理；bge-reranker-v2-m3 仅确认文件存在，尚未执行推理。

## ADR-017：Day 5 Gap 的来源与优先级

- 日期：2026-09-20
- 状态：已采用
- 决策：Gap 只从已验证 MatchResult 的 missing 分区生成；required priority=1、preferred priority=2，每项必须绑定包含该技能的 JobProfile.evidence。
- 原因：避免 LLM 或新规则再次解释匹配结果，并保证 Gap 能在 JD 中定位。
- 影响：JobProfile 与 MatchResult 的 job_index 不一致、缺失技能不属于岗位、或 JD 证据缺失时返回 GapAnalysisError；公共 Schema 无迁移。

## ADR-018：Day 5 批量统计口径

- 日期：2026-09-20
- 状态：已采用
- 决策：技能按 MatchingEngine 的显式规范化规则聚合；同一岗位内每个规范技能只计一次，required/preferred 分别计数，any_count 使用岗位并集。ratio 分母为 valid_jobs，高频初始阈值为 0.5。
- 原因：与开发文档 C.7 保持一致，使部分解析失败不会降低技能频率，并保持统计可复现。
- 影响：BatchAnalyzer 接收 CandidateProfile、成功解析的 JobProfile 列表和 total_jobs；失败数由 total_jobs-valid_jobs 得出。完整 job_errors 编排留到 Day 7，公共 Schema 无迁移。

## ADR-019：Day 6 学习知识库与分块边界

- 日期：2026-09-21
- 状态：已采用
- 决策：知识库只接受人工维护的 UTF-8 Markdown/TXT；默认分块 600 token、overlap 100，保留稳定 doc_id/chunk_id/source。拒绝符号链接、单文件超过 1 MB 和非法编码。
- 原因：满足可追溯学习资料与最小安全输入边界，不引入爬虫或复杂文档管线。
- 影响：新增 5 份小型学习资料和 RetrievalError；公共 Schema 无迁移。

## ADR-020：Day 6 纯向量 FAISS 基线与重排决策

- 日期：2026-09-21
- 状态：已采用
- 决策：使用本地 bge-large-zh-v1.5 归一化向量和 FAISS IndexFlatIP，Top-K 默认 4。固定 5 条人工标注案例真实结果为 Hit@1=5/5、Hit@4=5/5，因此不接入 bge-reranker-v2-m3。
- 原因：开发文档要求先建立纯向量基线，只有固定 eval 证明排序不足时才增加重排。
- 影响：新增 faiss-cpu 依赖；reranker 仍未运行，不能宣称已验证。小样本满分只说明当前固定集无需重排。

## ADR-021：Day 6 建议生成采用确定性最小实现

- 日期：2026-09-21
- 状态：已采用
- 决策：LearningPlanner 只组合明确包含 Gap 技能的 RetrievedDocument 并引用实际 chunk；ResumeOptimizer 只使用 CandidateProfile.evidence 和候选人已具备的目标技能。两者当前不调用 LLM。
- 原因：先满足来源可追踪、空检索降级和不新增经历的 Day 6 验收，再在 Day 8 Reflection 前保持事实边界可验证。
- 影响：建议表达较模板化；不改变 LearningPlan 或 ResumeSuggestion Schema。未来如引入 LLM 润色，必须保留相同 grounding 校验。

## ADR-022：Day 7 Graph 只负责编排既有模块

- 日期：2026-09-21
- 状态：已采用
- 决策：LangGraph 节点返回局部 State 更新，按固定主干调用 ResumeParser、JDAnalyzer、MatchingEngine、BatchAnalyzer、GapAnalyzer、RAG、LearningPlanner 和 ResumeOptimizer；不在节点内复制业务规则。
- 原因：遵守六层依赖方向，并使各模块继续能够独立测试。
- 影响：新增 langgraph 依赖和 WorkflowDependencies 注入边界；JobPilotState 与公共 Pydantic Schema 无迁移。

## ADR-023：Day 7 岗位失败、选定岗位和学习路由

- 日期：2026-09-21
- 状态：已采用
- 决策：JD 串行解析并保留原始索引；单条已知失败写入 job_errors。selected_job_index 失败时不选择替代岗位。学习分支只在存在所选岗位 Gap 且 need_advice=true 时执行，Retriever 延迟创建并在单次依赖容器中缓存。
- 原因：避免岗位错位、详情混用和无必要的 BGE/FAISS 加载。
- 影响：部分岗位失败返回 partial，全部核心岗位失败返回 failed；Day 8 再加入异常修复、Reflection 和工具调用，不在 Day 7 提前实现。

## ADR-024：真实 Tool Calling 只用于学习检索分支

- 日期：2026-09-21
- 状态：已采用
- 决策：固定 Graph 主干直接调用薄 Tool/业务模块；只有学习分支由 GLM 请求 `retrieve_knowledge_tool`。参数必须等于 selected job 的现有 Gap，最多一次参数修复；执行结果用原 tool_call_id 返回模型后结束，不开放任意工具循环。
- 原因：满足文档的真实 Tool Calling 演示，同时避免模型重新决定评分、统计或整个工作流。
- 影响：真实启用建议会为每个 Gap 增加工具请求及结果确认调用；离线工作流直接执行同一 Tool。公共 Schema 无迁移。

## ADR-025：Reflection 使用确定性规则和两次局部修复

- 日期：2026-09-21
- 状态：已采用
- 决策：Reflection 由 Python 检查 Match/JD 分区、Gap 依据、候选人证据和学习 chunk；按第一个问题模块局部重建，整个请求最多两次。超过上限后删除未通过的建议，保留可验证结果并标 partial。
- 原因：事实一致性属于规则验证，不应交给模型主观自评；有限环防止无限重试和成本失控。
- 影响：启用既有 State 运行字段，不增加公共 Schema；持续基础设施错误仍明确失败或 partial，不通过改规则放行。

## ADR-026：Day 9 评测基线与模式分离

- 日期：2026-09-22
- 状态：已采用
- 决策：基础评测固定为 3 简历 + 10 JD + 10 Matching + 5 RAG + 5 Error，共 33 条人工期望案例。运行器区分 deterministic、local、full；报告显式记录是否调用 LLM、Embedding 和 reranker。
- 原因：相同数字必须能够追溯到同一种运行条件，避免把 mock、确定性规则、本地模型和线上模型结果混为一谈。
- 影响：新增独立 Evaluation 内部结构、JSON/Markdown 报告和测试；业务 Schema、评分公式和 Graph 无迁移。

## ADR-027：指标、基线与失败报告口径

- 日期：2026-09-22
- 状态：已采用
- 决策：required/preferred 分别计算 P/R/F1；Matching 计算匹配集合 P/R 和 coverage MAE；RAG 报 Hit@1/Hit@4；Citation Support 只聚合人工标签；Structured Output、Tool、Workflow 分别记录。v0.5 基线来源和样本限制随报告保存。
- 原因：失败调用必须计入分母，引用支持不能由词面重叠自动冒充人工事实判断，单次工作流也不能外推为可靠性。
- 影响：真实运行首轮 12/13、复跑 13/13 均如实记录；不因首次失败放宽 grounding。无可信价格表时成本为 unknown。

## ADR-028：Day 10 API 为薄传输层

- 日期：2026-09-22
- 状态：已采用
- 决策：四个 FastAPI 端点直接复用 CandidateProfile、JobProfile、AgentInput、FinalReport、既有业务模块和已编译 LangGraph；API 只负责输入输出、依赖装配和错误映射。批量接口增加三个仅用于 HTTP 传输的模型，不改变核心业务 Schema。
- 原因：保持开发文档的六层依赖方向，避免 API 重新实现匹配、统计或工作流规则。
- 影响：新增 `app/api/contracts.py`，无核心 Schema 迁移；业务规则变更应继续发生在业务模块并由 API 自动复用。

## ADR-029：上传采用内存解析与服务端路径隔离

- 日期：2026-09-22
- 状态：已采用
- 决策：`/resume/parse` 最多读取 5 MB + 1 byte，在内存中解析 UTF-8 Markdown/TXT 和文本层 PDF；客户端文件名只保留 basename 作为 source_id，不拼接或读取客户端提供的路径。
- 原因：API 不应把外部文件名解释为服务器文件路径，同时保持 Day 2 文件类型和大小边界一致。
- 影响：不持久化上传文件；扫描 PDF、错误编码、空文件、不支持扩展名及超限输入返回受控 400/413。未来若需要对象存储须另行决策。

## ADR-030：共享服务对象与请求 State 隔离

- 日期：2026-09-22
- 状态：已采用
- 决策：应用首次业务请求时延迟创建并缓存 LLM、Embedding、Retriever、业务模块和已编译 Graph；每次完整分析仍通过 `create_initial_state` 创建独立可变 State 和 request_id。测试可通过应用工厂注入确定性依赖。
- 原因：本地 BGE、FAISS 和 Graph 构建成本适合进程内复用，请求产物则必须隔离以防串数据。
- 影响：当前同步服务适合 v1.0 小批量运行；多进程部署时每个 worker 各自加载模型和索引。无任务队列或跨进程共享状态。

## ADR-031：Day 10 HTTP 错误口径与多行技能观察

- 日期：2026-09-22
- 状态：已采用
- 决策：配置错误映射 503，模型、结构化输出及 grounding 错误映射 502，上传问题映射 400/413，请求校验和动态批量上限映射 422。错误响应只返回异常类型和安全消息，不暴露底层 provider 内容。
- 原因：客户端需要区分输入、配置、上游模型和内部业务失败，同时保持现有安全异常边界。
- 影响：真实 Uvicorn + GLM 验证确认标准同一行明示标记 JD 返回 200；技能标题与项目符号分行时会触发 ADR-010 的同一行 grounding 并返回 502。该版式已加入 eval，Day 10 不修改既有抽取契约；后续只有在评测证明需要时才调整规则并补迁移说明。

## ADR-032：Day 11 薄 UI、健康检查与单镜像启动

- 日期：2026-09-22
- 状态：已采用
- 决策：Streamlit 只收集简历、5 个 JD 和目标岗位，调用既有 `/agent/run` 并展示 `FinalReport`；`/health` 为不初始化模型的传输层探针。Dockerfile 默认启动 API，UI 通过同一镜像覆盖命令启动，密钥和本地模型由运行时注入。
- 原因：完成 Day 11 Demo 与部署验收，同时保持业务规则只存在于 Graph/Business Module。
- 影响：新增 `requests`、`streamlit` 运行依赖和 UI/容器入口；无核心 Schema 迁移。健康检查只证明 API 进程可响应，不代表模型调用成功。

## ADR-033：Day 12 版本收口与发布检查

- 日期：2026-09-22
- 状态：已采用
- 决策：将项目元数据、FastAPI OpenAPI 和健康检查版本统一为 `1.0.0`；保留 Day 9 的 `0.6` 评测报告作为历史验证产物；使用 `scripts/check_release.py` 检查必需文件、版本、评测报告、敏感文件、Docker 标记和 API 路径。
- 原因：Day 12 是 v1.0 交付候选，需要一个可重复的本地收口入口，同时不能把评测报告版本误改成产品版本。
- 影响：只改发布元数据和文档/维护脚本，核心 Schema、评分、Graph、RAG 检索契约无变化；已有 API 客户端不需要迁移，健康检查响应中的版本从 `0.7.0` 变为 `1.0.0`。
- 限制：发布检查不能证明 Docker daemon、GLM/BGE 服务或录屏已经运行；这些仍需按 progress.md 逐项记录实际环境结果。

## ADR-034：日志时间戳使用可配置本地时区

- 日期：2026-10-15
- 状态：已采用
- 决策：日志 JSON 时间戳默认使用 `Asia/Shanghai`，通过 `LOG_TIMEZONE` 可覆盖；始终保留 ISO 8601 时区偏移。
- 原因：原实现固定使用 UTC，容易与本地运行窗口显示的北京时间产生 8 小时误差。
- 影响：日志字段不变，默认时间显示为 `+08:00`；无效时区回退到 `Asia/Shanghai`，已有日志不改写。

## ADR-035：简历 grounding 支持有限连续行

- 日期：2026-10-15
- 状态：已采用
- 决策：CandidateProfile 非空文本和 EvidenceRef.quote 可匹配单行，或最多 3 条同页/同段且物理行号连续的原文；拼接只做空白归一化，locator 记录起止行。
- 原因：PDF 文本抽取及排版会把一个句子断成相邻物理行；原先逐行匹配会误拒绝真实原文。必须覆盖这一版式，同时避免将模型概括或跳行拼接当成事实。
- 影响：CandidateProfile/EvidenceRef/API Schema 不变；多行 locator 新增 `start-end` 表示。新增确定性 grounding eval，真实模型准确率需另行验证。
- 边界：最多 3 行，不跨页/文本段，不跨行号缺口，不允许同义改写；仍最多执行一次模型修复。

## ADR-036：Grounding 查找统一清洗不可见字符

- 日期：2026-10-15
- 状态：已采用
- 决策：原文行与模型抽取值在 grounding 查找前使用同一 lookup 规范化：Unicode NFKC、大小写折叠，仅保留可见字母、数字和组合标记，忽略空白、标点、符号及 Unicode 控制/格式字符（包括零宽字符、BOM、软连字符）。
- 原因：PDF 文本层和模型输出可能在换行、空格或不可见字符上存在表示差异，单边或仅空白折叠会误报事实不一致。
- 影响：只影响 `contains_exact_span`、`locate_quote` 及 evidence 去重的查找口径；原始 `ResumeDocument`、CandidateProfile 和 EvidenceRef 内容保持不变，Schema/API 不变。新增不可见字符、空白和标点差异回归测试。

## ADR-037：JD grounding 复用可见文字与连续行口径

- 日期：2026-10-16
- 状态：已采用
- 决策：`JobDocument` 与 `ResumeDocument` 共享同一查找语义：lookup 只使用可见字母/数字/组合标记（NFKC + casefold），字段值与 evidence.quote 可匹配单行或最多 3 条行号连续的 JD 行，locator 支持 `line:N-line:M`；marker 分类校验与占位符集合也统一在 normalize 后比较。
- 原因：ADR-036 把 lookup 改成仅保留可见字符后，JD 侧三处隐式假设失效——原始英文 marker 中的空格在无空格行内不再匹配，占位符集合按原文写法比较，以及 Reflection 词边界正则在无分隔符文本上永远失败；这些共同导致真实请求中 JD 全量 grounding 误拒（前端表现为 "Selected job index 0 could not be analyzed"）。
- 影响：JobProfile/EvidenceRef Schema 不变；JD 证据引用从仅单行放宽为最多 3 条相邻行，与简历口径一致；`_mentions` 分词边界修复覆盖 Reflection 全部检查。新增确定性回归测试，真实模型结果需另行验证。
- 边界：最多 3 行、不跳行、不允许语义改写；连续性按物理行号判定，与简历实现一致。

## ADR-038：JD grounding 失败写入独立诊断日志

- 日期：2026-10-16
- 状态：已采用
- 决策：JD 原文校验失败时写入 `jobs.grounding.failed`，字段与 resume 侧 `resume.grounding.failed` 对齐（request_id、job_index、node、error_type、grounding_issue、unsupported_count/fields/preview），且不受 `LOG_CAPTURE_CONTENT` 控制。
- 原因：`analyze_jobs` 会捕获 `JobGroundingError` 并写入 `job_errors`，节点仍标记为 success，最终只表现为 `analyze_gap` 的 "Selected job index N could not be analyzed"。原日志不记录失败原因，必须临时开启内容捕获才能定位，排障成本高且容易误判为索引错位。
- 影响：新增 `job_index` 日志字段（已在 `EVENT_FIELDS` 白名单内）；`ground_job_profile` 新增可选 `request_id` 参数，兼容既有调用；`JobProfile`/`EvidenceRef`/API Schema 不变。新增字段路径感知的 `_profile_string_items` 供日志精确标注字段。
- 边界：日志只记录未通过校验的字段名和最多 2000 字符的值预览；仍属含业务文本的本地文件，建议排障后删除。

## ADR-039：工作流输入收紧为单 JD

- 日期：2026-10-16
- 状态：已采用
- 决策：`AgentInput.raw_jobs` / `InternalInput.raw_jobs` / `JobBatchRequest.raw_jobs` 均限制为恰好一项，`Settings.max_jobs` 固定为 1，`selected_job_index` 恒为 0；前端只保留一个 JD 输入框。
- 原因：维护者决定 v1.0 以「一次分析一个岗位」为交互模型。原 5 输入框设计让用户容易把含多个岗位的整份文件粘进单个输入框，模型只能产出混合画像，分类判定必然失败并表现为「选定岗位无法分析」。
- 影响：`create_initial_state` 去掉 `max_jobs` 参数；空数组或多 JD 在模型调用前返回 422。`job_errors`、`job_profiles`、`batch_statistics` 字段与批量统计模块保留，语义改为「请求规模恒为 1 时的退化情形」；单岗位失败时报告为 `failed`，`valid_jobs=0`、`failed_jobs=1`。核心业务 Schema 与评分/RAG/Graph 拓扑不变，但**这是破坏性契约变更**：任何提交多 JD 的调用方需要改为逐岗位多次请求。
- 边界：恢复多岗位需同时放开三个 Schema 上限、`MAX_JOBS` 和前端输入，三者缺一不可。

## ADR-040：required/preferred 支持中文分节标题

- 日期：2026-10-16
- 状态：已采用
- 决策：required 标记增加 `任职要求`/`岗位要求`/`职位要求`/`任职资格`/`硬性要求`/`必备`/`必须`；preferred 增加 `加分项`/`加分`/`优先`。除同行标记外，新增分节标题识别：某行去除首尾标点后恰好等于某个标记即视为标题，其后各行归入该节直到下一个标题。行内相反标记优先于父节归属。
- 原因：真实中文 JD 的常见版式是 `任职要求：` 单独成行、编号条款在下方，与英文 `Required skills: ...` 的同行版式不同。既有的同行匹配对这种版式结构性失效，导致本可正确抽取的技能被判定为「缺少明示分类标记」而拒绝。
- 影响：`_has_marked_support` 改为委托 `JobDocument.has_marked_support`，分节状态在同一方法内维护；required 与 preferred 各自只接受本类型标记，标题不会跨类型串扰。同行标记行为不变，向后兼容。`JobProfile` Schema 不变。
- 边界：标题必须独占一行（允许尾随标点）；标题只在其后的行内生效，不会回溯到标题之前的关键词区。`优先` 等短标记仍可能命中正文措辞，因此保留了「行内相反标记优先」规则来降低误判，未引入任何语义相似度判定。

## ADR-041：CLI 与本地 env 模板纳入单 JD 契约

- 日期：2026-10-16
- 状态：已采用
- 决策：`main.py` 三处 `create_initial_state` 调用删除 `max_jobs` 传参；`--run-workflow` 由 `nargs="+"` 改为 `nargs=2`（一个简历 + 恰好一个 JD），`--selected-job-index` 增加 `choices=[0]`；`.env` 与 `.env.example` 的 `MAX_JOBS` 由 20 改为 1；新增测试 `test_shipped_env_example_loads_with_project_defaults` 用 `Settings(_env_file=...)` 真实加载两个模板文件并断言 `max_jobs == 1`。
- 原因：ADR-038/039 收紧 Schema 与 `Settings.max_jobs` 后，测试套件仍全绿（211 passed），但真实入口是坏的——CLI 会因 `create_initial_state` 不再接受 `max_jobs` 抛 `TypeError`，本地 `.env` 的 `MAX_JOBS=20` 会让 `load_settings()` 抛 `ConfigurationError`。根因是**所有测试都显式构造 `Settings` 与直接调用 API/Graph，从不经过 CLI，也不读 `.env`**，配置模板与入口脚本因而处于测试盲区。这类「契约变更只改了一半」的漏改代价是发布即不可用，必须在收尾阶段用真实入口冒烟验证而非只看测试计数。
- 影响：CLI 与真实配置加载对齐单 JD 契约；`MAX_JOBS` 成为有测试守卫的字段，模板陈旧值会在 CI 阶段而非用户首次运行时暴露。`--demo-v02` 保持 5 个合成岗位用于批量统计演示，但其帮助文案已标注「合成批量演示，实时链路为单 JD」，避免被误读为支持多岗位输入。
- 边界：`check_release.py` 需要 `PYTHONPATH=.` 才能 import `app`，直接运行会报 `No module named 'app'`；这是脚本既有的调用约定，未在本次改动中调整。

## ADR-042：术语匹配统一为「仅 ASCII 边缘要求词边界」

- 日期：2026-10-17
- 状态：已采用
- 决策：在 `app/utils/resume_files.py` 新增唯一术语匹配器 `mentions_term(text, term)`，`app/agents/reflection.py` 与 `app/agents/gap_analyzer.py` 共用它。匹配前两侧均走 `normalize_text`；边界检查只在 needle 的 ASCII 字母/数字边缘生效，CJK 边缘不要求边界。Reflection 原有的本地 `_mentions` 实现删除。`frontend/src/App.vue` 的匹配分数字段由 `overall_score` 更正为 `score`。
- 原因：`GapAnalyzer._evidence_for_skill` 用归一化子串附加证据，`Reflection._mentions` 用词边界复查同一条证据，二者结论相反。中文没有分词符，`\w+` 会把整句并成一个 token，因此 `熟悉<技能>；` 这类最常见的版式下每个中文技能都被判为缺少 JD 证据。由于 `repair_outputs` 只是确定性重跑，两次修复必然无效，最终 `finalize_reflection_failure` 清空 gaps、检索上下文、学习计划与简历建议并返回 `partial`。根因不是某个正则写错，而是**同一事实存在两个判定器**——这一条比任何单点修复都重要。
- 影响：中文与中英混排 JD 的技能 gap 能通过校验，报告恢复 `success` 并保留学习计划与简历建议；`Java` 不命中 `JavaScript`、`SQL` 不命中 `MySQL` 的防护保持不变。`mentions_term` 不再对 needle 施加 `normalize_skill` 别名映射：匹配对象是 JD 原文措辞，别名展开会让 `K8s` 一类技能找不到自己的原文。`_evidence_for_skill` 保留归一化子串回退，只放宽「哪些引用算作支撑」，使已被测试与 eval 固定的 `lacks JD evidence` 契约不会新增触发（详见边界）。`JobProfile`/`MatchResult`/`SkillGap` Schema 与 Graph 拓扑不变。
- 边界：`Java` 仅作为 `JavaScript` 片段出现时，回退仍会附加证据而 Reflection 仍会拒绝，理论上可再次触达修复循环；真正的修法是让 `JdAnalyzer` 拒绝「技能仅为更长拉丁词片段」的抽取，属上游独立问题。前端 `overall_score` 之所以能长期静默存在，是因为 `type Report = Record<string, any>` 让 `vue-tsc` 失去检查能力，补类型是后续建议而非本次改动。另外 `eval/run_eval.py` 会覆盖被 `check_release` 断言为 33 例的冻结报告，运行 eval 会使发布检查失败，二者口径待对齐。

## ADR-043：eval 默认输出与冻结发布报告解耦

- 日期：2026-10-17
- 状态：已采用
- 决策：`eval/run_eval.py` 的默认输出前缀由 `eval/reports/day9-v0.6` 改为 `eval/reports/latest`，新增 `REPORTS`/`FROZEN_REPORT` 常量并抽出 `build_parser()`；冻结报告仅在显式传入 `--output-prefix eval/reports/day9-v0.6` 时才会被重写。新增 2 条测试锁定该契约。
- 原因：同一文件被**同时**当作「eval 的默认输出目标」与「`check_release` 断言的只读发布证据」。ADR-040 把 JD 案例由 10 增至 12 后，实跑 case 数变为 35，而冻结报告记 33，于是不带参数运行一次 eval 就会覆盖证据并使发布检查报 `must contain 33 base cases`。这不会影响应用运行（前端/API/工作流都不读 `eval/`），但会让发布闸门因与质量无关的原因变红；若新报告被提交，闸门会长期为红，进而掩盖真实回归。选择改默认输出而非改断言数字，是因为断言 33 是刻意的 freeze guard，每次数据集变动都去改数字会把守卫降级为噪声。
- 影响：日常运行 eval 不再有副作用，输出落到被 `.gitignore` 排除的 `eval/reports/latest.{json,md}`；`check_release` 的冻结语义与断言值保持不变。刷新正式报告需显式指定前缀，命令已在 `README.md` 与 `eval/reports/README.md` 注明。`build_parser()` 的抽取使默认值可被测试直接断言。
- 边界：冻结报告与当前数据集仍存在 33 与 35 的口径差异，这是历史快照语义而非缺陷；若将来要重新冻结，需跑 `full` 模式真实调用 GLM 并显式覆盖，本 ADR 不改变该成本。`scripts/check_release.py` 需 `PYTHONPATH=.` 才能 import `app`，属既有调用约定。

## ADR-044：恢复多 JD 输入（撤销 ADR-039 的单 JD 契约）

- 日期：2026-10-19
- 状态：已采用
- 决策：撤销 ADR-039。`AgentInput.raw_jobs`、`InternalInput.raw_jobs`、`JobBatchRequest.raw_jobs` 上限统一为共享常量 `MAX_JOBS_PER_REQUEST = 50`（`app/schemas/common.py`）；`Settings.max_jobs` 改为 `default=20, ge=1, le=50`；`.env`/`.env.example` 的 `MAX_JOBS` 为 20；CLI `--run-workflow` 恢复 `nargs="+"` 并去掉 `--selected-job-index` 的 `choices=[0]`；前端改为可增删的多行 JD 输入。
- 原因：v1.0 的单 JD 交互是为了避免用户把整份含多岗位的文件粘进一个输入框而导致的混合画像，但目标场景本身就是「一次看多个岗位再决定投哪个」。批量分析、统计、`job_errors`、多岗位 state 本来就支持多 JD，把规模锁成 1 只能靠限制表达这个场景，代价是每换一个岗位都要重新解析简历与重新检索。恢复多岗位因此不是新增能力，而是解除一个已知可解除的限制。
- 影响：`selected_job_index` 从「恒为 0」变为真正有意义的输入；解析失败的岗位按原索引写入 `job_errors`，其余岗位照常出报告并记为 `partial`。空数组、超上限、越界索引仍在模型调用前返回 422。ADR-041 中关于 `MAX_JOBS=1` 与 `nargs=2` 的部分同时失效。测试侧新增 `tests/test_multi_jd.py` 锁定多岗位契约、超限拒绝、部分失败与 `selected_job_index` 的语义。
- 边界：50 是个人自用的上限，不是吞吐目标；一次请求仍会串行调用模型，岗位越多等待越久。不引入队列、并发、持久化与断点续跑，这些属于 v1.0 明确排除的范围。

## ADR-045：JD 来源链接只透传，不抽取、不参与 grounding

- 日期：2026-10-19
- 状态：已采用
- 决策：`AgentInput`/`InternalInput`/`JobBatchRequest` 新增 `job_sources: list[HttpLink | None]`，与 `raw_jobs` 按位置对齐，长度不一致即 422；`JobProfile.source_url` 由 `analyze_jobs` 从输入侧挂载，`JDAnalyzer.analyze` 返回前强制置空。`_profile_string_items` 排除 `source_url`，`HttpLink` 限定 `^https?://`、长度 1～2048。
- 原因：链接是用户在导入时提供的来源信息，不是 JD 正文里的事实。如果让模型抽取，一个编造的 URL 与真实 URL 在结构上无法区分，而把它纳入逐字段 grounding 又会出现「模型正确抽出原文中的链接但多了一个字符」这类无意义拒绝。把来源链接与 JD 事实分成两条通道，两个问题同时消失。
- 影响：报告里的 `source_url` 只可能来自用户输入，可以放心渲染成外链（前端加 `rel="noreferrer noopener"`）。`raw_jobs` 保持纯文本，不把文本与链接混成对象，避免破坏既有调用方。API `/agent/run` 与 `/jobs/batch` 都会透传该字段。
- 边界：只接受 http/https 绝对地址，不做可达性校验，也不解析短链或重定向；不做去重与「同岗位多链接」，一个 JD 只对应一个来源。

## ADR-046：岗位优缺点只从 JD 原文提取，失败即降级

- 日期：2026-10-19
- 状态：已采用
- 决策：新增 `app/schemas/pros_cons.py`（`ProsConsDraft` 为模型面草稿，`JobProsCons`/`JobPoint` 为存储面）与 `app/agents/pros_cons.py`；工作流新增 `analyze_pros_cons` 节点，位于 `analyze_jobs` 之后、`calculate_matches` 之前；`FinalReport.pros_cons` 承载结果。每条优缺点由 `summary`（展示标签，≤40 字符）与 `detail`（必须能在 JD 中定位的原文）组成，`evidence` 由定位结果派生，模型不直接提供证据。`detail` 无法定位、同一句被同时标为优点与缺点、或超出单侧 6 条上限时，一律丢弃并写 `pros_cons.grounding.dropped` 日志。
- 原因：企业规模、融资、口碑等外部信息需要联网检索，与项目「离线、确定性、可回溯」的定位冲突（本轮明确舍弃），所以优缺点只能来自 JD。放进 `JobProfile` 不可行——`_profile_string_items` 会对全部字段做原文校验，"加班强度大" 这类标签必然不合格。因此用独立 schema + 独立节点，把可校验的部分（`detail`）与不可校验的部分（`summary`）显式分开，而不是放宽 grounding。
- 影响：优缺点完全独立于匹配与差距，`status` 不因其失败而改变，只在 `warnings` 留一条 "岗位 N 的优缺点提取失败"；`JobProsCons` 的 `job_index` 必须属于已解析岗位，`FinalReport` 校验会拒绝未知岗位与重复岗位。`pros_cons` 不参与 `detailed` 判定，因此没有选中岗位的失败报告也可以带优缺点。
- 边界：`summary` 是标签而非事实，模型仍可能在标签上做出过度概括（例如把"偶尔加班"写成"加班多"）；可控的是 `detail` 一定能在 JD 中逐字找到，用户可据此复核。只做单轮提取，不像 JD 画像那样有界修复——优点少一条的成本低于编造一条的成本。反过来说，JD 只列职责与要求时列表可能为空，这是预期结果而非缺陷。

## ADR-047：`mentions_term` 对 needle 也保留分隔符形式

- 日期：2026-10-19
- 状态：已采用
- 决策：`mentions_term` 现在把 term 与 text 都准备成两种形式再交叉比对——保留词边界的 token 形式（`" ".join(re.findall(r"\w+", ...))`）与完全去分隔符的 `normalize_text` 形式。此前只有 text 有两种形式，term 只有去分隔符形式。
- 原因：JD 里同一行列出多个技能是常态，例如 `Preferred skills: FastAPI, vector databases`。needle `vector databases` 被 `normalize_text` 压成 `vectordatabases`，而在去分隔符的 haystack 中它紧跟在 `fastapi` 后面，左侧边界永远是字母，`_bounded_contains` 因此判定不匹配；保留空格的 haystack 又因为 needle 没有空格而找不到。两个候选形式各自都无法命中，于是 Reflection 报 `skill_gaps:vector databases:missing JD support`，两次修复都只是确定性重跑、必然同样失败，最终 `finalize_reflection_failure` 清空 gaps、检索上下文与学习计划，报告降级为 `partial`。对本项目最直接的后果是：详情页的「学习计划」整块为空，而用户看不到任何原因。
- 影响：多词技能（vector databases、machine learning、unit testing 等）在同类行内现在能正常匹配；`Java` 不命中 `JavaScript`、`API` 不命中 `FastAPI` 的防护不变（token 形式下这些仍被右侧/左侧字母边界拒绝），中文嵌入式短语匹配不变。新增 4 条参数化用例锁定该行为（含 `machine learning`、以及 `API` vs `FastAPI` 的反向用例）。
- 边界：这是 ADR-042 边界的收窄而非消除——同一术语若在原文中被拆行、或被中文无分隔文本包裹，仍依赖去分隔符形式。该修复只覆盖「同一行内相邻术语互相粘连」这一类最常见的误拒。


## ADR-048：v1.1 收尾采用服务端文件分析与输入快照

- 日期：2026-11-27；状态：已采用。
- 原因：浏览器 File.text() 无法正确解析 PDF；详情重新读取表单会混用不同输入。
- 决定：新增 multipart `/agent/run-file`，`file` 与 JSON 字符串 `payload`（岗位、链接、目标与建议开关）分离；文件仅内存解析，Graph 内部持有 ResumeDocument；原 JSON `/agent/run` 保持兼容。
- 前端保存提交快照，详情复用该快照；使用请求代次阻止旧响应覆盖新结果。取消浏览器等待不代表后端计算取消，不提供虚假取消承诺。
- 影响：内部 State 新增可选 resume_document；FinalReport/评分版本不变。版本元数据统一为 1.1.0。

## ADR-049：默认内容日志关闭、统一请求编号与单地址交付

- 日期：2026-11-27；状态：已采用。
- 决定：所有接口分配服务端 UUID，并通过 X-Request-ID 返回；日志 ContextVar 串联线程内事件。Grounding 失败默认只记录摘要、字段与散列，原文预览需显式 LOG_CAPTURE_CONTENT=true。
- 影响：覆盖 ADR-038 默认记录拒绝原文的策略；错误响应增加 request_id，旧 code/message 保持。日志轮转 5 MB × 4，日志仍存放 log/。
- 默认发布形式为 Vue 静态构建由 FastAPI 托管，开发仍支持 Vite。Docker 多阶段构建，同样只暴露 8000；不增加数据库、认证或开放部署承诺。


## ADR-050：CPU 部署依赖、契约类型生成与验收证据分离

- 日期：2026-11-27；状态：已采用。
- 依据：容器实际解析出大量与 CPU BGE 无关的 CUDA 运行库；现有前端对任意字典依赖过多；旧静态发布检查易被误读为真实运行证明。
- 决定：Linux Torch 固定到官方 CPU index（uv 显式来源），Windows 保留原源；所有 requirements 都由 uv export 生成。前端响应类型从 Pydantic 生成，评分 Schema 仍为 1.0。
- 分开记录静态检查、离线测试、浏览器 fixture、真实 API/浏览器、完整模型评测和 Docker。新增 acceptance.json 与 --require-live 严格门槛；冻结 day9 报告不改写。测试脚本必须以 model_validate_json 校验网络 JSON，避免严格整数 key 的 Python/JSON 语义混淆。
- 影响：镜像不下载 CUDA 依赖；新增 Playwright 开发依赖，Vite/vue-tsc 已因实际审计告警更新并通过构建。


## ADR-051：真实网络失败采用一次有界传输重试

- 日期：2026-11-27；状态：已采用。
- 依据：五场景真实 API 已 5/5 成功，但后续 full 评测出现 5 条 provider 网络调用失败（其中前四次连续失败），必须计入失败而不能只展示成功重跑。
- 决定：SDK 传输重试默认从 0 改为 1，上限仍为 2，由 LLM_MAX_RETRIES 控制；不对 grounding/Schema 失败增加无限重试，不更换 provider、不放宽事实检查。当前本机 .env 同步为 1，仅更改该非密钥配置。
- 评测入口统一启用结构化文件日志，追加 project_version，保留 report_version=0.6 表示评测格式；首轮 full 报告独立保留。需要用复测验证稳定性，不能把重跑成功宣称所有调用始终成功。


## ADR-052：容器直接使用 uv.lock 安装

- 日期：2026-11-27；状态：已采用。
- 依据：实际 Docker pip 安装对每个包查询全局 CPU extra-index，元数据往返与串行下载缓慢；requirements 格式无法保留 uv 的 per-package index 约束。
- 决定：容器安装固定版本 uv 0.11.32，使用 uv sync --locked --no-dev --no-install-project，保留显式 Linux CPU source、并行下载与构建缓存；运行时通过 .venv/bin 访问 Uvicorn。requirements 继续仅由 uv export 生成，保留兼容导出用途。
- 影响：Docker 与本机同用锁文件，避免 CPU 索引被错误应用到其他依赖；基础镜像固定本轮已验证的 digest。首次仍需联网下载权重之外的软件包，网络失败不能视为构建通过。


## ADR-053：将评测执行失败与抽取标签差异分别呈现

- 日期：2026-11-27；状态：已采用。
- 依据：本轮完整 full 执行成功，但 JD 精确为 11/12；此前顶层 failures 仅汇总运行/确定性错误，容易被误读为全部标签精确。
- 决定：新增 quality_mismatches，按案例去重计数并保留字段 missing/unexpected；Markdown 单列展示。原指标与人工标准答案不改动，当前真实结果由原始 metrics 汇总，不重新生成预测填成正确答案。
- 差异：chinese-section-required 中模型输出 Postman，而人工期望 Pos tman；模型未将“军工单位”列为技能。该问题同时涉及空格口径和行业经历偏好，现保留原始对照供审阅，不通过修改标准答案抹去。
- 影响：当前 full 结果为完成但有一条标签差异；静态/运行发布门槛不冒充跨行业质量证明。新增回归防止执行成功隐藏标签差异。

## ADR-054：个人工作台以 SQLite 保存分析快照（2026-12-02）

- 原因：原即时分析刷新后丢失结果，重复比较需要重新上传。
- 决策：使用标准库 SQLite，新增 `/library` 资源，岗位和简历版本可主动保存；对比保存 JD 快照、简历版本标识和现有 FinalReport。原即时分析入口保持独立。保存的 PDF 以文本和定位形式复用。
- 影响与迁移：首次使用按需创建数据库，无旧库迁移。默认 `data/private/jobpilot.sqlite3`，可用进程环境变量 `JOBPILOT_LIBRARY_PATH` 指定位置；Docker 需挂载持久化目录。删除库中资料与删除历史报告是独立操作。旧报告中的证据需通过删除对应报告清理。

## ADR-055：统一经可编辑草稿确认岗位导入（2026-12-02）

- 决策：仅通过官方公开 API 读取 Greenhouse 和 Lever 固定域，不转发用户链接或登录凭据。不支持的地址回退到粘贴文本或截图。招聘板搜索是单板检索。
- OCR 使用通过 uv 锁定的本机 RapidOCR 和 Pillow，图片只用于短暂识别与浏览器预览。批量文本使用独立一行的 `---` 拆分。
- 影响与迁移：新增 `job_labels` 与 `job_revisions` 表，沿用既有岗位 ID；需要确认才改写不同正文，同一来源的旧对比保留原文。没有公开来源时按相同正文去重。

## ADR-056：筛岗和按需详情复用已保存报告（2026-12-02）

- 城市、出勤、时长和到岗日期使用明确的 JD 文本模式和 Python 判定。模糊、可选或相互矛盾的要求归为待确认，排序分保持独立。
- `/library/runs` 新增可选偏好，默认快速模式。详情请求按历史报告的原索引加载已验证画像和匹配数据，从 Gap 节点进入现有建议、查证与修复流程。独立的投递准备接口只组装既有证据。
- 原有 `/agent` 契约不变。SQLite 新表保存条件与详情，旧报告仍可读取，缺少新字段时使用空列表。旧版解析数据无需重跑。

## ADR-057：投递进度独立保存，面试卡使用报告证据（2026-12-02）

- 投递阶段、截止日和跟进备注通过 `/library/applications` 保存到独立表，不改写岗位意向。删除当前岗位会清理该岗位的投递记录，对比快照仍保留。
- 面试问题从已有匹配技能、简历原文及 JD 能力差距组装。能力差距作为准备题，不写成已有经验。面试卡可从同一历史报告重新生成。
- 影响与迁移：新增可选工作台接口及 SQLite 表，旧岗位仍可读取和添加到看板，原分析报告契约不变。

## ADR-058：当前简历持久化，单个草稿可临时分析（2026-12-02）

- 原因：正常筛岗需要重复使用同一简历，并允许先看单个新岗位再决定是否收藏。
- 决策：SQLite 新增单行当前简历指针，首次迁移选择最新版本。上传并激活在同一写事务完成。删除当前版本后指针清空，用户可选旧版本或上传新简历。
- 影响与迁移：复用原简历／JD 解析与分析层。原 `/agent` 和 `POST /library/runs` 保持兼容。新增 `GET /library/resumes/active`、`PUT /library/resumes/active/{id}`、简历上传的 `activate` 查询参数及 `POST /library/runs/preview`。预览返回报告与条件，无岗位或历史写入。旧库通过幂等迁移自动升级。

## ADR-059：按分句汇总硬条件与原文证据（2026-12-02）

- 原因：整行查找只取首条规则，也会把无关的「优先」误用到硬条件。
- 决策：Python 按分句匹配明确要求。无法确认的多个值、软条件、无年份日期等保留待确认。明确的城市别名可对齐，远程或含糊地点保守判断。匹配分及排序权重沿用现有口径。
- 影响与迁移：ConditionResult 新增默认空数组 additional_evidence；原 evidence 仍是首条原文。旧 JSON 和 SQLite 历史按缺省值读取，不回写旧判断。

## ADR-060：隔离岗位失败并使用历史快照重试（2026-12-02）

- 原因：单个岗位匹配异常会中止整批。RAG 工具初始化失败会让已计算的分数和 Gap 无法交付。
- 决策：已通过 JD 原文验证的必需技能优先于同义加分技能，保留所有原文证据。Graph 针对单岗匹配异常记录对应索引，Reflection 跳过已记录失败的岗位。技能频率仍按成功解析的 JD 计算，排行榜只纳入有匹配结果的岗位。
- 影响与迁移：FinalReport 新增默认空对象 match_errors，旧报告可继续读取。历史单岗重试用原简历和原 JD，另存单岗报告。原简历已删时返回明确提示。RAG 初始化异常保留匹配和 Gap，报告标为部分成功。无依赖迁移。

## ADR-061：分析入口共用当前简历，卡片标记独立保存（2026-12-02）

- 原因：即时分析与岗位库原来分开收集简历，归档岗位在网页上缺少直接分析操作。
- 决策：Vue 两个标签页共用同一份 SQLite 当前简历。临时 JD 使用 `POST /library/runs/instant` 和简历版本 ID。同一请求及其后续详情绑定该版本。已保存和已归档岗位继续用 `POST /library/runs` 按岗位 ID 分析并入历史。
- 影响与迁移：SQLite 自动创建岗位标记表，旧岗位按标题、公司或 JD 原文生成初始标记，手动标记与原 JD 独立。卡片移除备注输入，已有备注仍保留，投递看板的跟进备注独立维护。旧 `/agent` 接口与现有历史报告兼容。

## ADR-062：即时分析按任务组织页面（2026-12-02）

- 原因：之前新岗位编辑、开始分析与岗位库入口分布在不同栅格，上下空间割裂。
- 决策：用现有工作台区域组合 JD 编辑区和侧栏，窄屏按单列排列。提交动作紧邻 JD 编辑区，保留当前简历组件与已保存岗位的分析入口。
- 影响：改动在 Vue 模板及局部样式，无接口或数据迁移。

## ADR-063：即时分析统一岗位录入与分析（2026-12-02）

- 原因：岗位导入与岗位分析分处两个标签页，粘贴 JD 有两套输入。
- 决策：「即时分析」复用一套可编辑 JD。粘贴文本直接编辑，链接和截图的结果填入空白项或新项。每条 JD 可单独保存，现有输入保留供分析。从已保存或归档岗位选择单岗分析，或加入名单对比。
- 影响：「我的岗位」专注卡片搜索、意向筛选、原文、标记和版本管理。继续复用旧导入、保存、即时分析和历史比较接口，无 Schema 或 SQLite 迁移。

## ADR-064：仅约束自动生成的职位描述长度（2026-12-02）

- 原因：岗位卡片的名称与标记合并为可编辑的职位描述，用户需要记录更完整的内容。
- 决策：系统生成的初始描述最多 20 字。手动描述支持多行，清空时恢复自动描述，职位描述与 JD 原文分别存储。即时分析的选择列表显示简短预览，完整描述在卡片中编辑。
- 影响与迁移：沿用现有岗位标记字段与接口，删除请求和响应 Schema 的长度限制。SQLite 首次访问时在同一事务内复制已有描述并移除旧约束，原岗位、意向和历史数据可继续读取。

## ADR-065：简历原文件随版本存储并在即时分析预览（2026-12-02）

- 原因：仅凭解析文本无法还原用户上传的原始文件或 PDF 版式。
- 决策：保存简历文件时，将原始字节与解析文本一同写入本机 SQLite。原文件随简历版本删除。预览 API 按版本访问并禁止缓存，PDF 在弹窗中交给浏览器预览，TXT 和 Markdown 按纯文本显示。
- 影响与迁移：新表自动创建，已有简历版本可继续查看已保存文本。若要查看旧版本的原始版式，需要重新上传原件。「即时分析」的第二行分为新岗位、已有岗位和多岗位三个入口，继续复用现有分析服务。

## ADR-066：分析入口始终同一横排（2026-12-02）

- 原因：旧响应式断点会把三个分析入口改为多行。
- 决策：同一行保留三个区域，设定可操作的最小列宽。窄屏在分析模块内横向滚动，并允许键盘聚焦。
- 影响：局部 Vue 模板和样式调整，无接口或数据迁移。

## ADR-067：即时分析入口统一竖排（2026-12-02）

- 决策：根据最新页面布局要求，三个入口使用单列，去除模块横向滚动。
- 影响：改动在 Vue 局部样式与布局验证，无接口或数据迁移。

## ADR-068：已有岗位与多岗位对比操作靠右（2026-12-03）

- 决策：两个分析区采用左侧选择、右侧操作的布局。窄屏将按钮放在选择区下方并保持右对齐。
- 影响：改动在 Vue 局部布局和浏览器回归，无接口或数据迁移。

## ADR-069：存档分析修复结构化简历输出和缺省岗位标题（2026-12-03）

- 原因：简历抽取首次结构化输出无效会提前终止分析。真实存档 JD 未写明岗位名称时，模型补出的标题未通过原文校验，导致其余可核对的岗位信息一同丢失。
- 决策：简历结构错误和原文校验失败共用一次纠正机会。若初稿结构有效、纠正稿结构无效，保留初稿中通过原文定位的字段。岗位抽取草稿允许空标题，展示时用「岗位名称待确认」占位。仅当还有其他已核对的内容时，才接受使用占位名称的结果。技能、要求和证据继续执行既有校验。结构化输出错误日志记录 Schema 和分类。
- 影响：保留公开接口、最终岗位 Schema 和历史记录格式，无迁移。失败样例进入 `eval/datasets/failure_analyses.json`，真实存档请求在临时数据库副本上验证。

## ADR-070：岗位卡片用弹窗展示原文（2026-12-03）

- 原因：卡片内的折叠文本区域太窄，长 JD 阅读不便。
- 决策：点击「岗位原文」后打开当前页面的原生弹窗。正文保持原有换行并独立滚动，关闭按钮保留在顶部，支持用 Esc 关闭并返回入口。
- 影响：Vue 使用卡片已经读取的岗位数据展示正文、公司、城市和来源链接。无新增依赖、接口或数据迁移。

## ADR-071：学历独立核验，技能使用多处可追溯证据（2026-12-03）

- 原因：实际报告曾漏算简历项目中的 Python，将 JD 举例工具列为单独的加分技能。岗位库的独立条件也遗漏了学历与在读状态。无可评分信息时，「不适用」容易误解为候选人不合适。
- 决策：用原文条款恢复明确学历和在读字段。新增 education 条件，分别展示 JD 与简历依据，不纳入评分。匹配和批量统计复用词界校验及技能源解析。课程可支持明确的基础知识要求，岗位如同时要求实战则仍需实践证据。JD 无有效评分维度时保留空分并解释缺少的信息。修复后仅保留可定位的 JD 字段与引文。
- 影响与回退：新报告的 score_version 为 1.1，所用三项权重未调整。历史仍按原评分和条件读取，SQLite 无迁移。回退后重新分析可使用旧权重口径实现。旧代码若需读取 1.1 新报告，需同时保留 education 条件枚举支持。

## ADR-072：明确区分岗位标记与分析原文（2026-12-03）

- 沿用岗位卡片标记独立存储的既有决策。卡片补充用途说明。单岗、批量及历史重试沿用原文，硬条件和学历核验与评分共用同一份原文输入。接口、字段和数据存储沿用现有契约。

## ADR-073：能力差距改为按需技能解释，工作台不再生成学习计划（2026-12-03）

- 原因：真实报告里本地知识库未覆盖的技能反复触发「知识库素材不足」警告，学习任务缺乏依据；用户需要的是了解缺失技能是什么，并且不希望解释在多处重复出现。
- 决策：新增 `SkillExplainer` 与 `POST /library/skills/explain`，由 GLM 为每个技能差距生成一两句定义，按请求索引对齐；含学习建议、链接、多行或重复索引的结果置空，模型无法确认的术语返回空。前端只在「能力差距」区块按 8 个一批请求并展示定义，失败时保留差距与 JD 依据并可重试；解释不进入岗位清单、全局警告或简历建议。即时分析、已保存岗位对比与详情设置 `learning_enabled=False`，跳过知识库检索和学习计划，技能差距、简历建议与评分不变。详情面板原「为该岗位生成学习计划」按钮改为「生成简历建议」，已保存岗位继续调用详情接口，临时分析以该岗位单独重跑，两者都只产出简历建议。旧 `/agent` 接口保持学习计划行为。详情接口读取旧缓存时清空 `learning_plan`、`retrieved_context` 与知识库警告；前端同时过滤旧报告中的学习警告。
- 影响与迁移：`JobPilotState` 新增默认 `True` 的 `learning_enabled`，`ApiServices` 新增可空的 `skill_explainer`。FinalReport 与 SQLite 结构不变，旧报告可继续读取。评分权重与 `score_version` 不变。

## ADR-074：SQLite 初始化缓存、导入解码与前后端稳定性修复（2026-12-04）

- 原因：代码审查发现 SQLite 每次连接重复执行含 `INSERT` 的建表脚本易引发并发写锁；Lever HTML 在解析前调用 `unescape()` 会吞掉泛型与转义标签；`JobCardLabel.label` 无长度上限；`generate_detail` 缺少并发去重；硬条件「仅限」被误判为可选、英文简历学历窗口缺英文分节边界；`ResumeOptimizer` 未同步 ADR-071 技能口径；`finalize_reflection_failure` 误删独立 `pros_cons`；前端存在投递看板首屏草稿覆盖、并发刷新被静默丢弃与非 JSON 200 响应静默返回 `null` 等缺陷。
- 决策：`LibraryStore` 启用 `PRAGMA journal_mode = WAL` 并基于只读 `PRAGMA schema_version` 缓存建表与迁移，同时新增高频索引；`canonical_source` 抛出专用 `InvalidSourceUrl`，路由层精准映射；`JobCardLabel.label` 增加 `max_length=2000`；`generate_detail` 按 `(run_id, job_index)` 加锁去重；`html_text` 仅对 Greenhouse 执行前置 `unescape` 并调用 `close()`；`workbench.py` 与 `education.py` 补齐硬条件与学历边界规则；`ResumeOptimizer` 复用 `candidate_skill_evidence` 与 `mentions_term`；`finalize_reflection_failure` 在 `skill_gaps` 分支保留 `pros_cons`；前端修复草稿脏标记、独立刷新代次、请求取消、非 JSON 报错与空状态展示。
- 影响与迁移：无新增依赖，核心分析 Schema（`CandidateProfile`/`JobProfile`/`MatchResult`/`FinalReport`）与评分权重不变；SQLite 首次访问自动启用 WAL 与索引，旧库无破坏性迁移。

## ADR-075：简历建议升级为 1–3 条 LLM 受控改写与反幻觉硬校验（2026-12-04）

- 原因：ADR-021 的确定性最小实现仅在简历原文末尾拼接 `| 相关技能：...` 并对纯技术栈清单行也出建议，缺乏实际参考价值。
- 决策：`ResumeOptimizer` 改为「Python 精准选材 + LLM 1–3 条结构化改写 + Python 硬校验」：
  - 选材阶段过滤纯技术栈清单与过短片段，优先挑出与目标 JD 关联度最高的项目/经历原文，按 `evidence_index` 由 Python 挂载 `original_text` 与 `candidate_evidence`。
  - LLM 结合 JD 核心职责与能力差距给出实质性改写（STAR 重组、量化缺口 `[待补充：...]` 占位、修改理由及具体核实/技能补强动作），数量严格限制为 1–3 条，宁缺毋滥。
  - Python 拦截冒充缺失技能、编造简历中未出现的新数字以及无意义同义复读/拼接标签；`Reflection` 同步校验数量上限与数字来源。
  - `build_dependencies` 向 `ResumeOptimizer` 注入 `llm`；`llm=None` 时保留改进后的确定性离线路径供单测使用；LLM 异常安全降级为空列表。
- 影响与迁移：覆盖 ADR-021 中 `ResumeOptimizer` 不调用 LLM 的旧约束；公共 `ResumeSuggestion` Schema、API 与 SQLite 缓存结构不变，无需迁移。

## ADR-076 · v1.1.1 入口一致性与故障隔离

即时响应继承 FinalReport 并增加 conditions，旧字段保留。建议数字仅取对应证据，快速分析标记未执行的优缺点。详情的 retry_empty 参数默认关闭，避免并发重复调用。

## ADR-077 · v1.2 分析服务和复用

模型、提示和 Schema 随服务启动固定，重启清空 LRU（简历 12、岗位 128、向量 1024）。SQLite 详情按 delta_v1 标识与不可变基础报告合并，原表不改。回退旧客户端前需先展开增量或清除可再生成的详情缓存。

## ADR-078 · v1.3 证据分层评分

默认服务使用 EvidenceMatchingEngine，新字段可选。权重 35/10/30/15/10 按可用维度归一，实践和经历分别统计项目或经历、经历中的技能覆盖。信息等级按可用权重划分，不能解释为录取概率。无人工排序标签，权重为初值。MatchingEngine 1.1 保留作基准。

## ADR-079 · v1.4 分析路由与流式进度

Accept 为 text/event-stream 时通过 POST 返回进度与终态事件，其他请求继续 JSON。JOB_WORKERS 默认每批 3（1 至 4）。即时快照保存在应用内存，最多 12 份，15 分钟后拒绝访问，淘汰或重启时释放。跨进程不共享，断开页面不能保证停止后台模型调用。

## ADR-080 · v1.5 个人材料核对

新增 personal_materials 表，自动建表，无历史数据迁移。每次查询从本地最新快照切片，先按技能词边界过滤再用 FAISS 召回 8 条、BGE 重排取至多 3 条。重排失败保留向量序，检索不到即为空。确认仅本次页面有效，库内文本不送给 GLM。

## ADR-081 · v1.6 业务评测与真实验收

基础评测输出保持冻结，新评测单列。合成排序按同分平均增益和平均秩计算，真实验收使用合成输入及全新临时库，不读取用户资料。首轮含冷启动，不能推断常规性能。真实 TestClient 不覆盖浏览器、代理和长连接部署。

## ADR-082 · v2.0 工作台体验与交付

界面只展示后端的计算结果。按明确冲突与待确认提示复核，保持分数和硬条件分开。报告 JSON 用于结构化回溯，Markdown 用于阅读，不输出临时令牌与个人材料。真实浏览器验收使用独立端口和临时库，避免改变当前简历。保留既有 v1.1 发布凭据，工作台验收单独记录。

补充决策（真实验收回查）　以单条引用约束建议中的英文技术名词，禁止从常用搭配、JD 或另一条经历补入工具名。该规则偏保守，可能拒绝合理的英文同义改写，也不能验证所有中文语义，导出前仍需本人核实。

## 规划记录 · R08–R13 的第三方来源与实施边界

- [JobPilot 功能迁移与迭代实施计划](JobPilot-功能迁移与迭代实施计划.md) 区分小范围代码迁移、独立服务接入和参考后自主实现。选取候选迁移点的依据是依赖是否可分离、许可是否清楚、能否写出中文对照用例。实际移植前需按固定提交核验并保留相应声明。
- 本次仅建立交接方案，无新增运行时架构决策。现有协议、评分、数据库和个人材料约束保持有效。计划中的新契约在对应轮次实施前再记录影响、迁移和回退。外部投递与后台自动化仍在主线范围之外。

## ADR-083 · R08 个人档案、项目事实与常用回答（2026-12-21）

- 新增 `user_profile`、`facts`、`fact_revisions`、`answer_entries` 四张表，经 `schema_migrations` 表 + `INCREMENTAL_MIGRATIONS` 列表幂等增量迁移（WAL 下追加 DDL），不重写旧库、不触碰既有表与用户数据。
- 档案与事实均用 `revision` 乐观锁：`PUT /profile` 与 `PATCH /facts/{id}` 校验 `expected_revision`，冲突返回 409；清空字段后刷新不回填旧值。
- 事实状态机 `pending → confirmed → revoked`；修改生成新修订并回退 `pending`，`active_revision` 指向当前，旧修订保留追溯。确认前校验来源（简历版本/个人材料）仍存在，删除后确认返回 422，防止对已失效来源下结论。手工事实 `source_type=manual` 不得伪造简历/材料引用。
- 事实候选 `fact_candidates(run)` 从已保存报告的 `candidate_profile` 纯 Python 推导，不调用模型；证据要求引文可在简历原文逐字定位且所属来源名称出现在引文中，摘要为空的候选跳过。
- 联系方式与敏感回答（身份证/健康/婚姻等）只存问题不存原值，一律不进模型 payload、复制、导出与日志；日志只记 `dossier.updated` / `fact.confirmed` / `answer.saved` 等事件，不含回答正文。
- 回答问题归一仅做空白/casefold + 显式同义词表，避免隐式模糊碰撞；作用域按 `job > company > general` 分层匹配，跨公司不串用同名问题；过期、冲突、敏感或空值返回 `needs_confirmation`/`missing`。
- 影响与迁移：全部为新增契约与新增表，`/agent/run` 评分、`FinalReport`、个人材料检索与既有 SQLite 表不受影响；旧客户端不注入偏好，历史 `conditions` 原样保留。事实候选的「报告详情入口」与材料命中旁「保存为事实」按钮尚未接前端，后续轮次接入。

## ADR-084 · R09 岗位定制简历：事实保护、确定性初稿与本地导出（2026-12-21）

- 事实保护局部迁移自 Resume-Matcher `resume_preservation.py`（Apache-2.0，固定提交 `ebd3a1c2…`），仅移植 `_novel_numbers`/`_is_date_like_number`/`_NUMBER_RE` 的数字与受保护字段判断；上游依赖其自身 entry 数据模型的 `finalize_ai_resume`/`validate_confirmed_resume` 仅作阅读入口，不整段迁入。中文数量词、中文日期、责任升级与否定反转为本仓库独立实现。账本见 `docs/third-party.md`，许可副本见 `third_party/Resume-Matcher/LICENSE`。
- 保护判定按 `pass / block / needs_confirmation` 三级：新增数字或跨项目术语为 `block`（必须拒绝），责任升级与否定反转为 `needs_confirmation`（用户核实后方可定稿）。`2.0%` 与 `20%` 经 `Decimal.normalize` 比较、`C++/C#/.NET` 保留 `+`/`#` 分隔，均不做去标点合并。
- 定制简历为独立文档 `sections → entries → bullets`，条目身份字段（学校/公司/日期/项目名）冻结在 `protected`，只开放 bullet 级编辑；审核操作集限定 `accept / reject / edit / reorder / hide / restore`，每次保存与编辑前重跑保护判定。初稿由 `candidate_profile` 纯 Python 生成，复用 `resume_suggestions` 中能唯一定位到 bullet 的建议，无法定位即跳过，不编造。
- `resume_variants`/`variant_revisions` 经增量迁移（version 2）幂等落地；`revision` 乐观锁冲突返回 409；定稿要求无待审核且冲突变更已拒绝，双击幂等；`fork` 从已定稿版本新建草稿并记录父版本；已定稿不可原地修改。
- 导出仅对定稿开放，Markdown/JSON/HTML 本地生成，DOCX 经 `python-docx`（新增依赖，`requirements.txt` 已重新导出）生成真实 .docx，禁止 HTML 改后缀冒充 Word。S3 可选渲染服务与 `assisted` 辅助改写未实施，默认本地 Word。
- 影响与迁移：新增契约与新增表，`/agent/run` 评分、`MatchResult`、原简历与既有 SQLite 表不受影响；原始简历永不被静默替换。`selected_project_ids` 未落地，改由 `hide/restore` 等价实现。

## ADR-085 · R10 浏览器采集当前岗位：最小权限扩展与不可信草稿交接（2026-12-21）

- 扩展采用 Chrome/Edge Manifest V3，最小权限 `activeTab`/`scripting`/`storage`/`tabs`，`host_permissions` 仅回环 `http://127.0.0.1/*`、`http://localhost/*`；`deliver.ts` 在代码内再次校验投递目标必须为回环地址，默认 `http://127.0.0.1:8000/`。不申请所有网页常驻访问、账号、Cookie 或历史。
- 字段提取（M3）局部迁移自 JobForgeX `content.js`（MIT，固定提交 `3731638…`），仅移植 `text`/`pickMeta`/`guessTitle`/`guessCompany`/`guessDescription`/`guessLocation`/`prettify`/`cleanCompany`/`scrape`；拆掉 DOM 写操作、自动展开、悬浮窗与网络请求。正文读取改为本地 `visibleText` 跳过 script/style/hidden（脚本文本不进正文）；新增选区优先与多岗位不拼接；结构化数据只 `JSON.parse`（限制深度与长度）；去掉整页 body 兜底；补中文城市与工作模式清洗；来源 URL 清理去跟踪/会话参数。账本见 `docs/third-party.md`，许可副本见 `third_party/JobForgeX/LICENSE`。
- 交接信封 `{version:1, type:"jobpilot.job-draft", session, expires_at, draft}`，正文 1–50000、标题/公司/城市 ≤240、来源 ≤2048 仅 http(s)。草稿按 tabId 存 `chrome.storage.session`（60 秒过期），加载完成后校验顶层窗口、origin 与路径，`world:'MAIN'` 向页面 `postMessage` 一次，`tabs.onRemoved`/跳转/过期均清理。
- 网页接收把载荷一律作不可信草稿：校验 `origin`/`event.source`/类型/版本/一次性 session/有效期；只转义展示元数据，正文不渲染、不自动保存、不调模型；已有未确认草稿先询问再覆盖。脱敏事件 `import.draft_received`/`import.invalid_draft`/`import.revision_conflict` 不含正文与 URL 查询串。
- 复用既有入库与分析：接收草稿经与 `JobImporter` 相同的 `acceptImportedJob` 填入编辑器；保存走 `POST /jobs`（同链接 409 → 确认后 `replace_existing=true`），即时分析走 `POST /runs/instant`。不新增可匿名写库的扩展接口、不放宽 FastAPI CORS。
- 影响与迁移：扩展为独立交付物（`extension/`，esbuild 出 `dist/`，不进主站）；主站仅新增 `frontend/src/importDraft.ts` 与 `App.vue` 接收横幅，其余流程不变。回退只需停用扩展；「粘贴文本/链接搜索/截图识别/已存岗位多选」不依赖扩展。真实浏览器端到端交接为手动验收路径，纯函数单测不冒充真实浏览器验证。

## ADR-086 · R11 优先级、ATS 自检与投递材料：确定性分组、M2 诊断与材料包（2026-12-21）

- 岗位处理顺序为纯确定性分组，不引入任何模型或评分改动：`applied/interview/closed` 转跟进区、解析/匹配失败转「补充信息」、明确硬条件冲突转「存在冲突」、缺关键条件转「待确认」、其余「可准备」。组内按「有意向 → 有效截止日临近 → 原匹配分降序 → 原索引」稳定排序，已过截止单独标记、未知日期放后；冲突分组不覆盖原匹配分。
- ATS 诊断（M2）局部迁移自 Resume-Matcher `ats.py`/`text_match.py`（Apache-2.0，固定提交 `ebd3a1c…`），仅移植 `compute_date_consistency`/`compute_section_completeness` 与 `keyword_in_text`；标题匹配与技能覆盖改为本地 JD 原文、中文边界与别名规则（复用 `match_key`/`skill_pattern`）。不引入上游 `compute_ats_score` 权重，ATS 诊断不回写 `MatchResult`。中文日期 `2025.09 / 2025年9月 / 2025-09 / 至今` 本地扩展；空分母不输出百分比。账本见 `docs/third-party.md`。
- 材料包 `application_kits`/`kit_items` 经增量迁移 version 3 幂等落地，每条目独立 `ready / needs_confirmation / failed`，`revision` 乐观锁。渠道 `greeting/email/cover_letter/qa` 先走本地确定性模板（纯 Python）；`assisted` 仅在用户主动开启且服务容器有 LLM 时调用，只发送已确认可发送事实，逐条跑 R09 `guard_text`、字数与引用校验，失败退回本地模板。薪资/到岗时间/工作许可等承诺只使用用户专门确认的回答，未确认占位内容不可导出。
- 导出用 Python 标准库打包 ZIP，仅含定稿条目与版本清单，文件名清洗防路径穿越；`GET /variants/{id}/ats-review` 在定稿或草稿修订上绑定当时 JD，联系方式仅提供存在性标志。
- 影响与迁移：新增契约与新增表，`/agent/run` 评分、`MatchResult`、原简历与既有 SQLite 表不受影响。日志 `priority.computed`/`ats.reviewed`/`kit.generated`/`kit.item_failed`/`kit.exported` 不含正文。优先分组的交互入口尚未接前端，后端接口与纯函数已覆盖；`assisted` 真实 GLM 润色未调用，以本地路径验证。

## ADR-087 · R12 投递时间线、反馈识别、提醒与求职统计：追溯式状态机与无副作用反馈（2026-12-21）

- 保留 `applications` 作为单岗位当前状态投影（原四阶段与 `PUT /applications/{id}` 不变），新增增量迁移 version 4：`application_attempts(id, job_id, ordinal, variant_id, variant_revision, kit_id, applied_at, channel, outcome, closed_at, revision)` 唯一键 `(job_id, ordinal)`、`application_events(id, attempt_id, kind, occurred_at, recorded_at, source, effective_stage, note, idempotency_key, supersedes_id)`、`reminders(id, attempt_id, due_at, timezone, status, revision)`，按岗位/时间/待办建索引；时刻存 UTC、展示用用户时区，旧 `deadline` 保留日期语义。
- 旧记录兼容：创建首个 attempt 时把旧 `applications` 行转成唯一 `legacy_snapshot` 事件（保留阶段/备注/截止/更新时间），不把 `updated_at` 当投递日；重复迁移不增行。旧 `PUT /applications/{id}` 与新事件接口共用一次事务投影回旧表，仅编辑备注不产生「已投」事件。
- 状态机：`POST /applications/{job_id}/attempts` 建准备记录（`variant_id/variant_revision/kit_id` 可空，关联时校验与岗位一致且定稿）；`POST /attempts/{id}/events` 接收 `kind/occurred_at/expected_revision/idempotency_key/supersedes_id`，允许 `prepared/submitted/replied/written_test/interview/offer/rejected/withdrawn/closed/corrected`。幂等键先于版本校验：相同键与载荷返回原结果、键相同内容不同返回 409、版本不符返回 409；误操作用 `corrected`+`supersedes_id` 保留轨迹，不静默抹除历史。
- 投影回旧看板：`prepared→ready`、`submitted/replied/written_test→applied`、`interview→interview`、`offer/rejected/withdrawn/closed→closed`；细分结果单列于 attempt `outcome`。阶段不因备注/晚到回执/更正倒退。
- 反馈识别（`app/business/feedback.py`，R 实现）：`POST /feedback/preview` 接受粘贴文本或单张截图（复用本机 OCR），本地正则提取公司/职位/日期/事件候选，返回 `candidates[]/matched_job_ids[]/ambiguous_fields[]`，无写库、不调模型；事件优先级「拒绝 → 录用 → 笔试 → 面试 → 回执」避免「未通过本次面试」被误判为面试。电话/邮箱/会议凭据先屏蔽，相对日期无绝对日期时标 `ambiguous` 待用户补全。
- 提醒与统计：`GET /reminders?from&to`、`POST /attempts/{id}/reminders`、`PATCH /reminders/{id}`（`revision` 乐观锁）、`GET /reminders/{id}/calendar.ics`（稳定 UID、换行折叠）；首版仅打开页面时计算，不后台推送。`GET /application-stats?from&to&group_by` 只计有 `submitted` 且日期在左闭右开区间内的 attempt，`legacy_snapshot` 且无提交日期单列为 `unknown_date`；自动收件回执与本人催问不计反馈；`pending` 为已投未决（无 closing 事件）轮次；分母为零返回 null；每组少于 5 次标 `small_sample`，只作描述、不声称某版本导致录用。
- 影响与迁移：纯增量，`applications` 表结构与旧接口、`MatchResult`、评分与既有库均不受影响；前端看板内新增时间线、跟进提醒与求职统计三个只读/录入入口，旧看板四阶段照常可用。回退时恢复旧看板读取投影，时间线数据保留可恢复。日志 `tracking.event_recorded`/`feedback.previewed`/`reminder.updated`/`stats.computed` 只记计数与状态，不含正文。

## ADR-088 · R13 公司资料、面试准备、模拟练习与复盘：证据锚定与不污染投递（2026-12-21）

- 上下文解析（R 实现，参考 S1/S4）：`POST /interview-sessions` 二选一校验 `attempt_id` 或 `run_id + job_index`。`attempt_id` 经 `application_attempts.variant_id` 冻结到当时定稿版本的 `run_id + job_index`（无绑定版本时返回明确错误，不默认当前简历）；`run_id + job_index` 用于无实投版本时用历史报告准备，`source_label` 明确标注来源。旧 `GET /runs/{id}/interview/{index}` 离线面试卡保持不变。
- 公司资料卡：新增增量迁移 version 5 `company_notes(id, job_id, title, source_url, excerpt, observed_on, category, revision)`，经 `GET/POST /jobs/{id}/company-notes` 与 `PATCH/DELETE /company-notes/{id}` 维护；链接仅作来源、无自动抓取，分区 `company_fact/job_text/personal_judgment/unverified`，冲突来源并列展示，不编造融资/薪资/团队规模。
- 有依据的题目：`app/business/interview_plan.py` 复用 `prepare_interview` 的确定性题目，覆盖项目深挖、技术思路、协作行为、待验证项与反问五类；每题带 `question_id/category/prompt/jd_refs/fact_refs/outline/missing_fields`，证据只取自原报告的 grounded 引用，绝不虚构技能或指标。缺失技能只用于「如何解释经验边界」。
- STAR+R 提纲：情境/任务/本人行动/结果/反思五栏，每栏引用对应原句；缺数字/分工/结果时 `needs_input` 与 `missing_fields` 标「请本人补充」，不做猜测。撤销的事实不进入新提纲，公司资料不能证明本人经历。
- 逐题练习与复盘：增量迁移 version 5 `interview_sessions(id, attempt_id, run_id, job_index, job_id, variant_id, plan_json, status, revision, debrief_json)`、`interview_turns(id, session_id, question_id, answer, feedback_json)`。`POST /interview-sessions/{id}/answers` 校验题目属于本会话；默认本地核对结构，`assisted` 仅在明确授权且服务容器有 LLM 时调用，失败退回本地且保留回答；反馈区分有据/表达建议/待核实事实，不预测通过率。`POST /interview-sessions/{id}/debrief` 可把一句回答存为 R08 待确认事实或常用回答；`GET /interview-sessions/{id}` 恢复、`export.md` 下载、`DELETE` 删除。模拟练习只写面试表，不写 `application_events`，因此不进入投递统计。
- 影响与迁移：纯增量，旧面试卡、`MatchResult`、评分与既有库不受影响；前端在岗位详情历史视图下新增「公司资料」与「面试练习」入口。日志 `interview.planned`/`interview.feedback_failed`/`interview.debrief_saved` 不含回答正文。`assisted` 真实 GLM 反馈未调用（无真实模型授权），以本地核对路径验证。

## ADR-089 · 扩展新增 BOSS 直聘（zhipin.com）岗位详情页适配（2026-12-27）

- 背景：扩展最初只适配海外招聘站，`guessTitle/guessCompany/guessLocation/guessDescription` 的站点选择器无 `zhipin.com`；用户在 BOSS 直聘搜索页使用扩展时正文为空、标题取到页面级「[北京招聘]」、城市取到左侧导航筛选文字。
- 方案：在 `extension/src/extract.ts` 新增 `zhipin.com` 分支，覆盖两类页面：独立详情页 `/job_detail/<id>.html`（`.job-banner .name h1` 标题、`.job-sec-text` 正文、`.sider-company .company-info .name` 公司）与搜索页 `/web/geek/jobs` 右侧详情面板 `.job-detail-box`（`.job-name` 标题、`.job-sec-text`/`.desc` 正文、`.boss-info-attr .name` 公司）。选择器参考公开的 BOSS 直聘 DOM 手册（`docs/05-boss-dom-handbook.md` 等），为自有实现，无新第三方代码。
- 边界：不自动点击列表项、不自动展开、不绕过登录墙、不做自动投递；搜索列表页（未点开岗位）仍无正文可提取，属预期。选区优先逻辑保持不变——用户在详情页手动选中正文后，正文以选区为准，不依赖选择器。
- 影响与迁移：仅改 `extension/src/extract.ts` 与新增两个离线 fixture/测试，主站后端、Schema、SQLite 均无变化。离线 jsdom fixture 验证「详情页」与「搜索页右侧面板」两条路径；真实 BOSS 页面因登录墙未做端到端实测，选择器可能随平台前端更新而失效，文档已标注兜底方式。

## ADR-090 · 结构化输出 function_calling 失败自动降级 json_schema（2026-12-27）

- 现象：真实岗位分析（GLM-4.7）返回 `解析失败：Model response must contain exactly one schema tool call.`，日志 `structured_issue=invalid_tool_arguments`，且业务层一次 repair 重试仍失败，岗位被丢弃。
- 根因：GLM 的 function calling（`bind_tools([schema], tool_choice="auto")`）对复杂 schema（如 `JobProfileDraft`）间歇性返回 0 个或无法解析的 tool call，`invalid_tool_calls` 非空；这是既有已知问题 `glm-intermittent-structured-output` 的再次复现，且因两次均失败未触发降级路径。
- 方案：`LLMClient.structured` 在 function_calling 路径失败（`StructuredOutputError`/`ValidationError`/`ValueError`/`TypeError`）时，自动降级到既有 json_schema 路径（`with_structured_output(method="json_schema", include_raw=True)`，即 JSON mode）重试一次，不放松任何校验；降级仍失败则按原逻辑安全失败。默认方法仍为 function_calling，行为不变。
- 影响与迁移：仅改 `app/services/llm.py` 与 `tests/test_infrastructure.py`（新增 `FallbackFakeModel` 与 `test_function_calling_falls_back_to_json_schema`）。Schema、评分、grounding、SQLite 均无变化。日志新增 `llm.fallback_json_schema`（含 `from_issue`），不含正文。真实 GLM 端到端为手动验收路径，单测用注入 fake 验证降级链路。

## ADR-091 · GLM 不支持 OpenAI json_schema 响应格式，降级改 json_object + 修复重试（2026-12-27）

- 现象：改用 `glm-5-turbo` 后岗位分析报「Model response failed schema validation.」，日志 `structured_issue=schema_validation`，且 ADR-090 引入的 json_schema 降级路径也未成功。真实模型离线抓包：function_calling 主路径对复杂 JD 间歇性返回无效 tool call；json_schema 降级路径发出 `response_format={"type":"json_schema",…}`，GLM 忽略该类型并返回带 markdown 围栏的 JSON（```` ```json …```` `），LangChain JSON-schema 解析器直接 `json_invalid` 失败——降级路径本身对 GLM 即为坏路径。
- 根因：GLM 的 OpenAI 兼容层只实现 JSON 模式 `response_format={"type":"json_object"}`，不实现 OpenAI 的 `json_schema` 结构化响应类型；且 json_object 模式不携带字段约束，模型会自造字段名（实测把 `title` 写成 `job_title`）。
- 方案：`LLMClient.structured` 的 function_calling 失败后，先做一次有界修复重试（通用修复话术，不泄露错误正文），仍失败则降级到 json_object：`response_format={"type":"json_object"}` + 将 `schema.model_json_schema()` 注入提示词（保证精确字段名）+ `_extract_json_object`（剥围栏、取首 `{…}` 兜底）解析 + `model_validate` 不放松校验。provider/transport 异常仍走 `ModelCallError`，不被修复重试吞掉。
- 影响与迁移：仅改 `app/services/llm.py`（新增 `_parse_tool_result`/`_structured_json_object`/`_extract_json_object`，替换 `_structured_json_schema`）与 `tests/test_infrastructure.py`（`FakeModel` 增 `bind`，新增修复重试与围栏 JSON 兜底两条用例）。Schema、评分、grounding、SQLite 均无变化。日志 `llm.function_calling_repair`/`llm.fallback_json_object` 替代原 `llm.fallback_json_schema`，不含正文。真实 GLM-5-Turbo 端到端已人工验证（structured 与 json_object 兜底均返回合法 schema）。

## 2026-12-28 / R14–R25 方案交接（无新增运行决策）

- [全量问题修复与优化实施方案](JobPilot-全量问题修复与优化实施方案.md) 记录待实施的修复顺序和验收条件。拟议接口、数据库变更、授权逻辑和页面设计尚未生效。
- 现行架构、评分 1.3、历史快照和 ADR-091 的结构化输出策略继续有效。实际实施时在对应轮次说明理由、兼容性、验证和回退，并记录最终决策。

## ADR-092 · R14 显式夹具、模块级只读降级与可执行问题索引（2026-12-28）

- 决策：工作台共享浏览器夹具按 HTTP 方法和路径声明响应，未声明请求直接失败；对象接口与列表接口不再共用空数组兜底。档案三个资源独立加载，历史快照缺岗位 ID 时仅关闭依赖该 ID 的写入功能，报告与证据继续只读展示。
- 契约：保留现有 FinalReport 类型生成，另由 Pydantic 生成库领域 JSON/TypeScript fixture；以网络 JSON 读回校验整数字典键、可空默认值和 `from_` 字段。TypeScript fixture 直接受手写的库领域类型约束，不使用 `any` 或强制断言掩盖差异。
- 验证：Playwright 离线重试固定为 0，新增独立随机端口 FastAPI + SQLite + 模型替身入口；19 条审查问题必须登记，covered 必须指向存在的测试文件与节点，pending 不计完成。
- 影响与回退：无公共运行 Schema、评分、数据库和依赖变更。`LibraryError` 增加可选 requestId 用于脱敏日志，既有错误文本兼容。失败时可独立回退夹具和 UI 降级，不触及历史报告；契约 fixture 与索引检查保留作为防回归闸门。

## ADR-093 · R15 本地默认、逐请求授权与复盘去命令化（2026-12-28）

- 决策：材料和面试服务以本地存储/规则为默认依赖，模型工厂只在 assisted、明确授权和最小字段校验通过后解析。`local` 不构造模型、不读取密钥；响应持久记录请求模式、实际模式和降级原因。
- 授权：事实的“本次选择”和“允许发送”分开，`send_fact_refs` 必须为 `selected_fact_refs` 子集；回答按真实 job_id/company 复用 Dossier 作用域解析，新增带修订引用，旧 ID 输入记录当前实际修订。过期、跨公司、敏感、撤销、冲突及空值一律拒绝使用。
- 隐私：复盘 save_as_fact/save_as_answer 仅作操作参数，持久层只保存正文、任务和关联 ID；另存与复盘在同一事务提交。version 6 白名单清理旧嵌套命令，无法解析的行回滚该版并报告数量。私密模型输入输出预览强制关闭。
- 影响与回退：新增可选契约字段和 version 6 增量列，旧 selected_answer_ids、历史材料与复盘正文兼容。异常可关闭辅助入口并继续使用本地模板；迁移失败保持最后成功版本，不用原敏感值做日志或自动修复。

## ADR-094 · R16 最终正文审核与统一可投递视图（2026-12-28）

- 决策：事实校验以完整原始 bullet 与最终写入正文为唯一输入，历史 guard 不作为接受或定稿依据。接受原建议、保留编辑稿是独立操作；编辑会使旧确认失效，needs_confirmation 的确认摘要绑定来源、正文与规则版本。
- 定位：优先唯一完整原句，再到唯一片段；重复原句或多候选跳过自动替换。新修订保存 source_text/digest/locator/rule_version，拒绝恢复完整原句，旧修订缺字段时不自动补发确认。
- 定稿与导出：approve 可携带 expected_revision，无参旧调用仍完整重验；定稿重复请求返回原结果，冲突 409。预览、Markdown、HTML、DOCX、普通 JSON 和 ATS 使用同一 visible_document，隐藏条目仅保留在库内归档，不进入普通交付。
- 影响与回退：新增可选 JSON 字段和 accept_edited 操作，无数据库迁移、评分或依赖变化。异常可禁用写作与对外导出，保留历史报告及只读版本；M1 未独立复核上游，不因本地扩展改标已复核。

## ADR-095 · R17 全局材料身份、操作幂等与最终入选清单（2026-12-28）

- 决策：新 kit_items 使用 uuid4 全局 ID，channel/sort 只用于展示；旧 ID 不改。version 7 保存问题、入选清单和共享操作记录，操作表仅存语义摘要散列，不存正文或敏感输入。
- 幂等：operation_id 相同且语义摘要一致返回原资源，摘要变化 409；先占用操作键再做外部请求，运行中不自动重试。创建包及条目在同一短事务完成，模型调用不持写锁。
- 审核：编辑重新计算 status/needs_confirmation，占位和缺失原因不能靠原样保存或删除提示词清除，补齐需本人明确确认。定稿默认全选，也可显式排除，但至少一个入选条目且全部 ready；复制、定稿和 ZIP 共用最终检查。
- 影响与回退：新增可选契约字段和 version 7，旧材料按原 ID 只读兼容。异常时关闭交付、保留草稿；不通过导出或复制生成 submitted。R23 复用并扩展操作状态查询与中断恢复。

## ADR-096 · R18 单一有效事件集与兼容阶段记录（2026-12-28）

- 决策：看板、轮次与统计统一由有效事件集计算。更正先标记失效目标，再按发生/记录/稳定 ID 顺序重放；正常阶段只推进，只有明确更正或新轮次允许较早阶段。历史兼容阶段与真实事件取最高有效阶段。
- 兼容：旧 PUT 与事件写入使用同一 TrackingStore 事务。旧阶段变化写 legacy_snapshot，记录实际时间未知，不用 updated_at 冒充投递时间；真实事件已存在时阶段覆盖返回冲突。事件备注与岗位备注分离。
- 绑定与幂等：材料包必须 approved 且岗位/定稿/修订一致。version 8 记录 variant/other/unknown；attempt 和 event 均先比较语义指纹，expected_revision 不参与指纹，同键异时间或异内容 409。
- 影响与回退：新增 source_type 与共享操作记录用途，旧客户端和历史只读兼容。异常时关闭新写入并保留投影与事件历史，不恢复绕过事件的旧写入。

## ADR-097 · R19 提醒重排、观察截止与删除影响预览（2026-12-28）

- 决策：postponed 必须携带新 due_at 并归一为 open；旧无法判断新时间的 postponed 通过 version 9 的 needs_reschedule 单列，不自动填日期。提醒窗口互斥，API 查询与统计使用合法正区间。
- 统计：投递日期选样本，cutoff 决定后续事件是否已发生且有效；cutoff 与 to 分离，默认取实际观察时点而非未来边界。更正、撤回、未知和小样本继续按 R18 有效事件集处理。
- 删除：新增只读 deletion-impact，区分级联删除和保留的派生内容，默认建议归档；实际 DELETE 前再次确认，不修改历史报告、定稿或材料的保留语义。
- 影响与回退：新增 needs_reschedule 和只读契约，原提醒 ID、ICS UID 与删除接口兼容。异常时停用异常操作并保留原始时刻，不按猜测回填。

## ADR-098 · R20 本人证据归属与实投版本冻结（2026-12-28）

- 决策：面试个人业绩只能由当前题目的本人证据支持，JD 用于判断回应要求，不证明本人产出。辅助反馈使用 typed structured + private， grounded 保持本地可定位证据，模型不能消除本地未核实数字或术语。
- 追溯：version 10 给 interview_sessions 增加 variant_revision 及 attempt/run 索引；会话列表按岗位、轮次或报告恢复，旧会话不借用当前简历。
- 档案与页面：候选事实和材料命中只能先保存 pending，明确来源和定位后才由本人确认。公司资料写操作直接使用响应更新列表，不依赖 busy 状态下重新拉取。
- 影响与回退：新增只读列表和可选修订字段，模拟练习仍不写 application_events。关联失败时保留旧面试卡和本地练习，关闭辅助入口即可回退。

## ADR-099 · R21 工作区状态、按需加载与公开能力配置（2026-12-28）

- 决策：历史详情以匹配依据为默认分区，材料与面试按需挂载；技能解释不再随挂载自动调用。岗位卡片直达复用当前简历与提交锁，缺简历时按需读取并引导。
- 状态：hash 只保存 view/run_id/job_index/section，不包含正文、偏好、临时令牌或会话号。列表按工作区加载，写入定向更新；公开 `/health/capabilities` 仅提供 max_jobs，不暴露密钥或模型地址。
- 影响与回退：不改公共分析 Schema、评分或数据库。可按工作区独立回退布局，保留已修复的授权、数据归属和按需触发。

## ADR-100 · R22 结构化评分分母与显式处理顺序（2026-12-28）

- 决策：评分 1.3 权重和归一规则不变，新增可选 score_explanation 表达配置/实际权重、贡献和缺项原因；不从旧自然语言解释反推，缺字段的历史报告保持原展示。
- 优先级：显式 ready→confirm→needs_info→conflict→followup，组内按意向、有效截止、过期、未知、原分和原索引稳定排序；分类先于跟进状态、错误、硬冲突、待确认与可准备，有限证据不推断硬冲突。
- 影响与回退：新增可选解释字段和前端排序入口，不修改原始 job_index 或历史分数；可关闭新排序和解释入口，保留原分与原报告。独立人工盲评集未凑足时不声称真实排序改进。

## ADR-101 · R23 物理尝试计量与有界恢复（2026-12-28）

- 决策：每次实际请求记录 llm.attempt_finished，逻辑完成只作一次汇总；失败和传输重试都计数，token 按全部响应聚合。受控 SDK 隐式重试改由应用层按配置管理，json_object 是显式别名。
- 操作与流：generation_operations 只暴露状态/类型/资源/时间，不返回正文；材料与轮次复用。断连停止订阅但后台可继续，终态由 operation.finished 标识，客户端先查再重试。
- 缓存：进程内有界 LRU，键包含组件/模型/结构化方法，命中与淘汰可追踪。历史快照与过期语义不变，失败不缓存异常。

## ADR-102 · R24 接收确认驱动的扩展交接（2026-12-28）

- 决策：扩展目标只允许 HTTP 回环根路径，保存配置直接拒绝非法值。打开标签、收到预览和用户带入是不同状态，开页成功不代表交接完成。
- 恢复：session storage 是恢复事实源，包含 tabId/origin/session/期限；后台唤醒后按当前 URL 检查，60 秒内最多三次确认尝试，错误导航与过期清理。页面收到预览后回复同一 session，重复确认幂等。
- 隐私与回退：确认不赋予保存/分析权限，不记录正文、完整 URL 或 session；满容量保留草稿。故障可关闭交接并回退手工复制，真实 BOSS 和 Edge 未实测不标已支持。

## ADR-103 · R25 连续证据、启动降级与交付边界（2026-12-28）

- 决策：以同一临时 SQLite 的连续业务链作为交付验收，分别覆盖空库和构造 v5 库，再创建应用实例核对历史；19 个审查 ID 必须由真实收集并执行的测试支持，静态发布检查不替代业务场景。
- 启动：默认本地核心检查，缺密钥或权重时保留历史、档案与本地导出；完整 doctor 独立验证模型、向量、重排和知识库。`/health/capabilities` 只公开 max_jobs。
- CI 与证据：扩展独立任务，连续 API+SQLite 纳入离线工作流，失败产物只含合成数据。真实 MV3、模型替身、真实模型、真实站点和容器分栏记录，未执行项保持未验证。
- 回退：先备份并恢复演练，再切换应用/静态资源/数据库；按功能关闭辅助入口或新写入，保留历史和本地路径。Docker daemon 不可用只阻断容器实测，不改写为部署成功。

## ADR-104 · 最终补漏：分析操作恢复与实投界面闭环（2026-12-28）

- 存档分析与即时分析新增可选 operation_id，复用 generation_operations；同键同载荷返回原资源或状态，异载荷 409，存档资源与完成状态同事务写入。即时只记录 detail_token，过期仍 410。
- ApplicationTimeline 向看板发送 job_id/attempt_id，定向刷新当前岗位、提醒与统计并移动焦点，保留其他草稿。版本与材料只在打开时间线时读取，真实 submitted 才显示已投版本；会话按 attempt/run 恢复。
- LibraryPanel.opened 与 useJobPilot.savedRun 统一为 selectedRun；旧材料包可 fork 为新草稿，确认事实作为独立待审条目写入对应章节，不挂到无关项目。
- 单次结构化物理请求最多 3 次，传输重试也计入；16 分钟后的即时快照不可用，恢复接口不返回正文。

## ADR-105 · 外部验收的证据隔离与容器降级口径（2026-12-28）

- 决策：远端 CI 以推送提交对应的实际 run/job 结论为准；容器验证由 `scripts.verify_container.py` 独立复跑，不用旧镜像、API fixture 或本机注入测试代替容器结果。实测 `f96d8ba` 的 run 52300603198 两个 job 均 success，冻结盲评集检查纳入 offline。
- 隔离：合成历史只由注入服务预置；容器使用独立临时 SQLite、HTTP 回环端口和不可用 LLM 回环地址，模型权重只读挂载且禁止联网下载。报告保留镜像 ID、非 root 用户、检索命中、导出摘要与重启一致性，不把历史预置写成真实 GLM 容器分析。
- 降级：没有模型权重时允许向量检索返回受控 `MatchCalculationError`，历史读取与本地定稿导出必须继续可用；不用空检索或固定分数掩盖故障。验证数据必须足以判断正文，长度阈值按实际最小合成夹具设置。
- 影响与回退：无运行 Schema、评分、数据库或依赖变更，仅新增验证入口与证据。异常时删除本次随机命名的测试容器，保留用户容器、镜像和真实数据库；后续真实模型、真实站点及人工标签继续分项记录。

## 2026-12-28 / 真实 GLM 合成输入复核（无新增运行决策）

- 使用当前配置 `glm-5-turbo` 和脚本合成数据完成首次/重复双岗、即时分析、技能解释与本地检索，五项均通过；6 次物理调用记录输入 6289、输出 791 tokens，重复对比新增调用 0。
- 一次 JD 技能分类标记未通过校验，沿用既有受控修复与不可核验字段过滤，不修改 Schema、grounding 或评分规则。该次结果只证明此合成链路可运行，不转化为独立人工质量指标。

## ADR-106 · 真实站点验证遇安全重定向即停止（2026-12-28）

- 决策：真实 BOSS 只读验收记录最终导航端点与页面可读状态；若公开岗位重定向到平台安全验证，不再用弹窗注入、更多请求或修改权限尝试提取，结果标为 `platform_limited`。安全验证限制不等于真实交接通过，也不泛化为平台永久不支持。
- 工具：使用本机 Edge 和独立临时 profile，脚本优先通过扩展 action API 打开弹窗，CDP 只作测试回退。原始 HTTP 状态不能单独证明页面可读，必须同时检查最终 URL、正文与扩展权限目标；日志不保存完整 JD 或会话参数。
- 影响与回退：不修改生产 manifest、主机权限、页面提取或交接契约，只新增显式真实站点验收入口。真实 BOSS 的提取、确认与带入保持未验证；合成 MV3 回归继续独立执行，用户正常浏览器能公开访问页面后可复跑同一命令。

## ADR-107 · 双人独立盲评的冻结、复核与有效分母（2026-12-28）

- 冻结：`blind-ranking-2026.1` 使用合成后端、前端、数据分析三方向，各 10 组三岗对比；15 个完整简历来源按 family 分入 dev 18 组或 holdout 12 组，不跨集合。数据集、指南和 manifest 记录 SHA-256，变更必须新建版本。
- 盲法与独立性：A/B 两份 CSV 使用不同确定性顺序，不含 scenario、split、系统分数或模型建议。两名真实人员分别完成 90 行并签署不同的代号、完成时间、独立声明和无模型辅助声明；模型输出不得充当人工标签。
- 复核：先比较两份原始标签，relevance/rank/hard_conflict/insufficient_info 任一项不同即进入 review.csv。每项分歧必须有最终标签、复核人、时间和理由；全部完成后才计算模型预测与指标，保留集结果不得用于回头改标签。报告保存两份标签、独立声明与复核表的 SHA-256，成功后 manifest 才转为 completed 并记录报告摘要。
- 口径：NDCG@3、Spearman、top1 分母分别报告；分数并列的 NDCG 使用平均增益，无法计算时保留 null 和分母 0。硬冲突以复核标签为准，unclear 单独排除，漏报率只以人工正例为分母；另报 1.1/1.3 top1 变化与可比岗位对逆序。
- 影响与回退：不改运行 Schema、评分、数据库或依赖，新增 eval、空白标注包、测试和 CI 冻结检查。当前独立声明与标签为空，状态保持 pending_two_independent_people；临时单元测试标签只验证计算链路，不构成人工证据。
