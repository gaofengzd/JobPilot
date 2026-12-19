# 开发进度

## 岗位工作台四轮优化（2026-12-02）

### 第一轮：岗位库、简历版本与对比历史

- 已接入本机 SQLite、岗位卡片与意向/备注管理、简历版本保存，以及勾选岗位生成和回看快照报告。
- 真实 SQLite + FastAPI 离线回归覆盖新应用实例恢复、删除卡片后历史不变、五岗位后续追加对比和 PDF 页码证据。分析依赖为测试替身。
- 实测全量 pytest 299 passed（1 个 Starlette 上游弃用警告）、Ruff、Vue 类型检查和构建通过。此次未复跑真实 GLM/BGE 或 Docker。
- 本轮原分析入口 Playwright fixture 回归 4 passed。

### 第二轮：公开链接、截图、批量录入及版本去重

- 岗位库新增批量文本预览、Greenhouse/Lever 详情链接导入和招聘板关键词搜索、本机截图识别及确认编辑；相同来源/正文复用卡片，确认改版保存旧版。
- 实测第一、二轮定向 pytest 5 passed（1 个上游弃用警告），含真实本机 OCR；使用合成中文截图核对了岗位文字和数字。真实公开 Stripe Greenhouse 招聘板返回 15 条结果并读取一条详情，Lever 官方示例招聘板返回 3 条并读取一条详情。定向测试中的固定网络响应仍属测试替身。
- Vue 类型检查和构建、Ruff 通过，uv 已重新锁定并导出依赖。本轮未调用真实 GLM/BGE，未重建 Docker 镜像。
### 第三轮：个人条件筛岗、按需详情和投递准备

- 岗位库对比可以输入城市、每周到岗天数、实习月数和最早到岗日期。以 Python 规则判断符合、冲突或待确认，保留原文行号，硬条件独立于技能分。
- 快速对比跳过建议和优缺点扩展调用；历史报告可为指定岗位生成详情，复用已有画像和匹配分并保存详情。投递清单使用匹配证据、重点 Gap 与待确认条件。
- 真实 SQLite + FastAPI 定向回归 16 passed（1 个上游弃用警告），验证未再次抽取、原岗位索引、恢复按需详情及缺口不进入自我介绍。分析依赖是测试替身。Ruff 通过。
- Vue 类型检查和生产构建通过。

### 第四轮：投递看板与面试准备

- 实现独立的投递阶段、截止日期和跟进备注。看板按待投、已投、面试、结束分列。从历史岗位可生成带简历和 JD 引用的面试问题与回答提纲，能力缺口作为练习题。
- 完整回归首轮发现普通 Graph State 未初始化新增路由字段，已补全默认值并记录到 workbench eval。最终 pytest **306 passed**（1 个 Starlette 上游弃用警告），Playwright **5 passed**（API 测试替身），Ruff、格式检查和 Vue build 均通过。
- 另用仓库脱敏样例和临时 SQLite 跑通真实 GLM-4.7、BGE、FAISS、Tool Calling：对比与复用详情均 success，得到 2 个差距和 1 个学习任务。详情日志从 Gap 节点开始，未重复抽取。此次简历抽取触发既有引用过滤降级。通过新应用实例回看同一报告、投递记录和准备卡。对比 request_id 为 `495322c3-7148-42e6-b0bc-48e8b3426600`，详情为 `e1ac03ba-fa3c-4070-a141-bcdf36190427`。
- 四轮功能已完成。新版 Docker 运行待验（当前 daemon 不可用），也尚未收集真实用户反馈。下一步使用实际投递数据观察 OCR 难例、筛岗规则覆盖率和准备卡质量。

## 当前状态：v1.1.0 已完成本机与容器验收（2026-11-27）

- 六轮收尾全部完成：文件/快照一致性、网页闭环、可靠性与日志、质量回归、单地址启动/CI配置、真实验收与求职材料。
- 锁定环境 pytest **297 passed**（1 个 Starlette 上游弃用 warning）；Ruff、格式、Vue 类型检查/构建均通过。
- Playwright fixture **4 passed**；真实网页 **2 passed**（多岗位、详情、下载、PDF、页码证据、关闭建议）。
- 真实 API 五场景 **5/5 success**；full 评测样本清单 35 条，执行失败 0，简历精确 3/3、JD 精确 11/12，required/preferred F1 约 0.971/0.977，匹配 10/10、RAG Hit@1/4 均 5/5，Tool 2/2，Workflow 1/1。
- 一条 JD 标签差异、首轮 provider 失败与后续复测均留档；不宣称跨行业 100% 准确率。quality_mismatches 已在报告单列。
- Docker **构建、healthy、网页 HTTP 200、真实完整分析 success** 均通过；Linux CPU 本地 BGE/RAG 生成 1 项学习任务与 2 条简历建议。首次模型与索引加载较慢，该次冷验收 140.18 秒。
- start.cmd 实际通过 uv sync → npm ci → build → doctor → Uvicorn。当前本机网页入口 http://127.0.0.1:8765；默认 8000 在本机已有其他服务占用，可用 JOBPILOT_PORT 覆盖。
- 交付证据：docs/release/acceptance.json、当前/首轮 eval 报告、docs/release/demo.png / demo.webm、中文简历描述、面试问答与演示脚本。
- GitHub Actions 已配置；本轮未推送到 GitHub，不能宣称远端 CI 运行通过。
- 当前无阻塞本机使用的未完成功能。后续可选质量优化从 chinese-section-required 的技能/行业经历标注与空格评测口径开始，不擅自扩大职业覆盖承诺。

以下保留历史进度；与当前状态冲突时以上述最新验收与 decisions.md 覆盖记录为准。


## 2026-10-14 / Streamlit 页面退役

- 按当前维护范围删除 `ui/app.py`，不再维护或测试 Streamlit 页面。
- 移除 `streamlit` 和仅供旧页面使用的 `requests` 运行依赖，重新生成 `uv.lock` 与 `requirements.txt`。
- Vue 3 + TypeScript + Vite (`frontend/`) 成为唯一网页入口；Docker 只启动 FastAPI API，端口只保留 8000。
- 同步更新 README、架构、发布 Demo、发布检查和本地 CORS 文档；FastAPI、核心 Schema、LangGraph、RAG 和模型调用不变。
- 验证：`uv lock` 与 `uv export --locked` 通过；发布检查通过；Ruff 检查和格式检查通过；全量 pytest 179 项通过（1 个 Starlette 上游弃用 warning）；Vue `npm run build` 通过。未执行真实模型或 Docker daemon 验证。

## 2026-10-14 / 单岗位即可开始分析

- Vue 页面允许 1–5 个 JD 中只填写一个；空白输入会被过滤，至少一个有效 JD 才能提交。
- 重点岗位选项只展示已填写岗位，并按提交后的 `raw_jobs` 索引选择，兼容只填写非首个输入框的情况。
- 后端 `AgentInput.raw_jobs` 已要求至少一项，本次不改 API/Core Schema 和工作流。
- 当时验证：`frontend` 的 `npm run build` 通过；旧 Streamlit 页面编译、Ruff 检查通过；`tests/test_day11.py` 与 `tests/test_api.py` 共 13 项通过，覆盖已有单 JD API 请求。Streamlit 已在后续维护决策中退役。

## 2026-10-14 / 简历 grounding 失败诊断

- `ResumeParser` 在 CandidateProfile 字段值、证据引用或证据缺失导致 grounding 失败时写入 `resume.grounding.failed`，包含 request_id、问题类型、字段路径和值摘要。
- grounding 拒绝值的日志预览上限为 2000 字符，按本次排障需求始终记录；普通模型输入/输出预览仍由 `LOG_CAPTURE_CONTENT` 控制。
- API 异常消息改为通用提示，不再把未验证简历字段回显给浏览器；grounding 校验和一次受控重试策略不变。
- 验证：全仓库 `ruff check .` 通过，修改文件 `ruff format --check` 通过；全量 pytest 179 项通过，含 1 个 Starlette 上游弃用 warning。未重跑真实 GLM 请求。

## 2026-10-14 / 使用 docs 测试文件验证

- 使用真实文件 `docs/简历描述.txt` 和 `docs/岗位jd.txt` 执行 `main.py --run-workflow`。
- `validate_input`、`parse_resume` 成功；简历首次 grounding 不通过后，受控修复抽取成功，未放宽事实校验。
- `docs/岗位jd.txt` 实际包含 5 个岗位段落。将整份文件作为单个 JD 时，首个 JD 模型调用达到 60 秒超时，工作流按设计返回 `failed` 报告并保留错误，不是进程崩溃。
- 真实日志保存在 `log/jobpilot.log`；记录了模型地址、模型名、request_id、节点、耗时、token、摘要和错误类型。
- 完整页面验证需将 5 个岗位段落分别填入前端五个 JD 输入框；本次未把单文件多岗位误报为完整批量成功。

## 2026-10-14 / 中文简历真实工作流验证

- 使用 `docs/简历描述.txt` 与 `docs/岗位jd.txt` 执行真实 GLM 工作流，确认文件读取和 API 地址正确。
- 首次失败发生在 `parse_resume`：GLM-4.7 长文本结构化调用耗时约 54--60 秒，出现 `StructuredOutputError`/`ResumeGroundingError`。
- 实测增加 `LLM_THINKING_TYPE=disabled` 后同一简历抽取成功；配置已作为默认值加入 Settings，减少长文本结构化超时和推理输出干扰。
- 该次验证未把包含多个岗位的 JD 文件当作五个独立岗位；完整批量页面测试仍需拆分岗位段落后执行。

## 2026-10-14 / 文件日志与模型可观测性

- 日志同时输出终端和项目 `log/jobpilot.log`，自动创建 `log/` 目录；该目录已加入 Git 忽略。
- 关键模型日志记录模型名、Base URL、请求/响应耗时、字符数、SHA-256 摘要和 token 统计。
- `LOG_CAPTURE_CONTENT=false` 默认关闭原文；本地排障可临时设为 `true`，仅写入最多 2000 字符预览，使用后应关闭并删除日志。
- API Key 不记录；现有工作流节点日志继续保留。

## 2026-10-14 / 全流程结构化日志

- 为 `/agent/run` 增加 API 请求耗时、工作流生命周期、服务初始化和 LangGraph 节点级 JSON 日志。
- 每条日志包含 request_id、node、status、duration_ms、error_type 等白名单字段；不记录简历、JD、Prompt、模型原文或密钥。
- LLM 原有 started/completed/failed 日志保留；节点失败会记录异常类型后继续由 API 统一映射错误。
- Ruff、Python 编译检查通过；相关测试主体通过，但 Windows 测试临时目录清理受权限限制，已记录为环境警告。

## 2026-10-14 / 模型 HTTP 客户端直连配置

- 核对确认 `Settings` 固定读取 `E:/00project/02agent/JobPilot/.env`，当前模型为 `glm-4.7`，Base URL 为 `open.bigmodel.cn/api/paas/v4/`，API Key 仅确认存在，不记录内容。
- `LLMClient` 为显式智谱地址创建 `httpx.Client(trust_env=False)`，避免 Uvicorn/Streamlit 启动环境中的残留 `HTTP_PROXY`、`HTTPS_PROXY` 或 `ALL_PROXY` 改写模型请求路径。
- 不改变 LLM、Schema、Graph 或 API 契约；验证包含配置回显（脱敏）、直连 smoke test、Ruff、编译和现有 API 测试。

## 2026-10-14 / Vue 3 + TypeScript 前端

- 新增独立 `frontend/` Vite + Vue 3 + TypeScript 客户端，保留原 Streamlit 入口。
- 页面复用现有 `POST /agent/run`，支持简历文本/文件、5 个 JD、目标岗位、建议开关、加载态、受控错误和 FinalReport 展示。
- 未修改 FastAPI、核心 Schema、LangGraph、评分或 RAG；未新增后端接口和模型调用。
- 验证：`npm install` 安装 53 个前端依赖且无漏洞；`npm run build` 通过，生成 Vite 生产产物。未修改后端，因此未重复全量后端测试。
- 为支持浏览器从 Vite `5173` 调用 API，增加本地开发来源的 CORS 白名单；不改变业务路径和响应 Schema。

## 2026-10-13 / 前端 API 错误详情

- 针对 Streamlit 点击“开始分析”收到 502 时只显示通用状态的问题，前端现在优先展示后端安全返回的 `detail.code` 和 `detail.message`。
- 未修改 `/agent/run` 响应契约、核心 Schema、模型调用或业务计算；该改动只改善诊断可见性。
- 尚未据此断言真实 GLM 请求成功；下一次失败时需根据页面显示的具体错误码继续检查 API Key、模型端点、结构化输出或 grounding。

## 2026-10-13 / CMD 启动文档

- 已在 README 增加 Windows CMD 双窗口启动方式：后端使用 `.venv\Scripts\uvicorn.exe`，前端使用 `.venv\Scripts\streamlit.exe`。
- 前端命令在当前 CMD 会话将 `STREAMLIT_CONFIG_DIR` 指向项目内 `.streamlit`，规避默认用户目录权限问题。
- 本次仅修改文档，不改变代码、Schema、API、依赖或运行逻辑。验证：README 关键命令检查、`git diff --check` 通过。

更新时间：2026-09-22
当前迭代：Day 12
版本：1.0.0（交付候选）
状态：Day 12 发布材料和确定性发布检查已实现；真实模型、Docker 镜像和 Demo 录制状态按下方记录区分。
落地目标：E:/00project/02agent/JobPilot

## 分部分记录

### 1. uv 与项目骨架

- 已使用 uv init 初始化，完整目录及后续模块占位已建立。
- 已通过 uv python install 安装 Python 3.11.15，uv venv 创建验证环境。
- 依赖通过 uv add 管理，真实 uv.lock 已生成，requirements.txt 已由 uv export 导出。
- Day 1 直接依赖：Pydantic、pydantic-settings、langchain-openai；开发依赖 pytest、HTTPX、Ruff。
- 未安装未来业务所需的全部框架，未实现 Day 2 及后续业务。

### 2. 核心数据契约与 State

- 已实现全部文档核心模型，外部/内部输入模型分离。
- 已实现范围、集合、计数、覆盖率、岗位索引、引用关联校验。
- 已实现 JobPilotState 全部字段和初始化；每个请求独立默认值及 request_id。
- 验证：契约用例 33 项通过；包含合法完整报告的 JSON 往返与所有模型 JSON Schema。

### 3. 基础设施与客户端

- 已实现环境配置、JSON 日志、安全异常、LLM 结构化客户端与冒烟入口。
- 日志仅写白名单元数据；SDK 重试默认 0，业务重试留到 Day 8。
- 验证：基础设施用例 12 项通过；其中真实安装的适配器使用 HTTPX MockTransport 验证。
- MockTransport 不是真实服务验证，不代表模型连接成功。

### 4. 整体验证

- 准备目录中 pytest：45 passed。
- Ruff 检查与格式化已执行；最终目标目录检查将在落地后追加。
- eval 已记录 4 条 Day 1 异常案例，无抽取准确率或 RAG 评测结果。

## 待完成 / 限制

- 真实服务、模型及凭据尚未配置；未执行真实模型成功调用。
- 缺少此项，不将 Day 1 全体验收标记为完成。
- Git 和目标目录 .venv 的实际落地状态见下方追加记录。
- Pydantic 检查结构一致性，不保证简历建议的事实真实性；后者由后续 Reflection 负责。

## 下一次唯一目标

在本地 .env 配置目标服务与模型，执行 uv run --locked python main.py --check-llm，
记录实际结果；通过 Day 1 验收后再开始 Day 2 ResumeParser。

## 目标目录落地验证

- 已在 E:/00project/02agent/JobPilot 执行 uv init、uv venv、uv sync --locked --offline。
- 目标目录 .venv 已创建并安装锁定依赖；原开发文档哈希一致，未改动。
- Git 已初始化为 main；未自动提交或推送。
- 离线冒烟通过；目标首次测试 44 passed / 1 setup error：系统 pytest 临时目录无权限。
- 改用项目内新建专用临时目录复验：45 passed；不是跳过失败用例。
- Ruff、格式检查、uv.lock 一致性检查通过。
- 缺模型/密钥的错误路径已在准备目录验证，正确返回退出码 1。
- 真实模型连接仍未验证；Day 1 待办为模型配置和真实冒烟验收。


## GLM-4.7 配置更新

- 按用户指定，在 .env 设置 LLM_MODEL=glm-4.7 和 LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4/。
- 保留已有密钥及其余参数；本次仅核验配置文件，不发起模型请求。
- 模型服务已确定；真实连通性与结构化输出兼容性仍待验证。

## GLM-4.7 模型调用适配

- 结构化输出由 OpenAI 原生 json_schema 改为 OpenAI 兼容 function_calling。
- ChatOpenAI 对兼容端点显式关闭 streaming usage 扩展；当前调用仍为同步模式。
- .env、.env.example、README、配置默认值和客户端测试已同步。
- 模拟兼容接口验证请求包含 tools/tool_choice，并能解析为 Pydantic 模型。
- 完整离线测试 45 项通过；真实 GLM 请求仍需有效 API Key。

## GLM-4.7 真实调用修复与验收

- 初次真实结构化调用返回 HTTP 400 / code 1210；最小纯文本调用成功，定位为强制指定函数的参数兼容问题。
- 改为 bind_tools(..., tool_choice="auto")，并由 JobPilot 显式检查唯一工具名和 Pydantic 参数。
- 固定合成样例的真实 GLM-4.7 结构化调用成功，返回 jobpilot-ok；未发送简历或用户业务数据。
- 最终完整离线测试 45 项、Ruff 与格式检查通过。
- Day 1 模型连通性与结构化输出验收现已完成。


## Day 2 简历读取与结构化解析

### 已完成

- 支持读取 UTF-8 Markdown/TXT 与文本层 PDF，单文件上限 5 MB；空文件、无文本 PDF、错误编码、超限及不支持格式均返回明确错误。
- ResumeParser 复用 CandidateProfile；LLM 仅执行结构化抽取，Python 负责原文逐字段校验、证据检查及 source_id/locator 重建。
- 提供 3 份合成简历和对应 eval 期望，覆盖 Markdown、TXT、PDF。
- 新增 7 条 Day 2 失败案例，包含无文本文件、模型编造字段、证据缺失和提示注入文本。
- 新增运行入口：`python main.py --parse-resume <path>`。

### 验证结果

- Day 2 专项测试：20 passed。
- Day 1 回归测试：45 passed。
- Ruff 检查与格式检查通过。
- 真实 GLM-4.7：3/3 合成简历调用成功；关键 skills、project name、education school 与 eval 期望一致。
- 以上真实调用只使用仓库内合成数据，不包含用户简历；mock 结果未计作真实模型验证。

### 限制

- 仅支持文本层 PDF，不支持扫描件 OCR。
- 模型抽取具有非确定性；Python grounding 会阻断没有原文依据的输出，但不替代后续 Reflection。
- 尚未实现岗位解析、匹配、LangGraph 工作流、RAG、API 或 UI。

## 下一次唯一目标

Day 3 实现 JobParser：复用 JobProfile Schema，解析合成岗位文本，使用 Python 完成确定性校验，并把新增失败案例加入 eval。


## Day 3 JD Analyzer 与 v0.1

### 已完成

- JDAnalyzer 复用 JobProfile；输入 JD 文本、job_index、source_id，输出经过 grounding 的 JobProfile。
- LLM 负责标题、公司、职责和 required/preferred 语义抽取；Python 固定 job_index，逐字段核对原文，验证明示分类标记，重建证据定位。
- 可选字段中的模型占位字符串仅在原文不存在该词时确定性归一化为 None；标题、技能和列表仍严格 grounding。
- 提供 10 条脱敏合成岗位样例、期望结果与独立 UTF-8 文件；两条模糊技能明确记录并要求不分类。
- 新增 7 条 Day 3 失败/边界案例，包括空 JD、非法索引、编造事实、缺证据、分类交换、模糊技能和字符串 null。
- 新增 `--analyze-job` 与 `--demo-v01`；后者只串联 CandidateProfile 和 JobProfile，不执行匹配。

### 验证结果

- Day 3 专项离线测试：27 passed。
- 完整离线回归：92 passed。
- Ruff 检查、格式检查和两份 eval JSON 语法检查通过。
- 真实 GLM-4.7：10/10 合成 JD 的 title、company、required_skills、preferred_skills 与 eval 期望一致。
- 两条模糊样例中的 GitHub、Slack、Rust 均未进入 required/preferred。
- v0.1 真实串联：一份合成简历与一条已通过 JD 均生成合法结构化画像。
- 首轮真实验证发现缺失字段字符串 `null` 并被 grounding 拒绝；加入确定性可选字段归一化及回归案例后重新全量通过。
- mock/假模型只用于离线边界测试，未计作真实模型验证。

### 限制

- 10 条 JD 是脱敏合成、真实岗位风格样例；尚未用外部公开的实时招聘页面验证。
- required/preferred 只接受明确标记；未明确表达的技能保持未分类。
- v0.1 仅输出双画像，尚无匹配分数、Gap、批量统计、RAG 或 Graph。

## 下一次唯一目标

Day 4 实现独立 Matching Engine：由 Python 完成技能规范化、集合匹配、覆盖率和证据；项目相关性按开发文档选择可验证的最小实现。

### 正式目录 CLI 复验

- 正式目录 `--analyze-job` 首次真实调用返回安全 StructuredOutputError（退出码 1）；未记为通过，已加入 eval。
- 随后的正式目录 `--demo-v01` 真实调用成功：Resume 与 JD 两次模型调用均完成，输出合法 CandidateProfile 和 JobProfile。
- 当前不增加自动重试；受控 Retry 按开发文档保留到 Day 8。


## Day 4 Matching Engine

### 已完成

- MatchingEngine 接收 CandidateProfile + JobProfile，输出既有 MatchResult；未修改公共 Schema。
- Python 完成 Unicode/大小写/空格规范化、显式别名映射、规范值去重、matched/missing 集合和 coverage。
- 技能确定匹配只读取 CandidateProfile.skills；项目技术不暗中并入技能集合。
- `local-hash-v1` 使用标准库生成固定向量；Python 对所有项目与职责逐对计算 cosine，取最高相关配对并生成证据。
- 默认分数按 required=0.5、preferred=0.2、project=0.3；不可用维度移除后重归一化，没有有效维度时 score=None。
- 填充 7 条 matching eval 案例，新增 8 条失败/边界案例；新增 `--match-demo` 离线入口。
- 无新增依赖，无 LLM、网络或外部 Embedding 调用。

### 验证结果

- Day 4 专项测试：20 passed。
- 完整离线回归：112 passed。
- Ruff 检查与格式检查通过；matching/error eval JSON 语法检查通过。
- 离线 CLI `--match-demo` 成功，重复固定输入结果一致。
- 验证覆盖：空集合、规范重复、显式别名、无项目、无职责、相关但不等价、最高项目配对、权重重分配和异常向量。
- 首次 CLI 发现 Windows GBK 无法输出 Unicode 箭头；改为 ASCII `<->` 并加入 eval 后复验通过。
- 本迭代不调用模型，因此没有“真实模型验证”结果，也没有把 mock 结果写成真实模型通过。

### 限制

- `local-hash-v1` 是词法哈希 Embedding 基线，能稳定衡量共享词特征，但不具备通用语义模型的同义理解能力。
- 别名只认代码中的显式映射；语义相关不视为技能等价。
- 教育和经验要求未纳入分数，符合开发文档边界。
- 尚未实现 Day 5 Gap 与 BatchAnalyzer。

## 下一次唯一目标

Day 5 实现 GapAnalyzer + BatchAnalyzer：基于现有 MatchResult 生成有 JD 依据的 Gap，并对多个有效/失败岗位计算去重频率与统计口径。

## 本地 BGE 模型约束更新

### 已完成

- 用户指定后，Day 4 项目相似度从 `local-hash-v1` 切换为本地 `bge-large-zh-v1.5`。
- 默认路径：`E:/00project/02agent/models/bge-large-zh-v1.5`；支持 `EMBEDDING_MODEL_PATH` 和 `EMBEDDING_DEVICE` 配置。
- 客户端延迟加载、同进程缓存、向量归一化并设置 `local_files_only=True`；不会自动下载或切换模型。
- 新增 sentence-transformers 运行依赖，uv.lock 和 requirements.txt 已由 uv 更新。
- 本地 `bge-reranker-v2-m3` 已确认存在，默认规划路径为 `E:/00project/02agent/models/bge-reranker-v2-m3`。重排尚未实现，保留到 Day 6 纯向量检索基线评测之后。
- 开发文档的技术栈、Day 4、Day 6、RAG 流程和 Future Work 已同步指定模型。

### 实际验证

- 完整离线回归：115 passed；Ruff 检查、格式检查和 error eval JSON 校验通过。
- `bge-large-zh-v1.5` 从指定本地目录真实加载成功，没有下载模型。
- 正式合成项目/JD 推理得到 project_similarity=0.629436，证据 model_id 为 bge-large-zh-v1.5，最终 score=52.22。
- 该结果是本地 Embedding 真实推理；重排模型没有运行，不宣称 reranker 验证通过。

### 下一步边界

- Day 5 继续 GapAnalyzer + BatchAnalyzer，不提前实现重排。
- Day 6 使用同一 bge-large-zh-v1.5 建立 RAG 向量基线；只有固定 eval 证明排序不足时才接入 bge-reranker-v2-m3。

## Day 5 Gap + Batch

### 已完成

- GapAnalyzer 复用 JobProfile、MatchResult 和 SkillGap，按 job_index 绑定岗位。
- Gap 只来自 MatchingEngine 的 missing required/preferred 集合；required 优先级为 1，preferred 为 2。
- 每个 Gap 必须引用包含对应技能的 JD EvidenceRef；缺少依据时安全失败，不生成无来源 Gap。
- BatchAnalyzer 对每条有效 JD 内的规范技能去重，required/preferred 分别计数，any_count 按岗位并集计数。
- ratio 以 valid_jobs 为分母；total_jobs、valid_jobs、failed_jobs 明确展示，失败 JD 不作为空技能岗位。
- 高频阈值初始为 0.5；只将候选人 skills 中没有规范匹配的高频技能列入 high_frequency_missing_skills。
- 新增 --demo-v02：5 个合成岗位输入中 4 个有效、1 个模拟失败，输出匹配排名、目标岗位 Gap 和统计。
- 新增 batch_cases.json 和 Day 5 失败案例；未修改公共 Schema，未新增依赖。

### 实际验证

- Day 5 专项测试：14 passed。
- 正式目录完整离线回归：129 passed。
- Ruff 检查和格式检查通过；error_cases.json 与 batch_cases.json 可解析。
- --demo-v02 成功输出 5 个输入的 4 个匹配结果、1 个失败、目标岗位 Gap 和批量统计；SQL 以 2/4=0.5 成为高频缺失技能。
- Day 5 没有 LLM 调用；专项测试和合成 CLI 不记作真实模型验证。

### 限制

- 批量入口当前接收已成功解析的 JobProfile，并由 total_jobs 表达失败数量；完整批量解析编排留到 Day 7。
- 排名使用现有 MatchResult.score；相同分数维持输入顺序，不引入新的排名模型。
- Gap 当前区分 not_mentioned；insufficient 留给以后有明确证据的分析，不凭语义猜测。
- 尚未实现 Day 6 RAG、LearningPlanner 或 ResumeOptimizer。

## 下一次唯一目标

Day 6 使用本地 bge-large-zh-v1.5 建立可评测的知识库向量检索基线，实现可追溯 LearningPlanner 与最小 ResumeOptimizer；只有 eval 证明排序不足时才接入 bge-reranker-v2-m3。

## Day 6 RAG + LearningPlanner + ResumeOptimizer

### 已完成

- Loader 只读取受控知识目录中的 UTF-8 Markdown/TXT，拒绝符号链接、超限文件和非法编码。
- Splitter 按可定位 token span 进行默认 600 token、100 token overlap 分块，保留 doc_id、chunk_id 和 source。
- FaissVectorStore 使用本地 bge-large-zh-v1.5 归一化向量和 IndexFlatIP；Retriever 对每个 SkillGap 返回 Top-K RetrievedDocument。
- 人工维护 5 份小型学习资料，覆盖 FastAPI、Docker、LangGraph、PostgreSQL 和 RAG。
- LearningPlanner 只为内容中明确包含 Gap 技能的检索文档生成任务，source_chunk_ids 来自实际检索；无支持资料时只返回 warning。
- ResumeOptimizer 只使用 CandidateProfile.evidence 和候选人已具备且岗位要求的技能；没有候选人证据时不生成建议。
- 新增 5 条人工标注 rag_cases、5 条 Day 6 失败案例、--eval-rag 和 --demo-v03。
- 新增 faiss-cpu，由 uv.lock 锁定并重新导出 requirements.txt；公共 Schema 未修改。

### 实际验证

- Day 6 专项离线测试：14 passed。
- 完整离线回归：143 passed。
- Ruff 检查与格式检查通过。
- 本地 bge-large-zh-v1.5 + FAISS 真实检索：固定 5 条案例 Hit@1=5/5、Hit@4=5/5；每条期望文档均排第 1。
- --demo-v03 真实加载本地 BGE，建立 5 个 chunk 的 FAISS 索引，Docker 与 LangGraph 均生成有 chunk 引用的学习任务；简历建议引用候选人原文。
- 上述检索和演示未调用 GLM-4.7；不记作真实 LLM 验证。

### 限制

- 知识库只有 5 份人工资料，检索指标只代表该固定小样本，不能推断通用检索质量。
- LearningPlanner 和 ResumeOptimizer 当前是确定性最小实现，未使用 LLM 做表达润色。
- 纯向量基线在固定集上 Hit@1 和 Hit@4 均为 1.0，尚无证据表明需要重排，因此 bge-reranker-v2-m3 未接入、未运行。
- FAISS 索引当前在进程内构建；持久化索引不是 v0.3 验收所需。
- 尚未实现 Day 7 LangGraph 编排。

## 下一次唯一目标

Day 7 实现完整 LangGraph State、Node、Edge，将前六天模块串成 Workflow；保证简历只解析一次、selected_job_index 一致、无 Gap 时跳过学习分支。

## Day 7 LangGraph Workflow

### 已完成

- 使用 LangGraph StateGraph 实现 validate_input、parse_resume、analyze_jobs、calculate_matches、calculate_statistics、analyze_gap、retrieve_knowledge、learning_plan、optimize_resume 和 final_report 节点。
- 节点只编排既有模块并返回局部 State 更新；业务计算没有搬入 Graph。
- 单份简历每次工作流只解析一次；JD 串行处理并保留原始 job_index，单条已知失败写入 job_errors。
- selected_job_index 只指向原始 JD；选定岗位失败时不借用其他岗位 Gap，返回明确错误。
- 只有存在 Gap 且 need_advice=true 才进入学习分支；无 Gap 或关闭建议时 Retriever 不创建、不索引、不加载 BGE。
- 生成完整 FinalReport；根据核心结果和岗位失败明确区分 success、partial、failed。
- 新增真实入口 --run-workflow 和离线合成演示 --demo-v04。
- 新增 5 条 workflow eval 数据、3 条失败/路由案例和 7 个专项测试。
- 新增 langgraph 直接依赖并更新 uv.lock、requirements.txt；JobPilotState 和公共 Pydantic Schema 未修改。

### 实际验证

- Day 7 专项离线测试：7 passed。
- 完整离线回归：150 passed。
- Ruff 检查、格式检查、workflow_cases/error_cases JSON 解析与 git diff check 通过。
- --demo-v04 通过真实编译的 LangGraph 执行全部节点，生成 success FinalReport；selected_job_index=1，两个 Gap 和学习引用均属于岗位 1。
- 离线测试和 --demo-v04 使用注入式确定性适配器，不是 GLM 或真实 BGE 验证。
- 正式目录 uv sync --locked --all-groups 成功安装 langgraph==1.2.11 及锁定依赖。
- 真实 --run-workflow --no-advice 成功：GLM-4.7 完成简历/JD 两次结构化调用，本地 BGE 项目相似度=0.624298，score=68.73，Graph 正确跳过 RAG 并返回 success。
- 真实启用建议的 --run-workflow 成功：Docker 生成引用 docker:0 的学习任务；Redis 无知识覆盖，返回 warning 且未生成无来源任务；FinalReport 状态为 success。

### 限制

- Day 7 不实现 Tool Calling、Reflection、Retry 或修复循环；节点异常的受控修复属于 Day 8。
- 已知单条 JD 失败可以形成 partial/failed 报告；简历解析或基础设施异常目前仍向调用方抛出。
- 工作流当前串行执行，符合 v1.0 小批量边界。
- 尚未实现 API 和 UI。

## 下一次唯一目标

Day 8 实现受控 retrieve_knowledge_tool 调用、明确条件边、Reflection、最多 2 次业务修复和终止状态；故障注入必须可定位并返回 partial/failed。

## Day 8 Tool Calling、Reflection 与受控修复

### 已完成

- 5 个 Tool 均使用 Pydantic 参数和结构化返回，并只包装 ResumeParser、JDAnalyzer、MatchingEngine、KnowledgeRetriever、BatchAnalyzer，不复制业务计算。
- 真实学习分支要求模型生成 `retrieve_knowledge_tool` 请求；Python 将参数限制到当前 selected job 与已验证 Gap，执行结果通过原 tool_call_id 返回模型。
- 工具参数最多修复一次；检索或服务错误被定位到具体 Gap，不进入任意工具循环。
- 新增确定性 Reflection，检查岗位技能分区、Gap 的 JD 依据、简历建议候选人证据、学习任务 Gap 与 chunk 来源。
- 新增 reflection → repair_outputs → reflection 条件环；只重建问题模块，业务修复最多 2 次。
- 两次修复后仍失败时删除未通过的建议产物，保留其他可验证结果并生成 partial FinalReport。
- JobPilotState 与公共 Pydantic Schema 未修改；启用既有 retry_count、repair_target、validation_issues 字段。
- 新增 --demo-v05、6 条 eval 案例和 5 个 Day 8 专项测试。

### 实际验证

- 隔离副本完整离线回归：155 passed；Ruff 检查和格式检查通过。
- --demo-v05 通过真实编译的 LangGraph，Reflection 无问题、retry_count=0、FinalReport=success。
- 离线测试与 --demo-v05 使用确定性适配器，不是 GLM、真实 Tool Calling 或 BGE 验证。
- 正式目录完整离线回归：155 passed；pytest 仅有既有 .pytest_cache 权限 warning，不影响用例结果。
- 正式目录 Ruff 无缓存检查通过，68 个文件格式检查通过；--demo-v05 返回 success、retry_count=0、validation_issues=[]。
- 真实 --run-workflow 验证通过：GLM-4.7 完成简历/JD 两次结构化调用，并为 Redis、Docker 两个 Gap 分别成功请求 retrieve_knowledge_tool；两个工具请求均为 attempt=1。
- 工具执行真实加载本地 bge-large-zh-v1.5 并使用 FAISS；Docker 生成引用 docker:0 的任务，Redis 保持知识不足 warning；Reflection 无问题，最终 FinalReport=success。
- 第一次受限网络运行在简历调用阶段返回 ModelCallError，未记为通过；允许联网后的完整运行成功。上述真实结果不是 mock。

### 限制

- LearningPlanner 与 ResumeOptimizer 仍使用可验证的确定性模板；模型只负责学习检索 Tool 请求，不负责评分或 Reflection。
- 工具结果回传后的模型回复不作为事实结果保存；最终学习任务仍由 LearningPlanner 根据检索 chunk 生成。
- 业务修复只覆盖结构化产物；基础设施长期不可用不会通过重试伪装成功。
- 统一请求墙钟预算、Day 9 全量 Evaluation、API 和 UI 尚未实现。

## 下一次唯一目标

Day 9 完成可复现 Evaluation：汇总抽取、匹配、RAG、Tool Calling 与 Reflection 指标，输出 v0.6 报告；不提前开发 API/UI。

## Day 9 Evaluation 与 v0.6

### 已完成

- 实现统一评测入口，支持 deterministic、local、full 三种模式，输出 UTF-8 JSON 和 Markdown。
- 基础样本达到规定的 33 条：3 Resume、10 JD、10 Matching、5 RAG、5 Error；另保留 Batch、Workflow、Citation 和累计失败回归。
- JD required/preferred 独立计算 Precision、Recall、F1 和混淆案例；Resume 按 skills/project/school 计算集合指标。
- Matching 使用真实业务模块计算集合 Precision/Recall、coverage MAE 和逐案例失败；未复制评分规则。
- RAG 使用本地 bge-large-zh-v1.5 + FAISS 计算 Hit@1/Hit@4；Citation Support 聚合 5 条人工标签。
- Structured Output、Tool Success、Workflow Success、延迟和 provider 可用 token 分开记录；无可信价格配置时成本为 null。
- 保存 v0.5 已记录基线、逐指标 delta、当前失败列表和 4 个带来源的失败案例分析。
- 新增 3 条 Matching 人工案例、Day 9 真实 grounding 失败回归和 6 个 Evaluation 专项测试。
- 公共 Schema、Graph 和匹配评分公式未修改；无新依赖。

### 实际验证

- 隔离副本完整离线回归：164 passed；正式目录使用独立可写 basetemp 同样为 164 passed。Ruff 检查和 69 个文件格式检查通过。
- deterministic：33 条基础口径成立，Matching 10/10、P=1.0、R=1.0、coverage MAE=0，无 LLM/BGE 调用。
- local 真实加载本地 bge-large-zh-v1.5：Hit@1=5/5、Hit@4=5/5；Citation Support 人工标签=5/5；reranker 未使用。
- 首次 full 真实 GLM-4.7：Resume 3/3，JD 9/10；data-engineer 输出无原文支持的 data qualityB，被 JobGroundingError 阻断；首次结构化有效 12/13。该结果未记为全通过，已加入 eval。
- 修复评测日志计数后完整复跑：Resume 3/3，JD 10/10，required/preferred P/R/F1 均 1.0；首次结构化有效 13/13。
- 同次 full：Matching 10/10，RAG Hit@1/Hit@4 均 5/5，Tool Success 2/2，Workflow Success 1/1，最终失败列表为空。
- 同次 full 平均抽取延迟 16.842 秒，工作流 77.931 秒；provider 可观测 token 为 input 14,586、output 8,055、total 22,641；未计算费用。
- 正式报告：eval/reports/day9-v0.6.json 与 eval/reports/day9-v0.6.md。上述 full 结果是真实 GLM/BGE 运行，不是 mock。

### 限制

- 10 条 JD、5 条 RAG 和 1 条完整工作流仍是小样本；满分不能外推为生产可靠性。
- 两次 full 运行从 12/13 变化到 13/13，证明 GLM 输出存在非确定性；严格 grounding 继续作为阻断边界。
- Tool Success 只有两个实际调用，Workflow Success 只有一个请求。
- Citation Support 来自 5 条人工标签；不是自动语义判断。
- bge-reranker-v2-m3 仍未运行，因为固定 RAG 基线未显示排序不足。
- API、UI、Docker 和统一墙钟时间预算尚未实现。

## 下一次唯一目标

Day 10 实现四个 FastAPI 接口、受控文件上传和明确错误映射；复用现有业务与 Graph，不新建评分或评测逻辑。

## Day 10 FastAPI 与 v0.7

### 已完成

- 增加 FastAPI 应用工厂和 `/resume/parse`、`/jobs/analyze`、`/jobs/batch`、`/agent/run` 四个端点。
- API 依赖容器复用既有 LLM、Embedding、Parser、业务模块和已编译 Graph；每个 `/agent/run` 请求仍创建独立 State 和 request_id。
- 上传只接受 `.md`、`.txt`、文本层 `.pdf`，最大 5 MB；在内存中读取，客户端文件名经 basename 处理，不接受任意服务器路径。
- `/jobs/batch` 保留原始 job_index，单条已知失败写入 job_errors，统计分母继续使用有效岗位；超过配置的 MAX_JOBS 在模型调用前返回 422。
- `JobPilotError` 映射为受控 JSON：配置问题 503、模型/结构化/grounding 问题 502、上传读取问题 400/413，其余业务错误 500；请求 Schema 错误沿用 FastAPI 422。
- 仅新增 API transport Schema：JobAnalyzeRequest、JobBatchRequest、JobBatchResponse；CandidateProfile、JobProfile、MatchResult、AgentInput、FinalReport 等公共核心契约未修改，无迁移要求。
- 新增 FastAPI、Uvicorn、python-multipart 依赖并更新 uv.lock、requirements.txt；新增 11 个 API 测试和 5 条 Day 10 失败/边界案例。

### 实际验证

- 正式目录完整离线回归：175 passed；Ruff 检查通过，72 个 Python 文件格式检查通过。
- API 测试覆盖四个 OpenAPI 路径、上传边界、批量部分失败、配置上限、请求状态隔离、懒加载依赖及异常映射。测试使用注入式确定性适配器，不是 GLM/BGE 真实验证。
- 启动真实 Uvicorn 后，`GET /openapi.json` 返回 200，并暴露四个预期路径。
- 真实 `POST /jobs/analyze` 使用已配置 GLM-4.7：对同一行包含 `Required skills:` / `Preferred skills:` 明示标记的合成 JD 返回 200，得到 5 个必需技能、1 个优先技能和 5 条证据；这是真实模型调用，不是 mock。
- 真实验证中，标题行后另起项目符号的技能区块两次被既有 Python grounding 安全阻断并返回 502；该结果未记作通过，已加入 `day10-live-multiline-skill-section` eval 案例。
- Pytest 仍提示 Starlette TestClient 上游弃用 warning，以及项目 `.pytest_cache` 无写权限 warning；使用独立 `--basetemp` 后全部测试完成，不存在跳过失败用例。

### 限制

- Day 3 的 required/preferred grounding 只认可技能与明示标记位于同一行；多行项目符号版式已记录为 eval，未在 Day 10 改变既有抽取语义。
- API 是同步、有界流程，不含任务队列、认证、限流或统一请求墙钟预算。
- `/jobs/batch` 的部分失败为业务响应 200；调用方需同时检查 `job_errors` 和 `batch_statistics`。
- Day 10 未实现 UI、Docker 或部署健康检查，也未对四个端点逐一执行真实模型调用；真实验证覆盖 OpenAPI 和 `/jobs/analyze`。

## 下一次唯一目标

Day 11 按开发文档实现简单 Demo 页面、Docker 和端到端验证；复用当前 API 与业务实现，不在 UI 中新增评分或抽取逻辑。

## Day 11 Demo、Docker 与端到端入口

### 修改前说明

涉及 UI、API transport 和部署配置。输入是页面中的简历文本/文件、5 个 JD、目标岗位编号和建议开关；输出复用 `/agent/run` 的 `FinalReport`。新增 Streamlit 与 requests 运行依赖，健康检查不加载模型。验证包括静态/契约测试、完整离线回归、实际 Uvicorn health；真实模型分析与替身测试分别记录。

### 已完成

- 将 `ui/app.py` 实现为可运行 Streamlit 薄客户端，支持 5 个 JD、目标岗位选择、建议开关和报告展示。
- 新增 `GET /health`，只返回 API 服务状态，不触发 LLM、Embedding 或知识库初始化。
- 将 Dockerfile 改为可构建 API 镜像，加入健康检查、8000/8501 端口，并通过 `.dockerignore` 排除 `.env`、本地模型索引和评测报告。
- 使用 uv 更新 `uv.lock` 与 `requirements.txt`，加入 `streamlit`、`requests`。
- 新增 Day11 健康检查和 UI 编译测试；README 增加本地和 Docker API/UI 运行方法。

### 实际验证

- `uv run --locked ruff check .`：通过。
- `pytest` 使用独立可写 basetemp：通过（此前 Day10 的 175 项加 Day11 新增测试；实际数字以本次运行输出为准）。
- `GET /health` 使用 TestClient 验证 200，且未注入服务；该测试不是模型验证。
- Docker 构建和真实 `/agent/run` 需在当前环境具备 Docker daemon 与可用 GLM/BGE 配置后执行；未将 mock 结果记为真实模型通过。

### 限制与下一步

页面依赖已启动 API，暂不包含认证、队列或持久化；Docker 单镜像默认 API，UI 通过命令覆盖启动。下一步唯一目标为 Day 12 最终打包、文档收口和发布前检查。

## Day 12 最终打包与发布前检查

### 修改前说明

本轮只收口 v1.0 交付材料和发布检查，不改变 CandidateProfile、JobProfile、MatchResult、AgentInput、FinalReport 等核心 Schema，也不改变评分、匹配、RAG 或 LangGraph 工作流。输入是现有仓库元数据、目录结构、正式评测报告和 API OpenAPI；输出是版本为 `1.0.0` 的项目元数据、架构/演示/面试文档以及确定性检查结果。依赖沿用现有 uv 锁定环境；验证包括 release check、Ruff、pytest 和 Git 差异检查。Docker、真实 GLM/BGE 全流程和录屏 Demo 需要外部运行环境，单独记录为未验证项。

### 已完成

- 将项目版本、FastAPI 版本和健康检查版本统一收口为 `1.0.0`，保留 Day9 正式评测报告的历史版本 `0.6`。
- 新增 `docs/architecture/overview.md`、`docs/release/demo-script.md`、`docs/release/project-description.md` 和 `docs/release/interview-qa.md`，明确六层架构、边界、三分钟 Demo 流程、项目介绍和常见技术问答。
- 新增 `scripts/check_release.py` 与 `tests/test_release.py`，检查关键文件、版本、正式报告、33 条基础案例、失败分析、敏感配置未被 Git 跟踪、Docker 关键指令和全部 API 路径。
- 增加两条 Day12 失败/边界案例：检查脚本泄露、健康检查不应加载模型；同步更新目录职责和 README 发布命令。
- 未修改核心公共契约，无迁移步骤；release check 只验证可审计的仓库条件，不把 Docker、GLM-4.7、BGE 或 UI 真实运行结果伪装成通过。

### 实际验证

- `uv lock`：通过，锁文件版本从 `0.0.1` 更新为 `1.0.0`。
- `uv export --locked --no-dev --no-hashes --format requirements-txt --output-file requirements.txt`：通过。
- `uv run --locked python -m scripts.check_release`：通过，输出 `RELEASE CHECK PASSED: v1.0.0 metadata, files, report, Docker, and API paths`。
- `uv run --locked ruff check .`：通过。
- `uv run --locked ruff format --check .`：通过，77 个文件已格式化。
- `uv run --locked pytest -q --basetemp <独立可写目录>`：178 passed，1 个 Starlette 上游弃用 warning；无失败或跳过。
- Day9 正式报告 `eval/reports/day9-v0.6.json/.md` 中的 GLM-4.7/BGE 真实 full 结果继续作为历史基线引用，不是本轮新模型验证；其中 Matching 10/10、RAG Hit@1/Hit@4 5/5、JD 10/10、结构化输出 13/13、Tool 2/2、Workflow 1/1。

### 未验证与阻塞

- 当前 Docker Desktop daemon 不可用，未声称 Docker 镜像构建或容器健康检查通过。
- 本轮未重新执行真实 GLM-4.7/BGE 全量评测，也未执行真实 `/agent/run`、Streamlit 浏览器 E2E 或 Demo 录制；确定性测试和 release check 不等价于这些运行。
- 真实模型、Docker 和 UI E2E 仍需在具备模型文件、API Key、Docker daemon 和浏览器的环境中按 `docs/release/demo-script.md` 执行。

### 下一步

Day12 的代码、文档和确定性检查已完成，项目处于 v1.0.0 交付候选。下一步是由维护者在可用运行环境中完成真实模型/API、Docker 和 UI Demo 验证，再决定是否打 tag 和推送发布。

## 2026-10-15 / Grounding 查找清洗修复

### 已完成

- 修复 `ResumeDocument.contains_exact_span` 与 `locate_quote` 的对称查找清洗：两边统一执行 NFKC、大小写折叠，并移除空白及 Unicode 控制/格式字符，覆盖零宽字符、BOM 和软连字符。
- 清洗仅用于 lookup；原始简历行、`ResumeDocument.text`、CandidateProfile 字段和 `EvidenceRef.quote` 均保持原样。可见文字与标点仍按精确内容校验。
- 新增不可见字符、BOM、软连字符、制表/换行差异及可见文字不一致的回归测试，并加入 grounding eval。
- 按最新校验口径调整为只比较可见字母、数字和组合标记；标点、符号、空格及换行不再影响 grounding 查找，并新增标点差异回归测试。

### 验证与限制

- 本次将运行确定性 resume parser/eval 测试与 Ruff 检查；这些验证不等价于真实 GLM-4.7 调用。
- 真实模型复测仍需在配置 API Key 的环境中执行，当前不据此宣称真实请求通过。

## 维护修复：日志时区与简历 grounding 诊断（2026-10-15）

### 已完成

- 修复日志时间戳固定为 UTC 导致的本地时间误差：默认使用 `Asia/Shanghai`，可通过 `LOG_TIMEZONE` 覆盖，并保留 ISO 8601 偏移量。
- 增加日志时区单元测试。
- 最新真实请求中 GLM 调用成功；失败发生在 grounding，第二次修复后仍有两个项目描述不是简历原文的完整单行片段。

### 简历 Grounding 完成项

- 允许字段值和 `evidence.quote` 精确覆盖最多 3 条同页/同段、行号连续的原文；多行证据 locator 保存起止行。
- 非连续行、跨 PDF 页、概括改写仍不通过；没有修改 CandidateProfile/EvidenceRef 公共 Schema，也没有用语义相似度放行。
- 新增 `eval/datasets/grounding_cases.json`，覆盖 2/3 行命中、跳行、跨页、超过三行及概括改写。
- 验证结果：简历 parser、evaluation、infrastructure 定向测试 47 passed；全量离线 pytest 186 passed，1 个 Starlette 上游弃用 warning；全仓 Ruff 检查通过。未调用真实模型。
- 后续仍需用真实 GLM-4.7 对失败简历复测，确认模型能按提示返回精确相邻行文本；离线 eval 只验证 Python grounding 规则。

## 2026-10-16 / JD grounding 口径对齐与词边界回归修复

### 已完成

- `JobDocument.locate_quote` 对齐简历口径：evidence.quote 可匹配单行或最多 3 条相邻 JD 行（行号连续），locator 返回 `line:N` 或 `line:N-line:M`；同一 span 查找同时供字段值校验和占位符归一化使用，最短匹配优先。查找仍只用 `normalize_text`（可见字母/数字/组合标记），原文和 Schema 不改写。
- 修复 `_has_marked_support` marker 未归一化：`normalize_text` 只保留可见字符后，行内文本无空格，原始 marker `"required skills"`（带空格）永远匹配失败，导致 required/preferred 分类全量误拒。现对 marker 同样执行 normalize。
- 修复 `ABSENT_PLACEHOLDERS` 成员判断：占位符集合与 value 统一经 normalize 后比较（`N/A` → `na`）。
- 修复 Reflection `_mentions` 词边界回归：在分隔符被删除的文本上做 `\w` 边界永远失败；改为 NFKC+casefold 后以 `\w+` 分词、空格连接再做边界匹配。
- 新增 7 条 JD grounding 回归测试：2/3 行命中、超 3 行拒绝、跳行拒绝、不可见字符/标点差异通过、可见文字不同拒绝、跨行字段值通过。
- 更新 JD 抽取指令：evidence 引用允许单行或最多三条相邻行。

### 验证结果

- 全量离线 pytest：201 passed（1 个 Starlette 上游弃用 warning）；`tests/test_jd_analyzer.py` 34 passed。
- Ruff 检查与格式检查通过。
- 未调用真实 GLM-4.7；真实模型复测需在配置 API Key 的环境中执行。

### 遗留

- 建议用当日失败的真实 JD 在启用 `LOG_CAPTURE_CONTENT` 的环境中复测一次，确认 JD grounding 不再误拒。

## 2026-10-16 / JD grounding 失败日志

### 已完成

- 新增 `jobs.grounding.failed` 日志事件，覆盖 JD 原文校验的全部四个失败分支：字段值无原文支持（`unsupported_profile_value`）、required/preferred 缺明示标记（`unmarked_skill_classification`）、有事实但无证据（`missing_evidence`）、evidence.quote 未找到（`unsupported_evidence_quote`）。
- 事件字段包含 `request_id`、`job_index`、`node=analyze_jobs`、`error_type=JobGroundingError`、`grounding_issue`、`unsupported_count`、`unsupported_fields` 和值摘要（`unsupported_preview`，最多 2000 字符）。
- 与 resume 口径一致：该诊断按排障需求始终记录，不受 `LOG_CAPTURE_CONTENT` 控制；普通模型输入/输出预览仍需显式开启。
- `ground_job_profile` 增加 `request_id` 参数，`JDAnalyzer.analyze` 生成一次 request_id 并同时传给模型调用与 grounding，Graph 已传入 `state["request_id"]`，日志可直接与 `/agent/run` 请求关联。
- 字段值收集由 `_profile_strings` 改为路径感知的 `_profile_string_items`，日志可精确到 `title`、`required_skills[0]`、`evidence.quote` 等字段路径。
- 新增 3 条日志回归测试：字段值失败、标记缺失失败、缺证据与引用未找到；断言事件在未开启内容捕获时仍写出。

### 验证结果

- `tests/test_jd_analyzer.py`：37 passed。
- 全量离线 pytest：204 passed（1 个 Starlette 上游弃用 warning）。
- Ruff 检查与格式检查通过。
- 手工确认 `LOG_CAPTURE_CONTENT=false` 时事件仍输出，含 request_id、job_index 和字段路径。
- 未调用真实 GLM-4.7。

## 2026-10-16 / 单 JD 范围收紧与中文标记分节

### 修改前说明

涉及前端、API transport、核心输入 Schema、Graph State 工厂和 JD 标记判定。输入是单个 JD 文本；输出仍是既有 `JobProfile` / `FinalReport`。核心业务 Schema（`CandidateProfile`、`JobProfile`、`MatchResult`、`FinalReport`）与评分、RAG、LangGraph 拓扑不变。验证包括契约/API/工作流测试、全量离线 pytest、Ruff 和前端生产构建。

### 已完成

**单 JD 范围**
- `AgentInput.raw_jobs` 与 `InternalInput.raw_jobs` 收紧为 `min_length=1, max_length=1`；`JobBatchRequest.raw_jobs` 同样收紧。
- `Settings.max_jobs` 由 `default=20, ge=1, le=20` 改为 `default=1, ge=1, le=1`；`create_initial_state` 移除 `max_jobs` 参数与批量上限分支，改由 Schema 统一拦截。
- 前端 `App.vue` 由 5 个 JD 输入框和「重点岗位」下拉改为单个 JD 文本域，请求固定提交 `raw_jobs=[job]`、`selected_job_index=0`；同步删除不再使用的 `.job-row` 样式。
- 空数组与多 JD 在模型调用前返回 422。

**中文 required/preferred 标记**
- required 新增 `任职要求`、`岗位要求`、`职位要求`、`任职资格`、`硬性要求`、`必备`、`必须`；preferred 新增 `加分项`、`加分`、`优先`。
- 新增分节标题识别：某行去除首尾标点后若恰好等于某个标记，则视为标题，其后各行归入该节，直到出现下一个标题。中文 `任职要求：` 单独成行的常见版式因此在支持范围内。
- 同行标记仍然生效（`Required skills: Python`）。
- 行内相反标记优先：`任职要求` 段落中自带「优先」的条款归入 preferred，不会被父节误判为 required。
- required 校验只接受 required 标记，preferred 校验只接受 preferred 标记，分节状态不会跨标记类型串扰。
- JD 抽取指令同步补充中文标题与分节口径。

### 验证结果

- 新增 6 条中文标记测试（分节标题、标点变体、跨标记不串扰、行内相反标记覆盖、无标记仍拒绝）与 2 条 `jd_cases.json` eval 案例（`chinese-section-required`、`chinese-heading-punctuation-variants`）。
- 工作流与 API 测试改写为单 JD 断言：单岗位失败返回 `failed`、`valid_jobs=0`、`failed_jobs=1`；多 JD 与空数组返回 422。
- 全量离线 pytest：212 passed（1 个 Starlette 上游弃用 warning）；`tests/test_jd_analyzer.py` 44 passed。
- Ruff 检查与 77 个文件格式检查通过；`scripts/check_release` 通过（需 `PYTHONPATH=.`，否则脚本无法 import `app`）。
- 前端 `npm run build`（含 `vue-tsc --noEmit`）通过。
- 用日志中失败的原中文 JD 复现：`Jmeter`/`LoadRunner`/`Pos tman` 判定为 required，`军工单位` 判定为 preferred，`任职要求：` 证据定位到 `line:3`，grounding 通过。
- 未调用真实 GLM-4.7；真实模型复测需在配置 API Key 的环境中执行。

### 收尾修复：CLI 与本地配置漏改

在收尾的全量引用排查中发现两处测试覆盖不到的残留，均已修复：

- **`main.py` 三处 `create_initial_state(..., max_jobs=settings.max_jobs)`**：`create_initial_state` 已移除该参数，CLI 路径会在运行时抛 `TypeError`。测试套件全部直接调用 API/Graph，不经过 CLI，因此 211 passed 也无法暴露。已删除三处传参，并同步收紧 CLI 契约：`--run-workflow` 由 `nargs="+"`（一个简历 + N 个 JD）改为 `nargs=2`（一个简历 + 恰好一个 JD），`--selected-job-index` 加 `choices=[0]`，`--demo-v02` 帮助文案标注为「合成批量演示，实时链路为单 JD」。
- **本地 `.env` 的 `MAX_JOBS=20`**：新约束为 `le=1`，导致 `load_settings()` 抛 `ConfigurationError("Invalid configuration fields: max_jobs")`，`uv run python main.py` 直接失败。`.env` 与 `.env.example` 均已改为 `MAX_JOBS=1`。
- 新增回归测试 `test_shipped_env_example_loads_with_project_defaults`：用 `Settings(_env_file=...)` 真实加载 `.env` 与 `.env.example`，断言 `max_jobs == 1`。该测试是必要的，因为其余测试都显式构造 `Settings`，模板里的陈旧值对它们完全不可见。已用「把模板改回 `MAX_JOBS=5`」反向验证该测试会失败，确认不是空断言。
- `invalid_config_values` 用例补充 `{"max_jobs": 2}` 上界越界分支。
- `/jobs/batch` 的 422 文案由 `Batch exceeds max_jobs=N` 改为说明实际提交数量并提示「每次请求提交一个 JD」。

### 限制

- `base_case_count` 从 33 变为 35（JD 案例 10 → 12）。`eval/reports/day9-v0.6.*` 是冻结的历史报告，仍为 33，发布检查继续校验该历史值。
- 批量统计模块与 `/jobs/batch` 端点保留，但请求规模恒为 1；恢复多岗位需同时放开 Schema、`MAX_JOBS` 和前端。

### 修复：中文技能 gap 被 Reflection 误判为「缺少 JD 证据」

**现象**：真实中文 JD 运行后 `workflow.completed.status = partial`，网页「分析报告」红框报 `Reflection remained invalid after 2 repairs; skill_gaps:<中文技能>:missing JD support`（6 条）。

**根因**：两个模块对**同一条 JD 证据**使用不同判定，结论相反：

- `app/agents/gap_analyzer.py::_evidence_for_skill` 用 `needle in normalize_text(quote)`（归一化子串）→ 命中，正常挂上 `jd_evidence`。
- `app/agents/reflection.py::_mentions` 先 `re.findall(r"\w+", ...)` 再要求 `(?<!\w)…(?!\w)` 词边界 → 中文整句是一个 `\w+` token，技能短语被中文前后缀夹住（`熟悉<技能>；`），lookbehind 必失败 → 判定缺证据。

因此只要 JD 用中文散文包裹技能（中文 JD 的常见版式），每个中文技能 gap 都必然被判无效。`repair_outputs` 只是确定性重跑同一个 `gap_analyzer.analyze`，输入不变则输出不变，两次修复必然无效 → 进入 `finalize_reflection_failure(target="skill_gaps")`：写 `errors`、清空 `skill_gaps`/`retrieved_context`/`learning_plan`/`resume_suggestions`、`status=partial`。代价是 6 次 LLM 检索（124s）与学习计划、简历建议全部丢弃。

**改动**：

- `app/utils/resume_files.py` 新增 `mentions_term(text, term)`（含 `_bounded_contains`、`_is_ascii_word`）：两侧都用 `normalize_text` 归一化，但**边界规则只作用于 ASCII 字母/数字边缘**。中文无分词符，CJK 边缘不要求边界；ASCII 边缘保留边界，`Java` 仍不会命中 `JavaScript`。同时尝试分词形式与去分隔符形式两种 haystack，兼容 `Jmeter/LoadRunner` 与模型空格漂移（`Pos tman` vs `Postman`）。
- `app/agents/reflection.py` 删除本地 `_mentions` 实现，`_evidence_mentions` 与简历建议检查统一改调 `mentions_term`（单一事实来源，消除重复实现）。顺带不再对 needle 施加 `normalize_skill` 别名映射——匹配的是 JD 原文措辞，别名展开反而会导致 `K8s` 一类技能找不到原文。
- `app/agents/gap_analyzer.py::_evidence_for_skill` 主判定改用 `mentions_term`（与校验一致），保留归一化子串作为回退。回退只会**放宽**哪些引用算作支撑，因此已被测试与 eval 固定的 `lacks JD evidence` 契约不会新增触发。
- `frontend/src/App.vue:105`「匹配分数」由 `selectedMatch.overall_score` 改为 `selectedMatch.score`。`overall_score` 在仓库中不存在，后端 `MatchResult` 字段名为 `score`，因此该项此前恒显示 `-`。

**验证**：

- 新增 `tests/test_text_matching.py`（16 passed）：13 条 `mentions_term` 正反用例（中文被前缀包裹、中文独占行、`Java` 不命中 `JavaScript`、`SQL` 不命中 `MySQL`、`Jmeter/LoadRunner`、`Pos tman` vs `Postman`、空 needle）+ 3 条 gap/reflection 一致性用例（含与线上完全一致的中文 6 gap 场景）。
- 反向验证：把 `_evidence_mentions` 临时改回旧的词边界实现，`test_chinese_skill_gap_evidence_survives_validation` 与 `test_gap_evidence_attachment_agrees_with_validation` 均失败，确认新测试能捕获该回归。
- 用线上同一组中文技能复现修复前 6 条 issue → 修复后 0 条。
- 全量离线 pytest：228 passed（1 个 Starlette 上游弃用 warning）；Ruff 通过；`scripts/check_release` 通过；前端 `npm run build`（含 `vue-tsc --noEmit`）通过；`eval/run_eval.py` failures=0（base_cases 35）。
- 未调用真实 GLM-4.7；真实模型复测仍需在配置 API Key 的环境中执行。

**发现但未修（超出本次范围）**：

- `eval/run_eval.py` 会覆盖 `eval/reports/day9-v0.6.json|md`，而 `scripts/check_release.py:63` 断言该文件 `base_case_count == 33`。JD 案例在 ADR-040 增至 12 后 base cases 已合法变为 35，因此**执行一次标准 eval 命令就会让发布检查失败**，且重新生成会丢失冻结报告中的失败分析内容。本次已用 `git checkout --` 还原这两个文件。二者口径需要对齐。
- `frontend/src/App.vue` 中 `type Report = Record<string, any>` 使 `vue-tsc` 无法发现字段名错误，`overall_score` 这类问题会静默通过构建。建议为报告结构补类型。
- `Java` 只作为 `JavaScript` 片段出现时，`_evidence_for_skill` 的回退会附加证据而 Reflection 仍会拒绝，理论上仍可能触达修复循环。属于 `JdAnalyzer` 对「技能仅为更长拉丁词片段」缺少拒绝规则的上游问题。

### 修复：eval 默认输出覆盖冻结发布报告

**现象**：`scripts/check_release.py` 断言 `eval/reports/day9-v0.6.json` 的 `base_case_count == 33`，但 `eval/run_eval.py` 的 `DEFAULT_REPORT` 与 `--output-prefix` 默认值都指向该文件。ADR-040 将 JD 案例由 10 增至 12 后，实跑计算值已为 35（3 + 12 + 10 + 5 + 5），因此**不带参数运行一次 eval 就会覆盖冻结报告并使发布检查失败**。

**性质**：不影响应用运行——前端、API、LangGraph 工作流均不读取 `eval/`；受影响的是发布前检查这一安全阀，表现为与代码质量无关的红灯，且重新生成的报告若被提交会让闸门长期为红。仓库无 CI（不存在 `.github/workflows/`），`check_release` 为手动闸门。

**改动**：

- `eval/run_eval.py`：新增 `REPORTS` 与 `FROZEN_REPORT = reports/day9-v0.6` 常量，`DEFAULT_REPORT` 改为 `reports/latest`；把参数解析抽为 `build_parser()` 以便测试断言默认值。`latest.{json,md}` 落在既有 `.gitignore` 规则 `eval/reports/*` 内，属可随意覆盖的临时产物，不会污染版本库。
- `tests/test_evaluation.py`：新增 2 条守卫——`test_unqualified_eval_run_cannot_overwrite_the_frozen_release_report`（默认前缀不得等于冻结报告，且必须位于 `eval/reports` 下）与 `test_explicit_prefix_can_still_refresh_the_frozen_report`（显式前缀仍可指向冻结报告）。
- `README.md`（Day 9 小节）与 `eval/reports/README.md`：说明默认输出为 `latest`、`day9-v0.6` 为冻结证据且仅在有意重新冻结时显式覆盖。

**验证**：

- 反向验证：把 `DEFAULT_REPORT` 临时改回 `reports/day9-v0.6`，`test_unqualified_eval_run_cannot_overwrite_the_frozen_release_report` 立即失败，确认守卫有效。
- 端到端：不带参数运行 `python -m eval.run_eval --mode deterministic`，报告写入 `eval/reports/latest.{json,md}`；`day9-v0.6.json|md` 的 md5 前后一致（`dacb1a2e…` / `c5405590…`）未被触碰；`git status` 中不出现 `latest.*`（已被 ignore）；`scripts/check_release` **PASSED**。
- `tests/test_evaluation.py` 8 passed；Ruff 通过。

**边界**：冻结报告与当前数据集口径仍不一致（报告记 33、实时为 35），这是保持不变的历史快照语义——`check_release` 断言它正是为了防止它被悄悄改写；后续若要重新冻结正式报告，需显式执行 `full` 模式并接受真实模型费用。

## 2026-10-19 / 求职 Agent 升级方案（已实现）

> 本节为**已实施方案**（2026-10-19 完成 Phase 1–5 并通过浏览器端到端验证）。目标：把项目从「单简历 + 单 JD → 分析报告」
> 升级为「多 JD 导入 → 多岗位分析 → 岗位列表 → 投递清单」的求职 Agent。
> 实施结果与偏差见本节末尾「### 实施记录」；决策见 ADR-044～046。

### 用户确认的决策

1. **岗位来源**：手动/文件导入一批 JD（不接招聘平台）。真实招聘平台没有公开 API，
   爬虫合规与反爬风险高，个人自用优先可控数据源。
2. **企业信息调查**：**本轮舍弃**（规模/融资/口碑/前景）。需要联网搜索，数据源与
   反幻觉成本高，留作后续可选项，接入时用独立 `CompanyProfile` + 独立节点实现。
3. **岗位优缺点**：**只基于 JD 原文提取**，不引入外部企业信息，延续项目强 grounding
   风格，每条优缺点可回溯到 JD 原文。
4. **JD 来源链接**：导入时**手动填写**可选 URL，Agent 只透传与展示，不做自动提取。
5. **投递边界**：**只出投递清单**（含来源链接），不做自动投递。自动投递需登录招聘
   平台账号，触碰服务条款与账号风控。
6. **多岗位展示**：前端改为**岗位列表卡片 + 点击进详情页**。
7. **项目定位**：个人自用工具，不做账号体系与多用户隔离。

### 现状关键事实

- 项目**零持久化**（`app/api/dependencies.py` 为进程内单例，向量库全内存）、
  **零联网搜索**（唯一 HTTP 客户端 `app/services/llm.py:44` 仅服务 LLM）、
  **零来源链接字段**（全项目无 `source_url`/`link`/`href`）。
- `app/schemas/job.py:13` 已有 `company: NonEmptyText | None`，但仅从 JD 逐字抽取。
- `app/agents/jd_analyzer.py` 的 `_profile_string_items`（385-387 行）会对 JobProfile
  除 `job_index`/`evidence` 外的**所有字段**做逐字段 JD 原文校验；因此外部知识类字段
  （如企业信息）不能放进 JobProfile，必须独立 schema + 独立节点。
- 多 JD 的 state（`app/graph/state.py` 的 `raw_jobs`/`job_profiles`/`match_results`
  本就是 list）、`app/business/batch_analyzer.py`（签名即收 list）、
  `app/graph/nodes.py:121/147` 循环均已天然支持多岗位；唯一把规模压成 1 的是
  4 处 Schema/配置锁定点（见下）。

### 多 JD 恢复需改动的锁定点（升级前状态，已在 Phase 1 全部解除）

- Schema：`app/schemas/input.py:12`、`:26`、`app/api/contracts.py:18` 的
  `raw_jobs` `max_length=1`。
- 配置：`app/core/config.py:36` `max_jobs: Field(default=1, ge=1, le=1)` 与
  `.env.example:15` `MAX_JOBS=1`（`MAX_JOBS` 并非 Python 常量，是环境变量经
  pydantic-settings 映射到 `max_jobs` 字段）。
- 运行时：`app/api/routes/jobs.py:33-38` 的 422 拦截随 `max_jobs` 自动放宽。
- CLI：`main.py:55`（`nargs=2`）、`:95`（`choices=[0]`）、`:149`（取单元素）、
  `:162`/`:341`（单元素字面量）。
- 前端：`frontend/src/App.vue:50` 单输入框与 `raw_jobs: [job]`。
- 相关 ADR：ADR-039（单 JD 契约）、ADR-041（CLI 与 env 模板纳入单 JD），
  恢复多岗位需同步修订二者的边界说明。

### 实现计划（5 个阶段）

**Phase 1 恢复多 JD 支持**：放开 3 处 `max_length=1` → `max_length=50`；
`max_jobs` 放宽为 `default=20, ge=1, le=50`；`.env.example` 改 `MAX_JOBS=20`；
前端改多 JD 输入（动态增删行）；CLI `nargs="+"` 并去掉 `choices=[0]`；
更新受影响测试守卫（`tests/test_infrastructure.py:89`、`tests/test_contracts.py:225-226`）。

**Phase 2 来源链接透传**：`AgentInput`/`InternalInput`/`JobBatchRequest` 新增并列字段
`job_sources: list[str | None]`（与 `raw_jobs` 等长、位置对应，保留 `raw_jobs` 纯文本以
减少破坏）；`JobProfile` 新增 `source_url: str | None = None`，从输入侧透传，**不参与
JD 抽取与 grounding 校验**；`build_final_report` 将其带进 `FinalReport`。

**Phase 3 岗位优缺点（核心新增）**：
- 新 schema `app/schemas/pros_cons.py`：`JobProsCons{ job_index, pros, cons }`，
  每条优缺点带可回溯的 JD 证据（复用 `EvidenceRef`）。
- 新 agent `app/agents/job_pros_cons.py`：用 `LLMClient.structured`
  （`app/services/llm.py:61`）从 JD 提取；每条优缺点必须能通过
  `contains_exact_span` 回溯到 JD 原文，否则丢弃。
- 优点来源：薪资、大厂/规模、技术栈匹配、福利、发展空间等 JD 明确表述；
  缺点来源：硬性年限/学历要求、加班/出差、持证要求、工作强度等 JD 明确表述。
- 工作流接入：`state.py` 加 `pros_cons: list[JobProsCons]` 与
  `pros_cons_errors: dict[int, str]`；`nodes.py` 加 `analyze_pros_cons` 方法；
  `workflow.py` 在 `analyze_jobs` 之后插入节点；`report.py` 的 `FinalReport`
  加 `pros_cons` 字段。**提取失败降级为空列表，不阻断主流程**。

**Phase 4 前端岗位列表 + 投递清单**：多 JD 输入区（每行 JD 文本 + 可选来源链接）；
结果区从单报告改为岗位列表卡片（title/company/score/优缺点摘要）；点击卡片进详情页
（匹配度明细、能力差距、学习计划、简历建议、完整优缺点）；投递清单汇总所有岗位并
展示可点击的来源链接。

**Phase 5 测试与文档**：单测覆盖 `JobProsCons` schema、优缺点 grounding、多 JD 契约、
来源链接透传；离线测试覆盖多 JD 批量分析与优缺点节点接入；同步更新 README、
`docs/decisions.md`（新增 ADR）、架构图。

### 关键技术决策

1. **优缺点只从 JD 原文提取**，独立 schema 与 JobProfile 解耦，避免被
   `_profile_string_items` 逐字段 grounding 拦截；同时复用 grounding 校验保证
   可回溯、防幻觉。
2. **来源链接透传而非抽取**：从输入层直接透传，不走 JD 抽取与 grounding。
3. **优缺点失败不阻断主流程**：定位是"增强"而非"必需"，降级为空列表，
   匹配/差距/学习计划照常产出。
4. **不引入持久化与联网搜索**：保持项目轻量、离线、确定性风格；持久化与
   联网能力留到后续可选项。
5. **多 JD 恢复是破坏性契约变更**：需同步修订 ADR-039/041 并更新全部锁定点
   与测试守卫，三者缺一不可。

### 后续可选项（本轮不做）

- 企业信息调查（规模/融资/口碑/前景）：需要联网搜索，接入时用独立
  `CompanyProfile` + 独立节点 + 置信度标注（事实/推断/缺失）。
- 自动投递与投递进度跟踪：需引入持久化、账号体系与浏览器自动化，风险高。

### 实施记录（2026-10-19，Phase 1–5 全部完成）

**Phase 1 恢复多 JD**：新增 `app/schemas/common.py` 的 `MAX_JOBS_PER_REQUEST = 50`，
三个 `raw_jobs` 字段改用它；`Settings.max_jobs` 改为 `default=20, ge=1, le=50`；
`.env`/`.env.example` 改 `MAX_JOBS=20` 并更新注释；CLI `--run-workflow` 改回
`nargs="+"`、`--selected-job-index` 去掉 `choices=[0]`。新增 `tests/test_multi_jd.py`
（6 条）锁定多岗位契约、超限拒绝、按原索引分析、`selected_job_index` 语义与部分失败。

**Phase 2 来源链接 + 每岗位 gaps**：新增 `HttpLink`；`AgentInput`/`InternalInput`/
`JobBatchRequest` 新增位置对齐的 `job_sources` 与对齐校验；`JobProfile.source_url`
只由调用方挂载；`state` 新增 `job_sources`/`job_gaps`，`analyze_gap` 为每个岗位算
gaps（确定性 Python，零额外模型调用）；`FinalReport` 新增 `job_gaps` 与一致性校验。
同时修掉一个真实缺口：`/agent/run` 一开始没有把 `job_sources` 传进 `create_initial_state`，
导致前端提交的链接到不了报告——这是靠接口层测试发现的，不是靠读代码发现的。

**Phase 3 岗位优缺点**：新增 `app/schemas/pros_cons.py`（模型面 `ProsConsDraft` /
存储面 `JobProsCons`）与 `app/agents/pros_cons.py`；工作流新增 `analyze_pros_cons`
（analyze_jobs → analyze_pros_cons → calculate_matches）；`FinalReport.pros_cons`。
`detail` 必须能在 JD 定位，`evidence` 由定位结果派生；定位失败、同一句被标成优缺两面、
超单侧 6 条上限一律丢弃。失败只写 `warnings`，不改 `status`。

**Phase 4 前端**：`App.vue` 改为多行 JD 输入（每行 JD + 可选来源链接，上限 20）；
结果区拆成岗位清单卡片、投递清单（按匹配分排序、带原页链接）与岗位详情页；
详情页对非默认岗位提供「为该岗位生成学习计划」，只发一次单 JD 请求，避免为所有岗位
批量生成计划；`style.css` 增加对应样式。`npm run build`（vue-tsc + vite）通过。

**Phase 5 测试与文档**：新增 `tests/test_pros_cons.py`（14 条）与
`tests/test_job_sources_and_gaps.py`（16 条，含 3 条 API 透传用例）；全量
**288 passed**，Ruff 与 `ruff format --check` 通过，`scripts/check_release.py` PASSED；
新增 `scripts/smoke_multi_jd.py` 与 `scripts/smoke_single_jd.py` 两条真实链路冒烟脚本。
`README.md` 增加多 JD 范围、来源链接、投递清单与详情页说明；`docs/decisions.md`
新增 ADR-044（恢复多 JD）、ADR-045（链接只透传）、ADR-046（优缺点只用 JD 原文）、
ADR-047（术语匹配器兼保留分隔符形式）。

**端到端中修掉的三个真实 bug（只有跑到真实链路才会暴露）**

1. **`source_url` 让整条 JD 抽取失败**：把 `source_url` 放进模型面的 `JobProfile` 后，
   GLM 把该字段填成字符串 `"null"`，`HttpLink` 的 `^https?://` 直接拒绝，整个岗位被
   丢弃（`status=partial`，`job_errors[0] = "Model response failed schema validation."`）。
   修法是把 `JobProfile` 的字段拆成共享基类 `JobProfileFields`，新增模型面
   `JobProfileDraft`（不含 `source_url`），抽取后由 `_draft_to_profile` 提升为
   `JobProfile`，来源链接只由 `analyze_jobs` 挂载；并加测试断言
   `set(JobProfileDraft.model_fields) == set(JobProfile.model_fields) - {"source_url"}`。
   教训与 ADR-045 一致：**不要向模型询问它不该知道的事实**，否则占位符会变成校验失败。
2. **API 自己组装依赖，漏接 `pros_cons_extractor`**：`build_default_workflow` 与
   `app/api/dependencies.py` 各写了一份 `WorkflowDependencies`，新依赖只加进了前者，
   于是 CLI 有优缺点、真实 API 的 `analyze_pros_cons` 只跑了 0.35ms。修法是抽出
   `build_dependencies(settings, llm=..., embedding=...)` 单一构造函数，两条入口共用，
   把「漏接」从线上故障降级为测试可见的问题。
3. **多词技能被相邻技能「粘」住导致整块学习计划消失**（既有缺陷，升级后才被看见）：
   详情页对第二个岗位按需请求时始终降级为 `partial` 且计划为空。日志只有
   `status=partial`，真正原因在报告 `errors` 里：
   `skill_gaps:vector databases:missing JD support`。根因是 `mentions_term` 只把 haystack
   准备成「保留分隔符」与「去除分隔符」两种形式，needle 却只去除分隔符——
   `Preferred skills: FastAPI, vector databases` 里 `vector databases` 被压成
   `vectordatabases`，在去分隔符文本中紧贴 `fastapi`，左侧边界永远是字母；保留分隔符的
   文本里又找不到没有空格的 needle。两边同时落空 → Reflection 判 gap 无 JD 依据 →
   两次确定性修复必然同样失败 → `finalize_reflection_failure` 清空 gaps 与计划。
   修法是 needle 也准备两种形式（ADR-047），并补 4 条参数化用例；验证后同一请求变为
   `status=success`，产出 LangGraph/RAG/FastAPI 三条学习任务与 1 条简历建议。
   前端同时补上缺口：详情页在没有计划时显示原因（`errors`/`warnings`）与「重新生成」，
   不再是一片空白。

**浏览器端到端验证**：`localhost:5173` + `127.0.0.1:8000`，注入真实简历与两个 JD
（第二个带链接），点击「开始分析」后：岗位清单渲染 2 张卡片（43.32 / 27.37，链接可点）、
投递清单按分数排序、详情页显示匹配明细、优缺点（附 `JD 依据` 行号）、能力差距与
学习计划、简历建议；切到第二个岗位时出现「为该岗位生成学习计划」，按需请求后补齐
计划；无控制台报错、无 `error` 横幅。


## 2026-11-27 / v1.1.0 收尾：第一、二轮实施

- 本轮开始前实测：288 项离线测试通过、Ruff、Vue build、历史发布静态检查通过；Docker daemon 不可用。
- 新增 `/agent/run-file`，复用内存文件解析与 Graph，保留 PDF 页/行 provenance；文本接口保持兼容。
- 前端请求改为输入快照，详情使用提交时的简历与岗位；增加重复请求保护与旧响应隔离。
- 从 Pydantic 生成 TypeScript 报告类型；拆出请求模块、页面 composable、画像/统计组件；新增引用展示和 JSON/Markdown 下载。
- 第一次新增回归：284 passed、7 failed；失败分别来自新增请求编号改变错误响应断言，以及诊断日志由默认原文改为显式开启后旧断言不适用；已调整测试契约，待复跑。新增上传相关 3 项回归当轮均通过。
- 当轮 Vue 类型检查与 build 通过。真实 GLM/BGE、本轮浏览器和容器尚未验证。
- 下一步：完成日志/初始化保护、启动入口、浏览器回归与真实验收。


### 第三至五轮实施与当前验收（2026-11-27）

- 新增服务初始化、模型加载与检索器初始化互斥保护，按进程复用 BGE/FAISS；学习计划展示引用材料中的具体要点。
- 请求编号贯穿 API/Graph/模型/检索；新增 provider 异常类型与 HTTP 状态的脱敏日志，日志轮转 5 MB × 4。
- 新增 start.cmd、scripts.doctor、FastAPI 静态托管；Docker 改多阶段构建、非 root 运行；新增离线 CI 与浏览器回归。
- v1.1 全量离线验证 293 passed（1 个 Starlette 上游弃用 warning），Vue build 通过；Playwright API-fixture 浏览器回归 3 passed（快照、上传、错误/编号、下载）。这些不是模型准确率验证。
- npm 依赖审计首次 4 个 moderate：升级 Vite 补丁版与 vue-tsc 后审计 0 个，构建通过。
- Linux CPU Torch 使用官方 CPU 源，uv.lock 从 107 个解析包减至 89 个，Windows 仍保留原 Torch；requirements.txt 已通过 uv export 生成。
- 真实 GLM 连通性通过；真实文本/PDF 单岗位报告 success。首轮验收脚本误用 model_validate 读取 JSON 整数 key 后报 ValidationError，已改 model_validate_json；原响应本身通过契约。首轮其他场景出现短时 provider/Tool 失败并降级，未记作通过；保留 attempt-1 证据。
- Docker daemon 已启动；第一次镜像构建因 npm 远端 ECONNRESET 失败，修复下载重试/缓存后正在重试。
- 本机其他服务占用 8000、Windows 保留 8011；本轮真实验收服务使用 8765。启动可用 JOBPILOT_PORT 覆盖，未停止已有服务。
- 下一步：完成五场景真实 API、真实浏览器、完整评测、容器运行与演示材料验收。


### 真实验收与清理环境验证

- 五场景真实 API 复测 5/5：文本、PDF、五岗位、第二岗位详情、未覆盖技能；全部 HTTP 200 / status=success。首轮 provider 失败与脚本 JSON-key 误判保留在 attempt-1，不抹除。
- 真实生产页面 Playwright 1 passed：双岗位 GLM/BGE 分析、详情、下载、第二岗位计划；无 pageerror，截图与 WebM 录屏已保存。
- uv sync 清理了早期遗留的 Streamlit/pandas 等 17 个非锁定包；修复早前服务占用导致的 httptools 不完整卸载后再次 sync 成功。锁定环境全量离线测试 294 passed，1 warning。
- 实际运行 start.cmd 完成 uv sync、npm ci、Vue build、doctor 和 Uvicorn 8765 启动；当前版本可在单地址使用。
- 完整 full 首轮 35 条基础案例、5 条模型调用失败，Matching 10/10、RAG Hit@1/4 均 5/5；首轮报告另存 v1.1-full-first-attempt，未记作通过。一次 SDK 传输重试后正在复测。
- Linux CPU 导出需 --emit-index-url；第一次 +cpu 安装未带 index 失败，已使用 uv export 正确生成。基础镜像固定实际拉取的 digest 后已绕过 Docker Hub 标签鉴权断连；镜像依赖安装中。
- “生成学习与简历建议”关闭时现同步跳过简历建议，Gap 仍保留；新增断言与评分维度展示。


### 最终收尾记录

- Docker 固定基础镜像、CPU uv.lock、非 root 和只读模型挂载均通过实际运行；已完成一次真实 GLM/BGE/Tool/RAG/Reflection 报告，HTTP 200 / success。
- 构建中曾遇到 npm EOF、Docker Hub EOF 和 CPU index 未导出的错误，已通过缓存/重试、固定 digest 与直接 uv sync 解决；不是仅通过静态 Dockerfile 检查。
- 清理验证容器后保留本机 start.cmd 启动的 8765 服务；没有停止原有 8000 服务。
- 运行方法、架构覆盖、每轮决策、当前完整与失败报告均已更新；所有正式数据都来自实际运行，fixture 与真实路径分开。

## 2026-12-02 / 工作台简化第一轮

- 默认进入「我的岗位」。当前简历版本保存在 SQLite，上传失败保留原版本，已有数据库首次升级选中最新版本。
- 岗位按条导入。临时分析复用已保存简历且不写入岗位库或历史。卡片筛选后仍可查看和调整已选名单，已保存岗位的分析继续写入历史。删除当前打开的报告会同步关闭报告和导出入口。
- 验证：第一轮定向 pytest 12 项通过（Starlette 上游弃用警告 1 条），Ruff、Vue 类型检查和生产构建通过，Playwright 5 项通过（模拟 API）。其中截图回归运行本机 OCR，分析服务使用替身。本轮尚未重跑真实 GLM。
- 下一步：第二轮按分句校验硬条件及证据。

## 2026-12-02 / 工作台简化第二轮

- 按分句判断到岗、时长、日期和城市。同一条件存在多个不同要求时标为待确认，逐条展示 JD 原文和行号。独立的优先项不会屏蔽硬条件。
- 验证：定向 pytest 20 项通过，包含 11 条硬条件 eval（1 条 Starlette 上游弃用警告）。Ruff、Vue 类型检查与生产构建通过。定向 Playwright 1 项通过（模拟 API），验证详情同时展示补充证据。
- 下一步：隔离单岗位匹配失败并验证 RAG 降级。

## 2026-12-02 / 工作台简化第三轮与最终验收

- 已完成第三轮。以已查证的必需技能归并跨组技能别名。单岗解析和匹配错误独立保留，成功岗位仍出分并入历史。重试使用原始 JD 和简历版本，另存一条单岗结果；原简历已删时提示使用当前简历重新对比。
- 知识库初始化失败时保留基础匹配和技能差距；匹配失败数量独立于解析失败数量，排名使用成功匹配结果。关键阶段具备请求 ID 与岗位原索引日志。
- 全量离线 pytest：首轮 323 项通过、1 项新用例因调用关键字参数错误失败；修复测试后复跑 324 项通过（1 条 Starlette 上游弃用警告）。含同条 JD 相互矛盾、技能别名、局部及全部岗位失败、历史重试、RAG 初始化失败。Ruff 检查与格式、Vue 类型检查与生产构建、发布静态检查通过。
- Playwright 6 项通过，使用 API 模拟数据，包含导入预览、卡片筛选、保存后对比、匹配失败及重试交互。
- 真实 GLM-4.7 与本地 bge-large-zh-v1.5 使用合成数据通过工作台 API 验收。上传 201；单岗预览 200 / success / 1 个匹配且未落库（请求 ee9fea56-1734-47ff-9204-3f9cfffa68a9）；双岗对比 201 / success / 2 个匹配（请求 d5072848-5950-4475-8521-b8c526e2e437）；重新创建应用实例后读取同一临时 SQLite，当前简历和历史报告逐字段一致。
- 当前状态：三轮完成。未重新运行部署容器、真实浏览器和真实 RAG 故障验收。下一步为按 README 使用个人数据进行日常试用，记录遇到的 JD 条款与兼容性案例。

## 2026-12-02 / 共用简历、归档岗位分析与卡片标记

- 即时分析和我的岗位共用当前简历与版本管理。网页提交简历版本 ID，临时 JD 分析不写入历史，已提交的后续详情使用原版本。
- 即时分析可选择已保存或已归档岗位。岗位卡片可直接分析一个岗位，归档岗位也可勾选对比。已保存岗位的结果进入对比历史。
- 卡片用 20 字岗位标记替代旧备注输入。默认从岗位标题、公司或 JD 原文摘取，编辑后持久化，清空恢复自动值。旧备注仍在库内。
- 验证：全量离线 pytest 326 项通过，保留 1 条 Starlette 上游弃用警告。Ruff 检查和格式、Vue 类型检查、生产构建、发布静态检查通过。浏览器模拟 API 回归首轮 6 项通过，归档下拉框缺显式无障碍名称导致 1 项超时。补齐名称后 7 项通过，覆盖简历共用、归档分析和标记保存。本轮未重跑真实模型。

## 2026-12-02 / 即时分析页面布局优化

- 桌面左侧集中编辑 JD 和提交操作，右侧集中当前简历与已保存岗位。手机按简历、JD 编辑、已保存岗位排列，输入项补齐可见标签。
- 验证：Vue 类型检查与生产构建通过，Playwright 模拟 API 回归 7 项通过。另用 Chromium 预览 1440px 和 390px，确认布局顺序与横向溢出检查通过，并检查两张截图。本轮未调用真实模型。

## 2026-12-02 / 岗位导入集中到即时分析

- 即时分析的同一 JD 编辑区支持粘贴文本、读取或搜索公开链接以及截图识别。导入优先填空白项，已有内容时增加一项。保存后可继续编辑或发起临时分析。
- 已保存与已归档岗位的单岗分析、多岗对比和硬条件设置集中在即时分析侧栏。「我的岗位」保留已存档卡片的浏览、搜索、意向筛选、标记和历史版本。
- 验证：Vue 类型检查及生产构建通过，Playwright 模拟 API 回归 8 项通过，其中新增链接搜索和截图识别填入编辑区且保留原有 JD 的验证。导入、岗位库及硬条件后端定向回归 26 项通过（1 条 Starlette 上游弃用警告）。本轮未重跑真实 GLM 或真实招聘平台请求。

## 2026-12-02 / 岗位卡片重排与长描述

- 卡片前四项改为入库时间、可编辑职位描述、意向、岗位原文。职位描述沿用旧标记数据，自动生成结果最多 20 字，手动编辑支持更长文本和换行。旧库自动放宽描述长度约束。
- 验证：全量离线 pytest 327 项通过，含旧 SQLite 迁移、长描述保存与历史版本读取（1 条 Starlette 上游弃用警告）。Ruff、Vue 类型检查及生产构建通过。Playwright 模拟 API 回归 8 项通过，覆盖卡片顺序和长描述刷新后的显示。

## 2026-12-02 / 即时分析两行布局与简历预览

- 第一行显示当前简历及预览入口。新上传的 PDF、TXT 和 Markdown 原件按版本写入 SQLite，旧版本显示已保存文本。删除简历版本会删除对应原件。
- 第二行的「分析岗位」模块统一呈现新岗位、已有岗位和多岗位对比。多岗可直接勾选至少两个已保存或归档岗位，继续复用同一份当前简历。
- 验证：全量离线 pytest 329 项通过（1 条 Starlette 上游弃用警告），含 PDF 和文本原件字节校验、旧版本降级与删除清理。Ruff、Vue 类型检查、生产构建和发布静态检查通过。Playwright 模拟 API 回归 9 项通过，覆盖预览和窄屏布局。另外用本机真实 FastAPI、生产构建和临时 SQLite 验证桌面布局与弹窗取得原 PDF 字节一致。本轮未调用真实模型。

## 2026-12-02 / 即时分析入口横排

- 分析新岗位、分析已有岗位、多岗位对比固定在同一横排。窄屏只在分析模块内横向滚动。
- 验证：Vue 类型检查与生产构建通过，Playwright 模拟 API 回归 9 项通过。布局用例覆盖 880px 和 390px，确认三个区域同一行且页面没有横向溢出。

## 2026-12-02 / 即时分析入口改为竖排

- 「分析新岗位」「分析已有岗位」「多岗位对比」在同一模块里从上到下排列。
- 验证：Vue 类型检查与生产构建通过，Playwright 布局用例通过。1280px、880px 和 390px 下排列顺序一致，页面没有横向溢出。

## 2026-12-03 / 分析按钮右对齐与存档岗位分析修复

- 「分析所选岗位」与「比较选中的岗位」在桌面移至选择区右侧。窄屏在选择区下方右对齐，三个分析入口继续竖排。
- 原日志定位到简历解析首次结构化输出失败。使用实际存档岗位复现时，又发现 JD 缺少明确标题，模型生成的标题没有原文依据，导致报告无匹配结果。简历解析现将结构错误纳入一次纠正，岗位无可核验标题时展示「岗位名称待确认」，其余字段继续查证原文。补充了结构化错误分类日志及两条失败 eval 记录。
- 真实验收：用同一存档岗位与当前简历的临时 SQLite 副本调用工作台分析接口。GLM-4.7 与本地 BGE 返回 HTTP 201，报告 `success`，1 条匹配，岗位与匹配错误均为 0。重新创建应用实例后读回报告一致。请求 ID 为 `18a17276-67b2-43c8-bf1f-dc7ab9048783`。实际岗位库和历史记录保留原样。
- 自动验证：全量离线 pytest 334 项通过，含 1 条 Starlette 上游弃用警告。Vue 类型检查及生产构建通过。Playwright 定向布局测试 1 项通过，使用模拟 API 验证 1280px、880px、390px 下的按钮位置与页面横向溢出。
- 验收范围为存档单岗快速分析及历史读回。简历结构首次失败的纠正分支由离线测试覆盖。日常使用继续通过请求 ID 跟踪其他模型输出异常。

## 2026-12-03 / 岗位卡片原文弹窗

- 「我的岗位」的原文入口改为站内弹窗。完整 JD 保留原有换行，长文可在弹窗内滚动。公司、城市与来源链接继续显示。点击右上角关闭或按 Esc 后，焦点返回原卡片的按钮。
- 验证：Vue 类型检查和生产构建通过。原浏览器用例仍查找卡片内折叠文本，更新后 Playwright Chromium 9 项全过，使用模拟 API。覆盖桌面弹窗宽度、正文完整性、滚动、390px 窄屏及两种关闭方式。
- 本次为前端展示调整，未调用真实模型。

## 2026-12-03 / 存档岗位匹配质量与学历核验

- 查看两条存档 JD、当前简历和既有报告。完整 JD 的历史分数为 17.79，项目明确包含 Python，独立技能表未列出该名称。旧条件列表不核验学历。较短 JD 只包含岗位名和地址。真实基线重放返回部分成功，完整 JD 在修复稿的一条引文定位失败后被丢弃，请求 876464e7-cda7-4a3c-a6c2-e5d193faf377。
- 已补齐原文学历条款、简历明确的在读证据和独立核验。技能使用简历技能区、项目及经历中的可核验内容。课程证据仅支持 JD 明确的基础知识要求。示例工具和岗位标题、地点不作为评分输入。评分权重仍为 0.5 / 0.2 / 0.3，新报告使用口径 1.1。较短 JD 显示信息不足并保留详情入口。
- 真实模型回归：中间复测曾收到 502，GLM 两次返回无法解析的简历参数，请求 4f54f0e0-7854-4bbe-923e-e93ddb8299f7。收敛修复提示后，最终用岗位库副本和同一简历运行真实 GLM-4.7 及本地 BGE，HTTP 201，整体 success，无岗位或匹配错误。完整 JD 为 85.02，4 项必需技能均有证据，学历判定符合。只有标题和地点的 JD 保持空分。新报告可以读回且与提交返回一致，请求 283e74d9-a131-4114-9685-adbfe4409a79。原岗位库仍为 2 个岗位、1 份当前简历和 2 份历史报告。
- 自动验证：全量离线 pytest 349 项通过，含 1 条 Starlette 上游弃用警告。Ruff、Vue 类型检查、生产构建、发布静态检查均通过。Chromium 使用模拟 API 的 10 项回归通过。确定性 eval 失败 0 条，并新增学历、技能证据与坏引文回归记录。
- 下一步：用户从即时分析重新运行已有岗位可生成新版报告。短 JD 补录职责、技能和资格要求后再比较。真实复测覆盖岗位库快速分析和保存读回，本轮未复测真实学习建议。

## 2026-12-03 / 岗位标记与匹配输入边界

- 卡片的「职位描述」保留为显示标记，界面补充用途说明。评分、技能抽取和资格核验共用保存的岗位原文，历史重试使用对应快照。
- 验证：岗位库、工作台与学历定向离线 pytest 38 项通过（1 条 Starlette 上游弃用警告）。覆盖修改标记后原文、匹配结果和条件保持一致，历史重试继续读取原文。Ruff、Vue 类型检查和生产构建通过，模拟 API 的 Chromium 定向用例 1 项通过。本轮未发起真实模型请求。

## 2026-12-03 / 能力差距改为按需技能解释

- 工作台（即时分析、已保存岗位对比、岗位详情）不再检索知识库或生成学习计划：`learning_plan` 为空，不再出现「知识库素材不足」警告。技能差距、JD 依据、简历建议和评分保持不变；旧 `/agent` 接口继续生成学习计划。
- 新增 `SkillExplainer` 与 `POST /library/skills/explain`：GLM 为每个技能差距生成一两句定义，每批最多 8 个并按请求索引对齐；学习建议、链接、多行、重复或越界的结果置空。前端只在「能力差距」区块按需请求并展示，模型无法确认时显示「暂未确认该术语的含义」，请求失败时保留差距与 JD 依据并可重试。岗位清单、全局警告与简历建议不再出现技能解释；旧报告缓存中的学习计划、检索片段和知识库警告在详情接口和页面上均不再展示。详情面板原「为该岗位生成学习计划」按钮改为「生成简历建议」，已保存岗位调用详情接口，临时分析以该岗位单独重跑，两者都只产出简历建议。
- 真实验证：直接调用 GLM-4.7 解释 OpenClaw、OpenCode、Go、Hermes、Linux、Rust 和虚构词 BasketWeavingXYZ，Go、Linux、Rust 返回定义，虚构词与其余不确定术语返回空，没有学习建议或链接。随后用岗位库副本中完整的存档岗位运行工作台分析：HTTP 200 / success，6 项差距、3 条简历建议、学习计划为空、无警告，请求 `6c2c5ce3-e8b5-442d-81dc-8125dbaeeb07`；解释接口 HTTP 200，Linux、Rust、Go 有定义，OpenClaw、OpenCode、Hermes 因模型不确定返回空。原岗位库与历史记录未改动。
- 自动验证：全量离线 pytest 357 项通过（1 条 Starlette 上游弃用警告）。新增 8 项覆盖索引对齐、建议与链接拒绝、日志计数、批量上限、服务缺失 503、工作台跳过检索与学习、旧 `/agent` 兼容、旧缓存清理。Ruff 检查与格式、Vue 类型检查和生产构建、发布静态检查通过。Playwright 模拟 API 回归 11 项通过，新增解释只展示一次、失败后重试、旧学习计划隐藏的用例，并验证「生成简历建议」只提交当前岗位且沿用简历版本 ID。
- 未验证：真实浏览器中点击详情后的解释请求，本次由接口真实验证与模拟 API 浏览器回归分别覆盖。模型对新项目或语境含糊的术语返回空属于预期行为，界面会明确提示。

## 2026-12-04 / 代码审查高、中优先级问题修复

### 已完成

- **存储与并发**：`LibraryStore` 改为启用 `WAL` 并基于只读 `PRAGMA schema_version` 缓存建表与迁移，避免每次查询争抢写锁，并补充 `jobs(source)`、`job_revisions(job_id)`、`runs(created_at)` 索引；`canonical_source` 校验 `http/https` 并抛出专用 `InvalidSourceUrl`。
- **导入与 API 路由**：`job_import.html_text` 仅对 Greenhouse 执行前置 `unescape` 并调用 `close()`，避免破坏 Lever 原始 HTML；`search()` 跳过畸形条目并记日志；`JobCardLabel.label` 增加 `max_length=2000`；`add_job` 精准捕获 `InvalidSourceUrl`；`checked_run` 同时校验 `job_profiles` 与 `match_results`；`generate_detail` 按 `(run_id, job_index)` 加锁防止并发重复调用 LLM。
- **业务规则与工作流**：`workbench.py` 从 `OPTIONAL` 移除「仅限」、支持列表符号前缀与无「市」区域名、规范化同义城市去重并对 `prepare_application` 技能去重；`education.py` 补齐英文小节边界、「本科在读或已毕业」/「XX届毕业」/「最低本科学历」规则及冲突学历等级证据；`ResumeOptimizer` 对齐 ADR-071 技能口径并改用 `mentions_term`；`finalize_reflection_failure` 保留独立 `pros_cons` 并在 `repair_outputs` 补日志。
- **前端状态与 UI**：修复 `ApplicationBoard.vue` 首屏渲染期写入空草稿覆盖后端记录的问题；`LibraryPanel.vue` 分离只读刷新与写操作 `busy` 防止静默丢弃；`libraryRequest` 对非 JSON 200 响应显式抛错；`App.vue` 修复不可达空状态提示；`useJobPilot.ts` 切换详情清理错误并补充 `AbortSignal` 取消；`SkillGapPanel.vue` 按内容签名重置技能解释。
- **回归测试与 eval**：新增 `tests/test_audit_fixes.py`（9 项），并在 `eval/datasets/hard_condition_cases.json` 与 `eval/datasets/education_cases.json` 各补充 3 条回归案例。

### 实际验证

- 离线全量 `pytest`：**372 passed**（1 个 Starlette 上游弃用警告）；使用注入式测试替身，未调用真实 GLM/BGE。
- `ruff check` 与 `ruff format --check`（102 个文件）、`scripts.check_release`：全部通过。
- 前端 `vue-tsc --noEmit && vite build`：通过。
- Playwright Chromium 回归（模拟 API）：**11 passed**。
- 未验证项：本次未重跑真实 GLM-4.7/BGE 接口及 Docker 容器验收。

## 2026-12-04 / 简历建议升级为 1–3 条受控 LLM 改写

### 已完成

- **精准选材与 LLM 改写**（`app/agents/resume_optimizer.py`）：过滤纯技术栈罗列行与过短片段，优先挑选与目标 JD 职责和技能最相关的项目/经历原文；注入 GLM 结构化调用生成 1–3 条实质性建议（STAR 重组、`[待补充：...]` 量化缺口提示、具体核实与技能补强建议），按 `evidence_index` 由 Python 绑定原文与证据。
- **反幻觉与防复读校验**（`app/agents/resume_optimizer.py`、`app/agents/reflection.py`）：拦截把缺失技能写入 `suggested_text`、拦截编造简历未出现的新数字/百分比、拦截无意义同义复读或句尾拼接标签；`Reflection` 同步校验 3 条上限与数字来源；LLM 异常安全降级为空列表。
- **工作流与前端展示**（`app/graph/workflow.py`、`app/graph/nodes.py`、`frontend/src/App.vue`）：`build_dependencies` 向 `ResumeOptimizer` 注入 `llm` 并透传 `request_id`；详情页将简历建议渲染为清晰的「原文 → 建议」对比卡片与「补充核实 / 技能补强建议」列表。
- **回归测试与 eval**：`tests/test_audit_fixes.py` 新增 3 项测试，`eval/datasets/error_cases.json` 新增 2 条失败回归案例。

### 实际验证

- 离线全量 `pytest`：**375 passed**（1 条 Starlette 上游弃用警告；使用注入式测试替身，未调用真实模型）。
- `ruff check`、`ruff format --check`（102 个文件）与 `scripts.check_release`：全部通过。
- 前端 `vue-tsc --noEmit && vite build` 通过；Playwright 模拟 API 回归 **11 passed**。
- 未验证项：本次未运行真实 GLM-4.7 的简历建议生成与 Docker 容器验收；重启后端后点击「生成简历建议」即可体验真实模型效果。
