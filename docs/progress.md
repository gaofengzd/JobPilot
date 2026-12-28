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

## 七轮优化 1/7 · v1.1.1 入口一致性与故障隔离

- 修正实习经历字段、跨经历数字、单岗差距报错及修复耗尽清空整批数据的问题。即时分析返回条件、共用个人偏好，存档详情可显式重试空建议。案例见 eval/datasets/workbench_regressions.json。
- 48 项定向离线测试、Vue 构建通过。随后移除重复的 InstantReport 声明，后续全量回归覆盖。未调用真实模型。下一轮统一分析服务。

## 七轮优化 2/7 · v1.2 分析服务和复用

- 工作台共用 services/analysis.py。模型实例内按内容缓存简历、岗位和向量，命中后按当前索引重绑证据。新详情仅保存变化字段，旧详情兼容读回。
- 83 项定向离线回归通过，含岗位重排、接口、历史、缓存及建议。未测跨进程复用，下一轮评估评分。

## 七轮优化 3/7 · v1.3 证据分层评分

- 新分析按必需、加分、逐职责项目均值、技能实践、相关经历分项评分，附可用信息范围和佐证。历史分数保留。
- 43 项定向测试、类型生成、Vue 构建通过。原确定性评估 35 例无失败或质量差异（log/round3.json），不代表新版真实排序准确率。新增 4 组合成排序样例。下一轮处理并发和进度。

## 七轮优化 4/7 · v1.4 分析路由与流式进度

- 岗位和优缺点抽取按批次有界并发，结果保留原序。快速对比可选优缺点，进度显示节点与单岗分数。即时详情可复用本次快照。
- 定向离线 43 项、前端构建通过，含双任务屏障、SSE 与详情复用。未测多实例、断网或线上并发。下一轮接入个人材料。

## 七轮优化 5/7 · v1.5 个人材料核对

- 当前简历下支持主动粘贴或选择 TXT/Markdown，岗位详情可按差距取回带来源的原文。能删除、重新查询和手动核对，不回填事实。
- 46 项定向离线测试和前端构建通过，检索使用替身向量与重排，验证 Java/JavaScript、删除和降级。下一轮验收真实模型。

## 七轮优化 6/7 · v1.6 业务评测与真实验收

- eval.workbench_eval 支持独立临时库、首轮和重复请求、排序、延迟、模型用量及可选报价。22 项定向测试通过。11 条人工期望技能集合一致。4 组合成排序中 1.1 与 1.3 的 NDCG@3 为 0.8319 与 1.0，Spearman 为 0.7746 与 1.0。未取得独立人工排序标签。
- 沙箱连接 GLM 首次出现 OpenAIConnectionError 和 502，本地检索成功。获准联网后重新运行，真实 API 服务栈经 TestClient 验收 5/5。首轮双岗 40931 ms，4 次完成调用，输入/输出 5036/691 token，日志含 JD 校验修复。复用 71 ms 且无模型调用，分数均为 89.58、17.38。即时分析 1728 ms，技能解释 1215 ms，本地 BGE 与重排检索 13931 ms。详见 log/workbench-live.json（本机）。未填单价，不估算费用。下一轮优化界面与交付。

## 七轮优化 7/7 · v2.0 工作台体验与交付

- 结果页显示信息范围、五项维度、条件冲突和详情定位。返回清单时恢复焦点，Markdown 可直接阅读，导出排除临时令牌与核对材料。已更新 README、架构、求职项目描述和演示脚本。
- 补充 scripts.verify_browser。网页改用 SSE 后，原 PDF 验收脚本仍按普通 JSON 读取，现通过下载结果核对 PDF 页码。复测使用隔离 SQLite、临时端口、示例 PDF 与合成文本。浏览器中的当前简历选择使用测试夹具，分析走真实 GLM 与 BGE。
- 后端离线 385 项通过（1 条 Starlette 弃用提醒）。Vue 构建、类型生成、Ruff 检查和格式、静态发布检查通过。Playwright 模拟接口 12/12，真实网页 2/2，真实服务用例 5/5 见第六轮。测试结束时 Vite 5178 未自动退出，仅关闭该测试进程后测试命令正常退出，临时 API 已自动关闭。
- 复核真实截图发现，模型由 FastAPI 推断原文未提及的 Pydantic 和 RESTful。优化器与 Reflection 现按引用原句核对拉丁字母术语，排除明确标为待补充的字段。新案例见 implicit-stack 和 tests/test_iterations.py。修正后离线 386 项通过，Ruff 检查及格式通过。真实网页再次通过 2/2，核对了导出建议和临时令牌，服务已关闭。
- 未做独立人工排序标注、重新构建 Docker 或多实例压测。后续优先由不同标注者复核真实脱敏岗位排序，再决定是否调整权重。迭代编号用于追溯，安装包版本保留 1.1.0。详见 [工作台验收记录](release/workbench-acceptance.md)。

## 后续功能迁移计划交接（仅文档）

- 已整理[JobPilot 功能迁移与迭代实施计划](JobPilot-功能迁移与迭代实施计划.md)，涵盖个人档案、定制简历、浏览器采集、投递材料、进度统计和面试复盘。R08–R13 均为待实施，未迁入第三方代码，未变更依赖或运行逻辑。
- 文档核验已对照 6 个上游提交及其文件目录，检查本地引用、章节导航和 UTF-8 读取。本次不涉及运行时修改，未运行 pytest、浏览器、真实模型或第三方渲染服务验收。
- 下一步按计划第 3 节核对完整工作区、准备隔离库和记录基线，随后从 08.1 的默认偏好开始。跨机器交接时需带齐七轮优化中尚未提交的源码。

## R08 个人档案、项目事实与常用回答（2026-12-21）

### 已完成

- **08.1 持久化偏好**（`app/schemas/dossier.py`、`app/services/dossier.py`、`app/services/library.py`）：新增单行 `user_profile(id, revision, preferences_json, contact_json, target_roles_json, updated_at)`，`LibraryStore` 经 `schema_migrations` 表 + `INCREMENTAL_MIGRATIONS` 增量迁移（幂等，WAL 下不破坏旧库）。`GET /library/profile` 首次返回空对象默认值与 `revision=0`；`PUT /library/profile` 要求 `expected_revision` 匹配（乐观锁，冲突返回 409），清空字段后刷新不回填旧值。
- **08.3 / 08.5 项目事实库**（`app/services/dossier.py`、`app/api/routes/dossier.py`）：`facts` + `fact_revisions`（联合主键 `(fact_id, revision)`），`kind` 支持项目/经历/教育/技能/成果；`group_id` 区分同名项目。状态机 `pending → confirmed → revoked`；修改生成新修订并回退 `pending`，旧修订保留可追溯。`POST /facts` 校验 `source_type` 与 `resume_id/material_id` 一致性，手工事实不得伪造简历/材料引用。`confirm` 前校验来源（简历版本/个人材料）仍存在，删除后确认返回 422。`DELETE /facts/{id}` 为软归档。
- **08.4 事实候选推导**（`app/services/dossier.py::fact_candidates`）：`GET /library/runs/{id}/fact-candidates` 从 `SavedRun.report.candidate_profile` 纯 Python 推导项目/经历/教育/技能候选，不再调用一次 GLM；`_assert_resume_evidence` 要求引文可在简历原文逐字定位且 `group_id` 名称出现在引文中。摘要为空的经历/教育候选自动跳过。
- **08.6 常用回答库**（`app/services/dossier.py`、`app/api/routes/dossier.py`）：`answer_entries` 表；`normalize_question` 仅做空白/大小写归一 + 显式同义词表，不引入隐式模糊碰撞；回答作用域按 `job > company > general` 分层匹配，跨公司隔离；敏感类别（身份证/健康/婚姻等）只存问题不存原值；过期、冲突、敏感、空值返回 `needs_confirmation` 或 `missing`。
- **08.7 页面与事件**（`frontend/src/dossier.ts`、`frontend/src/components/DossierPanel.vue`、`frontend/src/components/LibraryPanel.vue`）：在「当前简历」下挂载「个人档案」折叠面板，分「默认条件 / 已确认经历 / 常用回答」三区；事实默认待核实、确认后才可用于生成，「本次允许」仅页面有效不持久化；日志事件 `dossier.updated`、`fact.confirmed`、`answer.saved`。
- **08.2 接入单岗与多岗**（`frontend/src/components/LibraryPanel.vue`）：父组件在首次刷新时读一次 `GET /library/profile` 默认偏好，初始化「岗位筛选条件」的本次偏好；本次条件只影响本次请求，「保存为默认」才持久化，二者互不覆盖。

### 实际验证

- 定向新增测试 `tests/test_dossier.py`（8 项，档案往返/清空/409、事实生命周期与 revision、revision 冲突与归档、跨项目证据拒绝、来源删除后 confirm 失败、事实候选确定性推导、迁移幂等）与 `tests/test_answer_memory.py`（8 项，问题归一、作用域优先级、跨公司隔离、敏感不存原值、过期/冲突需确认、update/delete 往返）。
- 后端全量离线 `pytest`：**402 passed**（1 条 Starlette 上游弃用警告；基线 386 + 本轮 16，分析依赖为测试替身，未调用真实模型）。`ruff check`、`ruff format --check`（106 个文件）通过。
- 前端 `vue-tsc --noEmit && vite build` 通过。
- 未验证项：事实候选的「报告详情入口」与材料命中旁的「核对并保存为事实」按钮尚未接到前端页面（后端接口与校验已就绪），留待 R09 定制简历与 R11 材料包中随真实使用场景接入；未调用真实 GLM/BGE，未重建 Docker。

### 与计划的差异

- 计划中建议的测试文件名为 `tests/test_materials.py` 等，本轮落地采用 `tests/test_dossier.py`、`tests/test_answer_memory.py` 分块命名；接口、表名与阈值与计划一致（计划第 3 节注明文件名均为建议设计）。

## R09 按岗位定制简历、审核、版本与导出（2026-12-21）

### 已完成

- **09.3 M1 事实保护**（`app/business/resume_guard.py`，移植自 Resume-Matcher `resume_preservation.py`，Apache-2.0）：移植 `_novel_numbers`、`_is_date_like_number` 与 `_NUMBER_RE` 的数字/受保护字段判断，`guard_text` 输出 `pass / block / needs_confirmation`。本地扩展中文数量词（`_cn_to_int`/`_cn_numeric_claims`）、中文日期标记（`年月日`/`至今`）、责任升级（`参与→主导`）与否定反转检测。`2.0%` 与 `20%` 经 `Decimal.normalize` 后仍不合并，`C++/C#/.NET` 复用 `_unverified_terms` 保留分隔符。许可账本见 `docs/third-party.md`、`third_party/Resume-Matcher/LICENSE`、`THIRD_PARTY_NOTICES.md`。
- **09.1/09.2 确定性初稿与复用改写**（`app/services/resume_variants.py::build_document`/`build_changes`）：从 `run_id + job_index` 的 `candidate_profile` 纯 Python 生成 `sections → entries → bullets` 文档，条目身份字段（学校/公司/日期/项目名）冻结在 `protected`；项目按命中必需/加分技能数降序、同分保持原序。复用 `resume_suggestions` 中能唯一定位到 bullet 的条目生成 `VariantChange`，无法定位的跳过不编造。
- **09.4/09.5 审核、定稿与追溯**（`app/services/resume_variants.py`、`app/api/routes/variants.py`）：受限操作集 `accept / reject / edit / reorder / hide / restore`，每次保存与编辑前重跑 `guard_text`，新增数字/术语即 422；`expected_revision` 乐观锁，冲突 409；拒绝恢复原句，未决项不得默认接受。定稿要求无 `pending` 变更且冲突变更已拒绝，双击定稿幂等；`fork` 从已定稿版本新建草稿并记录 `parent_id`。`resume_variants`/`variant_revisions` 经增量迁移（version 2）幂等落地，不破坏旧库。
- **09.6 本地导出**（`app/services/resume_variants.py`、`app/services/resume_docx.py`）：`GET /variants/{id}/export?fmt=md|json|html|docx` 仅对定稿开放。Markdown/JSON/HTML 本地生成；DOCX 经 `uv add python-docx`（1.2.0）生成真实 .docx（非 HTML 改后缀），`requirements.txt` 已重新导出。
- **09.7 页面**（`frontend/src/variants.ts`、`components/VariantEditor.vue`、`components/VariantPreview.vue`、`App.vue`）：在岗位详情底部挂载「岗位版简历」，生成草稿、逐条接受/拒绝/编辑、隐藏/恢复条目、定稿、重新定制与四种下载。
- **09.9 事件**：`variant.created`、`variant.approved`（`variant.change_rejected`/`variant.exported` 本轮未单独埋点，导出经统一请求日志覆盖）。

### 实际验证

- 定向新增测试：`tests/test_resume_guard.py`（9 项：上游兼容英文数字、`2.0%`/`20%` 不合并、中文数量词与百分比、中文日期不当作指标、`C++/C#` 保留分隔符、责任升级、否定反转）、`tests/test_variants.py`（7 项：确定性初稿、接受/拒绝后定稿、拒绝还原、编辑新增数字被拒、隐藏/排序、并发 409、fork）、`tests/test_resume_exports.py`（5 项：md/json/html/docx 内容与包结构、未定稿不可导出）。
- 后端全量离线 `pytest`：**423 passed**（1 条 Starlette 上游弃用警告；基线 402 + 本轮 21，分析依赖为测试替身，未调用真实模型）。`ruff check`、`ruff format --check`（114 个文件）通过。
- 前端 `vue-tsc --noEmit && vite build` 通过。
- 未验证项：09.7/09.8 的可选 S3 渲染服务与 09.8 渲染契约未实施（默认本地 Word，不悄悄上传云端）；`generation_mode=assisted` 仅接受参数、尚未接入 LLM 辅助改写；未调用真实 GLM/BGE，未重建 Docker。

### 与计划的差异

- 创建入参的 `selected_project_ids` 未单独落地，改由审核操作的 `hide / restore` 等价实现「隐藏次要项目」；其余接口、表名、状态机与计划一致。测试文件名采用 `test_resume_guard.py`/`test_variants.py`/`test_resume_exports.py` 分块命名。

## R10 浏览器采集当前岗位（2026-12-21）

### 已完成

- **10.1 离线页面夹具**（`extension/tests/fixtures/`）：`zh-job-detail.html`（中文招聘详情，含导航/联系方式应排除）、`jobposting-jsonld.html`（单个 JobPosting）、`generic-page.html`（通用页面）、`multi-posting.html`（多岗位列表）、`login-wall.html`（登录墙）、`missing-fields.html`（缺字段）六份，每份由测试断言预期正文、标题与禁止带入内容。
- **10.2 抽取纯函数**（`extension/src/extract.ts`，M3 移植自 JobForgeX `content.js`，MIT，固定提交 `3731638…`）：移植 `text`/`pickMeta`/`guessTitle`/`guessCompany`/`guessDescription`/`guessLocation`/`prettify`/`cleanCompany`/`scrape`；本地按最小权限重构——去掉 DOM 写操作、自动展开、悬浮窗与网络请求；新增「用户选区优先」与「多岗位不拼接」；正文读取改用本地 `visibleText`（跳过 script/style/hidden，脚本文本不进正文）；结构化数据只 `JSON.parse` 并限制递归深度与字符串长度；去除整页 body 兜底；补中文城市识别与工作模式清洗；来源 URL 清理（去用户名/密码/片段/跟踪/会话参数）。
- **10.3 数据契约**（`extension/src/deliver.ts`）：交接信封 `{version:1, type:"jobpilot.job-draft", session, expires_at, draft:{text,source,title,company,city}}`，正文 1–50000、标题/公司/城市 ≤240、来源 ≤2048 且仅 http(s)，清除跟踪与会话参数。
- **10.4 最小权限**（`extension/manifest.json`）：仅 `activeTab`/`scripting`/`storage`/`tabs`，`host_permissions` 限定回环 `http://127.0.0.1/*`、`http://localhost/*`；`deliver.ts` 代码内再次校验投递目标必须为回环地址，默认 `http://127.0.0.1:8000/`。
- **10.5 显式交接**（`extension/src/{popup,worker,deliver}.ts`）：弹窗先预览；点「带入 JobPilot」由 service worker 新建工作台标签，草稿按 tabId 存 `chrome.storage.session`（60 秒过期），加载完成后校验顶层窗口、origin 与路径后以 `world:'MAIN'` 向页面 `postMessage` 一次，`tabs.onRemoved`/跳转/过期均清理。
- **10.6 网页接收与确认**（`frontend/src/importDraft.ts`、`App.vue`）：`message` 监听校验 `origin===window.origin`、`event.source===window`、类型、版本、一次性 session 标记与有效期；载荷一律作不可信草稿，仅转义展示标题/公司/城市（正文不渲染），不自动保存、不调模型；已有未确认草稿时先询问再覆盖；提供「带入编辑器 / 忽略」。脱敏事件 `import.draft_received`/`import.invalid_draft` 只记长度与来源有无，不含正文与 URL 查询串。
- **10.7 复用现有入库与分析**：接收草稿走与 `JobImporter` 相同的 `acceptImportedJob` 填入编辑器；保存走既有 `POST /jobs`（同链接 409 → 用户确认后 `replace_existing=true`，已存在逻辑）；即时分析走 `POST /runs/instant`。未新增可匿名写库的扩展接口、未放宽 FastAPI CORS。
- **10.8 可重复安装**（`extension/README.md`）：开发构建（esbuild 出 `dist/`）、加载已解压扩展、工作台地址配置、更新、卸载、权限说明与「复制纯文本」兜底；构建产物不含上游请求、密钥、远程脚本或调试原文。后端 `POST /jobs` 冲突处新增 `import.revision_conflict` 脱敏事件。

### 实际验证

- 定向测试 `extension/tests/extract.spec.ts`（vitest + jsdom，16 项）：URL 参数清理（token/session/utm 去除、非 http/带凭据/超长拒绝）、`parseJobPostings`（数组与 @graph 嵌套、非法 JSON 与超长脚本跳过）、中文城市识别与空结果（远程/Full-time 返回空）、脚本文本不进正文、选区优先、多岗位不拼接、超长 JD 截断到 50000、中文详情（标题/公司/城市/正文，不含联系方式与导航）、唯一 JobPosting、通用页面、登录墙与缺字段页。`npm run typecheck`、`npm run build`（出 `extension/dist/`）通过。
- 新增 eval `extension-multi-posting`、`extension-token-url` 写入 `eval/datasets/workbench_regressions.json`，JSON 校验通过。
- 后端全量离线 `pytest`：**423 passed**（无新增后端用例，回归未破坏；`import.revision_conflict` 日志由既有 409 用例覆盖）。`ruff check`、`ruff format --check`（114 个文件）通过。
- 前端 `vue-tsc --noEmit && vite build` 通过。
- 未验证项：真实浏览器扩展加载与「扩展 → 工作台」端到端交接未在本机自动化（需 Chrome/Edge 手动加载 `dist/` 验证）；本轮未调用真实模型、未重建 Docker。已按计划如实记录，不把 16 项纯函数单测描述为真实浏览器验证。

### 与计划的差异

- 计划未指定扩展构建工具，本轮采用 esbuild + 独立 `extension/package.json`（devDeps：typescript、esbuild、vitest、jsdom、@types/chrome、@types/node、@types/jsdom），测试用 vitest + jsdom，构建产物 `extension/dist/` 不进主站。真实浏览器端到端测试（计划 7.2 第 2 条）改为文档化的手动验收路径，未在 CI 中加载 MV3 扩展。
- 计划建议 `extension/src/{extract,popup,worker,deliver}.ts`，本轮额外增加 `extract-injected.ts`（注入页面暴露 `__jobpilotScrape` 供弹窗二次调用），其余文件名与计划一致。

## R11 优先级、ATS 自检与投递材料（2026-12-21）

### 已完成

- **11.1 岗位处理顺序**（`app/business/priority.py` + `GET /library/runs/{id}/priorities`）：按确定性事实分组——`applied/interview/closed` 转 `followup`、解析/匹配失败转 `needs_info`、明确硬条件冲突转 `conflict`、缺关键条件转 `confirm`、其余 `ready`。组内按「有意向 → 有效截止日临近 → 原匹配分降序 → 原索引」稳定排序，已过截止单独标记、未知日期放后；冲突分组不覆盖原匹配分（分数仅作标签）。
- **11.2 ATS 适配层**（`app/business/ats_review.py`，M2 移植自 Resume-Matcher `ats.py`/`text_match.py`，Apache-2.0，固定提交 `ebd3a1c…`）：移植 `compute_date_consistency`、`compute_section_completeness` 与 `keyword_in_text`（CJK 子串 + 拉丁术语边界）；标题匹配与技能覆盖按计划改用本地 JD 原文、中文边界与别名规则（复用 `match_key`/`skill_pattern`），不引入上游 `compute_ats_score` 的权重，不回写 `MatchResult`。纯函数把 `ResumeDocument` 转成检查输入，联系方式仅提供存在性标志（未知时标「未提供」）。
- **11.3 诊断项**（`GET /library/variants/{id}/ats-review`）：依次检查章节与联系方式、目标职位名、必需/加分技能覆盖、日期格式一致性、时间顺序、正文读回（Markdown 导出并读回）。中文日期识别 `2025.09 / 2025年9月 / 2025-09 / 至今`；无法解析标 `unknown`，空分母不输出百分比。
- **11.4 可验证对照**：同规则版本下返回「原始简历 / 选定版本」各检查状态与细节，只展示缺失名称与出现位置，不生成学习计划或第二份技能解释。
- **11.5–11.6 材料包契约与渠道模板**（`app/schemas/application_kit.py`、`app/business/application_writer.py`、`app/services/application_kits.py`）：`application_kits`/`kit_items` 经增量迁移 version 3 落地。渠道 `greeting/email/cover_letter/qa`，招呼语含具体岗位与相关经历、邮件含主题/称呼/附件提醒/落款、求职信分「动机/事实依据/期待沟通」、问答逐题给出依据与待补充项。长度目标为产品选项，不声称平台限制。
- **11.7 辅助写作**（`app/agents/application_writer.py`）：用户主动开启 `mode=assisted` 且服务容器有 LLM 才调用；只发送已确认可发送事实，逐条跑 R09 `guard_text` 保护、字数与引用校验，失败退回本地模板。薪资/到岗时间/工作许可只使用确认回答，未确认占位不可导出。
- **11.8 编辑与交付**（`app/api/routes/kits.py`）：`GET/PATCH /kits`、`POST /kits/{id}/approve`、`GET /kits/{id}/export`；逐项复制/编辑（编辑后重新审核）、Python 标准库打包 ZIP（仅含定稿条目与版本清单，文件名清洗防路径穿越）。日志 `priority.computed`/`ats.reviewed`/`kit.generated`/`kit.exported` 不含正文。

### 实际验证

- 新增测试 `tests/test_priority.py`（5）、`tests/test_ats_review.py`（7）、`tests/test_application_kits.py`（6）= **18 passed**：冲突/未知分组、近截止与过期、空分母、中文日期、Java/JavaScript 边界、不同岗位版本互用、招呼语缺失经历标待确认、草稿不可导出、问答逐题确认。
- 后端全量离线 `pytest`：**441 passed**（R10 基线 423 + R11 新增 18）。`ruff check`、`ruff format --check`（124 个文件）通过。
- 前端 `vue-tsc --noEmit && vite build` 通过；新增 `frontend/src/kits.ts`、`components/AtsReview.vue`、`components/ApplicationKit.vue`，挂载到岗位详情底部与定稿版本内。
- 新增 eval `ats-keyword-boundary`、`kit-invented-offer`、`priority-conflict-high-score` 写入 `eval/datasets/workbench_regressions.json`。
- 未验证项：`mode=assisted` 的真实 GLM 润色未调用（无真实模型授权），本轮以本地模板路径验证；`GET /runs/{id}/priorities` 的交互入口（优先分组展示）尚未接前端，后端接口与纯函数已覆盖。

### 与计划的差异

- 计划建议测试文件名 `test_priority.py`/`test_ats_review.py`/`test_application_kits.py`，本轮一致；接口、表名、状态机与计划一致。确定性模板落地于 `app/business/application_writer.py`（计划仅列 `app/agents/application_writer.py`），辅助润色置于 `app/agents/application_writer.py`，符合「纯规则在 business、模型在 agents」的约定。

## R12 投递时间线、反馈识别、提醒与求职统计（2026-12-21）

### 已完成

- **12.1 迁移**（`app/services/library.py` 增量迁移 version 4）：新增 `application_attempts`（唯一键 `(job_id, ordinal)`）、`application_events`、`reminders` 三表，按岗位/时间/待办状态建索引；幂等 DDL，`schema_migrations` 记录版本。时刻存 UTC，展示用用户时区，旧 `applications.deadline` 保留日期语义。
- **12.2 兼容旧记录**（`app/services/tracking.py::_migrate_legacy`）：创建首个 attempt 时把旧 `applications` 行转成唯一 `legacy_snapshot` 事件，保留当时阶段/备注/截止/更新时间；不把 `updated_at` 当投递日（`applied_at` 留空待用户补全），重复迁移不增行。
- **12.3 状态机**（`TrackingStore.create_attempt`/`add_event`）：`POST /applications/{job_id}/attempts` 建准备记录（`variant_id/variant_revision/kit_id` 可空，关联时校验归属与定稿）；`POST /attempts/{id}/events` 接收 `kind/occurred_at/expected_revision/idempotency_key/supersedes_id`，允许全部 10 种事件。幂等键先于版本校验（同键同载荷返回原结果、同键不同内容 409、版本不符 409），误操作用 `corrected`+`supersedes_id` 保留轨迹。
- **12.4 投影回旧看板**（`_project`）：`submitted/replied/written_test→applied`、`interview→interview`、`offer/rejected/withdrawn/closed→closed`，细分结果写入 attempt `outcome`；旧 `PUT /applications/{id}` 与新事件共用一次事务，仅编辑备注不产生「已投」事件。`GET /applications/{job_id}/timeline` 按轮次、时刻与稳定 ID 返回。
- **12.5–12.6 反馈识别**（`app/business/feedback.py` + `POST /feedback/preview`）：接受粘贴文本或单张截图（复用本机 OCR），本地正则提取公司/职位/日期/事件候选，返回 `candidates[]/matched_job_ids[]/ambiguous_fields[]`，无写库副作用、不调模型。电话/邮箱/会议凭据先屏蔽；事件关键词按「拒绝 → 录用 → 笔试 → 面试 → 回执」定优先级，避免「未通过本次面试」被误判为面试；相对日期无绝对日期标 `ambiguous`。同公司同标题岗位全部进入 `matched_job_ids` 供选择。
- **12.7 提醒**（`TrackingStore` + 路由）：`GET /reminders?from&to`（只返回 open）、`POST /attempts/{id}/reminders`、`PATCH /reminders/{id}`（`revision` 乐观锁）、`GET /reminders/{id}/calendar.ics`（稳定 UID、换行折叠）。首版仅打开页面时计算，不后台推送。
- **12.8 统计**（`app/business/application_stats.py` + `GET /application-stats?from&to&group_by`）：只计有 `submitted` 且日期在左闭右开区间内的 attempt，`legacy_snapshot` 且无提交日期单列 `unknown_date`；自动收件回执与本人催问不计反馈；`pending` 为已投未决轮次；`decided_offer` 分母 = 录用 + 拒绝，分母为零返回 null；按渠道/版本/岗位分组，少于 5 次标 `small_sample`，只描述不归因。
- **前端**：新增 `frontend/src/tracking.ts`、`components/ApplicationTimeline.vue`、`components/FollowUpList.vue`、`components/ApplicationStats.vue`；在 `ApplicationBoard.vue` 顶部挂统计与提醒，岗位卡片内展开时间线（记录新轮次/事件/提醒、识别回执消息并填入候选事件）。

### 实际验证

- 新增测试 `tests/test_tracking.py`（10）、`tests/test_feedback.py`（6）、`tests/test_application_stats.py`（4）= **20 passed**：旧库升级为 `legacy_snapshot` 且不把 `updated_at` 当投递日、迁移只跑一次、事件投影回旧看板、幂等重试返回原事件、同键不同内容 409、错误版本 409、`corrected` 保留轨迹、提醒生命周期、跨时区解析、相对日期 ambiguous、凭据屏蔽、重复 OCR 无副作用、同公司同岗位全匹配、验收固定断言（投递 4 / 未知 1 / 反馈 2/4 / 面试 1/4 / 录用 1/4 / 已决录用 1/2）、空分母返回 null、小样本分组隐藏比率。
- 后端全量离线 `pytest`：**461 passed**（R11 基线 441 + R12 新增 20）。`ruff check`、`ruff format --check` 通过。
- 前端 `vue-tsc --noEmit && vite build` 通过。
- 新增 eval `feedback-relative-date`、`duplicate-submission`、`stats-legacy-unknown` 写入 `eval/datasets/workbench_regressions.json`。

### 与计划的差异

- 计划建议测试文件名 `test_tracking.py`/`test_feedback.py`/`test_application_stats.py`，本轮一致；接口、表名、状态机与统计口径与计划一致。
- 反馈「人工确认关联」复用 12.3 的事件写入（用户选中候选事件后经 `POST /attempts/{id}/events` 落库），未单独新增 confirm 端点；`FeedbackConfirm` 契约保留为后续可选前端直连路径，本轮前端用「填入候选 → 核对时间 → 保存事件」完成同等闭环。
- 提醒窗口 `from`/`to` 与统计 `from`/`to` 均以 `alias="from"` 暴露，与计划文档的查询串一致。
- R12 为 R 实现（参考 S4/S7），无新增第三方代码，`docs/third-party.md` 无变更。

## R13 公司资料、面试准备、模拟练习与复盘（2026-12-21）

### 已完成

- **13.1 确定上下文**（`app/services/interview_sessions.py::_resolve_context`）：`POST /interview-sessions` 二选一校验 `attempt_id` 或 `run_id + job_index`。`attempt_id` 经 `application_attempts.variant_id` 冻结到当时定稿版本的 `run_id + job_index`（未绑定版本返回明确错误，不默认当前简历）；`run_id + job_index` 用于无实投版本时以历史报告准备，`source_label` 明确标注来源。旧 `GET /runs/{id}/interview/{index}` 离线面试卡保持不变。
- **13.2 公司资料卡**（增量迁移 version 5 `company_notes`）：`GET/POST /jobs/{id}/company-notes`、`PATCH/DELETE /company-notes/{id}` 维护；`title/source_url/excerpt/observed_on/category/revision`，链接仅作来源、无自动抓取，分区 `company_fact/job_text/personal_judgment/unverified`，冲突来源并列展示，不编造融资/薪资/团队规模。
- **13.3–13.4 有依据的题目与 STAR+R**（`app/business/interview_plan.py`）：复用 `prepare_interview` 的确定性题目，覆盖项目深挖、技术思路、协作行为、待验证项与反问五类；每题带 `question_id/category/prompt/jd_refs/fact_refs/outline/missing_fields`，证据只取自原报告 grounded 引用。STAR+R 五栏（情境/任务/本人行动/结果/反思）每栏引用对应原句，缺数字/分工/结果时 `needs_input` 与 `missing_fields` 标「请本人补充」。
- **13.5 逐题练习**（`app/agents/interview_coach.py` + `app/services/interview_sessions.py`）：增量迁移 version 5 `interview_sessions`/`interview_turns`；`POST /interview-sessions/{id}/answers` 校验题目属于本会话；默认本地核对结构（有据/表达建议/待核实事实、最多一次追问、不预测通过率），`assisted` 仅在明确授权且服务容器有 LLM 时调用、失败退回本地且保留回答。
- **13.6 复盘**（`app/api/routes/interviews.py`）：`POST /interview-sessions/{id}/debrief` 可把一句回答存为 R08 待确认事实或常用回答；`GET /interview-sessions/{id}` 恢复、`export.md` 下载、`DELETE` 删除。模拟练习只写面试表、不写 `application_events`，不进入投递统计。
- **前端**：新增 `frontend/src/interview.ts`、`components/CompanyNotes.vue`、`components/InterviewPractice.vue`，挂载到岗位详情历史视图（面试卡下方）。

### 实际验证

- 新增测试 `tests/test_interview_sessions.py`（5）、`tests/test_interview_grounding.py`（8）= **13 passed**：无实投版本拒绝、attempt 冻结版本、公司资料增删改查、回答/复盘/导出/删除、计划不虚构 Docker/20% 提速、缺结果标记「请本人补充」、串题提交拒绝、模拟练习不污染投递时间线、同公司资料不混淆、冲突来源并列、本地反馈无模型调用且标记未核实数字。
- 后端全量离线 `pytest`：**474 passed**（R12 基线 461 + R13 新增 13）。`ruff check`、`ruff format --check`（139 个文件）通过。
- 前端 `vue-tsc --noEmit && vite build` 通过。
- 新增 eval `interview-wrong-variant`、`interview-unsupported-result`、`practice-not-an-interview` 写入 `eval/datasets/workbench_regressions.json`。

### 与计划的差异

- 计划建议测试文件名 `test_interview_sessions.py`/`test_interview_grounding.py`，本轮一致；接口、表名、上下文解析与统计隔离与计划一致。
- `company_notes` 表在计划所列字段基础上增加 `category` 字段，用于承载 13.2 的「公司公开事实 / 岗位原文 / 本人判断 / 待核实」四分区要求。
- 反馈「人工确认关联」与「存为 R08 事实/常用回答」复用 `DossierStore.add_fact/add_answer`，`assisted` 真实 GLM 反馈未调用（无真实模型授权），以本地核对路径验证。

### R08–R13 全部完成

六轮迭代（R08 个人档案、R09 定制简历、R10 浏览器采集、R11 优先级/ATS/投递材料、R12 投递时间线/反馈/提醒/统计、R13 公司资料/面试准备/练习/复盘）已全部交付。后端全量离线回归 **474 passed**，Ruff 与格式检查通过，前端类型检查与构建通过；`docs/decisions.md` 新增 ADR-082～088，`docs/progress.md`、`docs/third-party.md`、`eval/datasets/workbench_regressions.json` 已同步。保留既有功能与用户数据（增量迁移 version 1–5 幂等落地），未扩大开发范围，未将 mock 结果描述为真实模型验证。

## R10 扩展补充：BOSS 直聘（zhipin.com）详情页适配（2026-12-27）

### 背景

用户反馈扩展在 BOSS 直聘只能识别到左侧岗位导航栏、抓不到岗位信息。定位到两个根因：① 用户停留在搜索页 `/web/geek/jobs?city=…&query=…`（非岗位详情页），该页无岗位正文；② `extension/src/extract.ts` 的站点选择器从未适配 `zhipin.com`（只覆盖海外站）。

### 已完成

- `guessTitle/guessCompany/guessLocation/guessDescription` 新增 `zhipin.com` 分支：独立详情页 `.job-banner .name h1`/`.job-sec-text`/`.sider-company .company-info .name`，以及搜索页右侧详情面板 `.job-detail-box` 的 `.job-name`/`.job-sec-text`/`.boss-info-attr .name`。
- 新增离线 fixture `extension/tests/fixtures/boss-job-detail.html`、`boss-search-panel.html`，`extract.spec.ts` 增加两条用例（详情页与搜索页面板路径）。

### 实际验证

- 扩展 `vitest`：**18 passed**（原 16 + 新增 2）；`tsc --noEmit` 与 `node build.mjs`（产出 `dist/`）通过。
- 验证为离线 jsdom fixture，**未**在真实 BOSS 页面做端到端实测（登录墙）。

### 与计划的差异

- 本轮为计划外修复（用户反馈），仅改扩展提取逻辑，主站后端、Schema、SQLite 无变化。选择器参考公开 DOM 手册、为自有实现，无新第三方代码。见 ADR-089。

## R10 扩展修复：点击「带入 JobPilot」不弹横幅（2026-12-27）

### 现象与根因

用户点「带入 JobPilot」后新标签页正常打开 `http://127.0.0.1:8000/`，但前端未出现「收到岗位草稿」横幅。定位 `extension/src/worker.ts::getOrigin`：返回 `safeWorkbench(...)` 的完整地址（带尾斜杠 `http://127.0.0.1:8000/`），而 `deliver` 用 `new URL(tab.url).origin`（不含尾斜杠 `http://127.0.0.1:8000`）比对，两者永不相等，`deliver` 提前 `return`、`postMessage` 从未执行。

### 修复

`getOrigin` 改为返回 `new URL(safeWorkbench(...)).origin`，使 pending 的 origin 与 tab.url 的 origin 一致。

### 实际验证

扩展 `tsc --noEmit`、`vitest`（18 passed）、`node build.mjs` 通过；真实端到端（点带入→横幅弹出）需用户重载扩展后手动确认。

## 岗位分析失败修复：结构化输出 function_calling 降级 json_schema（2026-12-27）

### 现象与根因

真实岗位分析返回「解析失败：Model response must contain exactly one schema tool call.」。日志 `structured_schema=JobProfileDraft`、`structured_issue=invalid_tool_arguments`，业务层一次 repair 重试仍失败。根因：GLM-4.7 的 function calling 对复杂 schema 间歇性返回 0 个或无法解析的 tool call（`invalid_tool_calls` 非空），是既有 `glm-intermittent-structured-output` 问题的复现，且两次均失败未触发任何降级。

### 修复

`LLMClient.structured` 在 function_calling 路径失败时自动降级到既有 json_schema（JSON mode）路径重试一次，不放松校验；默认仍走 function_calling。详见 ADR-090。

### 实际验证

- 新增 `tests/test_infrastructure.py::test_function_calling_falls_back_to_json_schema`（注入 `FallbackFakeModel` 模拟 function_calling 返回 invalid_tool_calls 后 json_schema 兜底成功）。
- 后端全量离线 `pytest`：**475 passed**（基线 474 + 新增 1）；`ruff check` 与 `ruff format --check` 通过。
- 真实 GLM 端到端为手动验收路径，未以 mock 结果冒充真实模型验证。

## 岗位分析失败修复（二）：GLM-5-Turbo json_schema 兜底失效，改 json_object + 修复重试（2026-12-27）

### 现象与根因

用户改用 `glm-5-turbo` 后再次分析失败，报「解析失败：Model response failed schema validation.」。日志 `structured_schema=JobProfileDraft`、`structured_issue=schema_validation`，且出现 `llm.fallback_json_schema` 后仍失败。用真实模型离线抓包定位到两层根因：

1. ADR-090 的降级目标是 `with_structured_output(method="json_schema")`，它发送 OpenAI 的 `response_format={"type":"json_schema",…}`；GLM 不支持该类型，忽略后返回**带 markdown 代码围栏的 JSON**（` ```json … ````），LangChain 的 JSON-schema 解析器原样交给 pydantic，`json_invalid` 直接失败——即降级路径本身对 GLM 就是坏的。
2. function_calling 主路径对复杂 JD 间歇性返回无效 tool call，原逻辑失败后没有修复重试，只有一步失效降级。

### 修复

- `LLMClient.structured`：function_calling 失败后**先做一次有界修复重试**（沿用 `call_tool` 的通用修复话术，不泄露错误正文），仍失败才降级。
- 降级路径由 `json_schema` 改为 `json_object`：`response_format={"type":"json_object"}` + 把 `schema.model_json_schema()` 注入提示词（否则模型会自造字段名，实测曾返回 `job_title` 而非 `title`），再用 `_extract_json_object` 容忍围栏/前后噪声解析，最后 `model_validate` 不放松校验。
- 新增模块级 `_extract_json_object`（剥围栏 → 直接解析 → 取首个 `{…}` 兜底）。

### 实际验证

- 新增 `test_function_calling_repairs_then_falls_back_to_json_object`（围栏 JSON 兜底成功，3 次调用）与 `test_function_calling_repair_succeeds_without_fallback`（修复成功，2 次调用）。
- 后端全量离线 `pytest`：**476 passed**（基线 475 + 新增 2 − 重写 1）；`ruff check` / `ruff format --check` 通过。
- 真实 GLM-5-Turbo 端到端：`structured()` 成功返回 `JobProfileDraft`（title/required_skills/evidence 字段名正确）；`_structured_json_object` 兜底路径同样返回合法 schema。此为真实模型验证，未以 mock 结果冒充。

## 2026-12-28 / R14–R25 优化方案交接（仅规划）

- 新增 [全量问题修复与优化实施方案](JobPilot-全量问题修复与优化实施方案.md)，按 f2d2cce 的审查基线列出 12 轮、68 项任务，包含 19 条反例、对应测试、迁移与回退、连续验收和首轮执行说明。同步修正开发文档及旧计划的 R08–R13 状态。
- 本次仅做文档核对。逐项对照本机审查记录的 19 个问题编号，检查里程碑累计数 11、18、19、轮次、任务编号、链接与文件路径。既有离线、浏览器、替身和真实模型记录仍以各自的验证日期与范围为准。
- R14 尚未实施。未修改业务代码、依赖、数据库或用户资料，未重跑应用测试、调用真实模型或执行真实库迁移。下一步从 R14 的两条浏览器回归开始。

## R14 基线、前后端契约与第一批回归（2026-12-28）

### 已完成

- 基线 HEAD 为 `f2d2cceb9e1c0d731ae134f8ce293875da16a5c4`，保留方案及交接文档已有工作区改动。环境为 Windows、Python 3.11.15、uv 0.11.32、Node 24.13.0、npm 11.6.2；初始 Python 476 passed，浏览器 10 passed / 2 failed。
- `mockSharedLibrary` 改为方法与路径明确的响应表，补有效 Profile、UUID 和两条完整 LibraryJob；未声明请求直接使测试失败，502 等反向场景独立保留。Playwright 离线发现范围扩至 workbench/tracking/preparation，真实 live 配置保持独立且禁用重试。
- 档案 profile/facts/answers 分模块降级并记录 `ui.load_failed` 的模块、状态与请求编号；历史报告缺岗位快照时保留报告和学历双侧证据，显示缺快照提示并禁用生成、绑定及公司资料入口。
- 新增 `scripts.generate_library_contracts`，从真实 Pydantic 模型生成 JSON 与带前端类型注解的 TypeScript fixture，覆盖 Profile、SavedRun、Variant、ApplicationKit、Attempt、Timeline、Session、Stats；测试使用 `model_validate_json` 核对网络键和缺省值。
- 新增 `scripts.verify_workbench_offline`：临时 SQLite、随机回环端口、真实 FastAPI 路由和可记录模型替身，验证简历、岗位、分析、历史读回且模型调用为 0。
- 19 个审查 ID 已登记到 `eval/datasets/workbench_regressions.json`；`fixture-profile`、`fixture-run-jobs` 关联实际测试节点，其余 17 条标 pending。`scripts.check_problem_index` 防止重复 ID 和虚假覆盖声明，并接入发布检查。

### 实际验证

- 修复后浏览器原 12 场景及新增 2 场景共 **14 passed**，`--list` 实际收集 14 条，零重试；两条原始失败均恢复，缺快照反向场景通过。
- 契约、问题索引与发布定向测试 **13 passed**；全量 Python **488 passed**（1 条 Starlette 上游弃用提醒）。
- 前端 `vue-tsc --noEmit && vite build`、Ruff 检查与格式检查、发布静态检查、`git diff --check` 通过。
- `scripts.verify_workbench_offline` 返回 passed：2 个岗位、2 个匹配、模型调用 0，临时服务已关闭。
- `eval.workbench_eval` 离线：技能集合 11/11，合成排序 1.3 NDCG@3 / Spearman 均为 1.0；仍是合成规则期望，不是独立人工标签。

### 边界与下一步

- 本轮无数据库迁移、无依赖变更、未调用真实模型或真实招聘站点。R14 验收不代替后续隐私、事实、材料、投递和真实外部验证。下一轮执行 R15，先补 local 零调用、过期跨公司回答及敏感复盘副本反例。

## R15 明确本地模式、个人资料授权及复盘隐私（2026-12-28）

### 已完成

- 材料与面试路由移除强制模型依赖，改为延迟模型工厂；查看、公司笔记、本地练习及 `mode=local` 材料直接走本地规则。新增 `requested_mode/effective_mode/degraded_reason`，未授权、无模型、工厂失败和输出校验失败均明确降级。
- `KitCreate` 新增 `send_fact_refs/model_authorized/answer_refs`，发送事实必须是所选事实子集；旧 `selected_answer_ids` 继续可用并记录实际修订。回答统一经档案解析规则校验岗位、公司、有效期、敏感标记、冲突与修订，失效选择返回 422，不进入生成、复制或导出。
- 复盘另存与档案写入共用 `BEGIN IMMEDIATE` 事务；`debrief_json` 只保留正文、任务与关联 ID，响应、GET 和导出不再回显嵌套命令或敏感原值。version 6 增量迁移清理旧嵌套命令，坏 JSON 阻止该版本并保留原记录。
- 私密结构化调用新增 `private=True`，即使 `LOG_CAPTURE_CONTENT=true` 也不写输入输出预览。前端材料默认本机生成、逐事实选择发送范围和逐请求授权；面试逐题授权，切题清除授权；移除档案中未接生成上下文的“本次允许”。

### 实际验证

- 三条原始反例均先复现再修复：`kit-local-zero-llm`、`answer-scope-expired`、`debrief-sensitive-copy` 已关联真实测试节点，问题索引为 5 covered / 14 pending。
- 材料、面试、回答与基础设施核心回归 40 passed；事务、旧库迁移及私有日志补充回归 37 passed；含档案、旧库与契约的相关回归 **74 passed**。
- 全量 Python **497 passed**（1 条 Starlette 上游弃用提醒）；浏览器 **15 passed**，覆盖默认本地模式及辅助授权界面，零重试。
- Vue 类型检查与生产构建、Ruff、发布检查、问题索引、离线 eval、`git diff --check` 通过。敏感哨兵未出现在模拟响应、复盘 JSON、档案回答或私有日志预览中。

### 边界与下一步

- 本轮只使用模型替身，未调用真实 GLM；数据库迁移仅在合成新库和构造 v5 副本验证，未触碰用户库。R16 继续修复中文相邻数字、过期审核守卫、片段拒绝及四种导出一致性。

## R16 简历事实、审核状态和多格式导出（2026-12-28）

### 已完成

- 数字与术语核验下沉为 business 纯函数，消除对 Agent 私有函数的依赖。数字提取支持中文紧邻、NFKC、全半角、小数、百分比、千分位、万/亿和中英文单位；`3` 与 `3 万`、`2.0%` 与 `20%` 不混同，技术版本和日期保持既有例外。
- 建稿保存完整原句、来源定位、原文摘要和规则版本。定位优先唯一完整匹配，再到唯一片段；重复原句或多个候选不自动替换。拒绝恢复完整原 bullet，而非建议引用片段。
- 接受、保留编辑稿、编辑和定稿均按最终正文重新计算 guard；block 禁止接受，needs_confirmation 要求对当前正文明确确认并绑定摘要。定稿支持可选 expected_revision，旧无参请求保留完整校验，重复定稿幂等、旧修订返回 409。
- 新增 `variant.review_checked / approval_rejected / export_checked` 脱敏事件。Markdown、HTML、DOCX、普通 JSON、预览和 ATS 统一使用可见条目及排序，隐藏内容不进入导出。
- 第三方账本补充 R16 本地差异；未重新核验上游，M1 继续标“待复核”。

### 实际验证

- 三条原始反例 `guard-cjk-number`、`variant-stale-guard`、`variant-reject-fragment` 已关联实际测试，索引为 8 covered / 11 pending。
- 简历守卫、版本、导出及 ATS 定向 **35 passed**，覆盖重复原句、同项编辑、片段恢复、隐藏后导出和双标签修订冲突；四种格式实际读回均排除“项目A”并保留“项目B”，DOCX 由 python-docx 打开。
- 全量 Python **504 passed**（1 条 Starlette 上游弃用提醒）；浏览器 **15 passed**。
- Vue 类型检查与构建、Ruff、契约生成、问题索引、发布检查和 `git diff --check` 通过。

### 边界与下一步

- 本轮无数据库迁移、无真实模型调用。旧修订的可选来源字段不会被自动赋予新的确认状态；历史定稿不原地改写。R17 处理材料重复 ID、待确认占位、定稿入选清单及同页版本刷新。

## R17 修复重复生成，明确材料审核和交付状态（2026-12-28）

### 已完成

- 新材料条目使用 uuid4 全局字符串 ID，旧 greeting-0 等 ID 按 kit_id + item_id 继续可读。创建包和条目同事务写入，验证与模型请求不持 SQLite 写锁；同岗、跨岗和同渠道重复生成均可独立编辑。
- version 7 新增材料入选清单、逐题 question 和共享 `generation_operations`。操作表仅存载荷 SHA-256、状态和资源 ID；相同操作重发返回原包，不同载荷返回 409，运行中不盲重试。
- 条目保存重算状态与待确认原因，非空不再等于 ready。占位文本、原样保存、仅删除提示词均不能绕过确认；本人补齐后需明确确认。定稿要求至少一个入选条目且全部 ready，可显式排除其他项并冻结 selected_item_ids；导出与复制共用相同检查。
- ZIP 保持 UTF-8 和稳定去重文件名，多问答不会同名覆盖；导出或复制不生成 submitted 事件。新增 kit.generated/item_checked/approved/exported 计数日志。
- VariantEditor 定稿向父级发送记录，ApplicationKit 同页刷新并按 run/job/index 过滤；下拉显示来源简历、定稿时间与修订。前端支持入选排除及补齐确认。

### 实际验证

- 原始反例 `kit-repeated-channel`、`kit-placeholder-export`、`approval-picker-refresh` 已关联测试，索引达到 **11 covered / 8 pending**。
- 材料定向 **15 passed**：同岗两包、独立条目修改、占位原样 PATCH、部分入选 ZIP、操作重放和异载荷 409 均通过；ZIP 实际解压无占位、无重名。
- 新增 `frontend/e2e/preparation.spec.ts`，实际创建并定稿后无需重载即可选择来源简历 rev 1。首轮仅缺 ATS mock，补齐后浏览器 **16 passed**。
- 全量 Python **508 passed**（1 条 Starlette 上游弃用提醒）；Vue 构建、Ruff、契约、索引、发布检查与 `git diff --check` 通过。

### 边界与下一步

- R14–R17 对应 11 条原始反例全部自动化通过，形成材料可交付里程碑。真实 GLM 未调用，操作中断后的恢复查询在 R23 扩展。R18 开始统一旧看板、事件有效集和实投版本绑定。

## R18 统一投递状态、事件顺序和版本绑定（2026-12-28）

### 已完成

- 新增 `app/business/application_state.py`，以纯函数计算有效事件：校验更正目标、重复覆盖和循环，按 occurred_at、recorded_at、稳定 ID 重放，阶段只推进不因晚录回复倒退；统计与投影共用有效事件集。
- 旧 PUT 汇入 TrackingStore 同一事务。首次阶段变化创建 legacy_snapshot 并注明实际时间未知，纯备注不新增投出；已有真实事件时覆盖阶段返回 409。历史看板备注和截止日保留，新事件备注不覆盖岗位备注。
- 材料绑定要求本岗位 approved，包绑简历时必须明确选择同一定稿及修订；version 8 新增 `source_type=variant/other/unknown`，旧 variant_id 输入自动归类 variant。轮次 operation_id 复用共享操作表，双击返回原轮次、异载荷冲突。
- applied_at 仅来自有效 submitted，closed_at/outcome 仅来自有效结局；更正误录投递后 applied_at 与统计同步恢复。补录 24 日投递、26 日面试、25 日回复保持面试且备注不丢失。

### 实际验证

- 原始反例 `kit-draft-attempt`、`board-legacy-stage`、`board-out-of-order`、`event-key-date` 全部覆盖，索引达到 **15 covered / 4 pending**。
- 投递、统计、面试与材料相关定向 **43 passed**，另验证轮次操作重放、跨版本材料绑定及更正后投递量为 0。
- 新增 `frontend/e2e/tracking.spec.ts`，旧入口保存已投后卡片移动，时间线显示历史记录，未知日期统计可见；浏览器 **17 passed**。
- 全量 Python **514 passed**（1 条 Starlette 上游弃用提醒）；Vue 构建、Ruff、契约、索引、发布检查及 `git diff --check` 通过。

### 边界与下一步

- 迁移只在合成新库及旧版夹具演练，未触碰用户库。R19 继续处理提醒重排、观察截止、时区和删除影响预览。

## R19 反馈确认、时区、提醒、统计和删除（2026-12-28）

### 已完成

- 延后提醒必须提供新 due_at，响应恢复 open；version 9 为旧 postponed 行增加 needs_reschedule，单独显示“需重新安排”，不猜测新日期。逾期、今天未到期和随后窗口互斥，查询使用左闭右开区间。
- 提醒 PATCH 响应直接更新列表，避免 busy 阻止刷新；路由校验非法时刻、反向区间和分组。统计新增独立 cutoff，样本区间与后续事件观察时点分离，不再把未来结束边界当观察截止；有效事件与更正口径沿用 R18。
- 新增 `GET /jobs/{id}/deletion-impact`，按真实关系返回岗位版本、看板、轮次、事件、提醒、公司资料及保留的报告/定稿/材料/会话。前端永久删除前展示数量并建议归档，未扩大原级联范围。

### 实际验证

- `reminder-postpone` 已关联后端及浏览器场景，索引为 **16 covered / 3 pending**。
- 提醒、统计、反馈定向 **29 passed**：无新时间拒绝、延后恢复 open、正确窗口重现、观察截止前后面试计数、删除影响数量均通过；原 4 条已投 + 1 条未知日期样本口径不变。
- 浏览器 **17 passed**，覆盖输入新时间后的 PATCH、互斥提醒区块与旧看板场景。全量 Python **517 passed**（1 条 Starlette 上游弃用提醒）。
- Vue 构建、Ruff、契约、索引、发布检查及 `git diff --check` 通过。

### 边界与下一步

- 未使用真实邮箱、私信或日历服务；提醒仍只在页面打开时计算。R20 继续打通实投版本、本人证据、公司资料即时刷新和面试反馈。

## R20 打通档案、定稿、投递版本与面试（2026-12-28）

### 已完成

- 本地面试反馈只按当前题目的本人 star.evidence 核验业绩，jd_refs 不再证明个人数字或技能。辅助反馈改用 `LLMClient.structured(Feedback)`，强制 private，保留本地未核实项，模型评价不升级为事实，provider 错误保留原回答并降级。
- version 10 为面试会话冻结 variant_revision，并新增按 job_id、attempt_id、run_id 过滤的 `GET /interview-sessions`；旧 plan_json 保持原样，不从当前简历补历史题目。
- 公司资料新增、编辑、删除直接使用响应更新列表及修订，避免 busy 阻止刷新；首次保存立即移除空状态。
- 报告详情新增候选事实读取，展示来源原句与定位并保存 pending；个人材料命中经本人勾选后可携带 material_id、行号和原句另存待核实事实，均不直接修改画像、评分或原简历。

### 实际验证

- `interview-evidence-owner`、`note-missing-refresh` 已覆盖，索引为 **18 covered / 1 pending**。
- 面试、会话、档案与材料定向 **28 passed**：JD 20% 不得支持个人业绩、本人 8% 可命中、结构化辅助保留未核实、attempt 定稿修订和会话过滤均通过。
- 全量 Python **519 passed**（1 条 Starlette 上游弃用提醒）；浏览器 **17 passed**，公司资料首次新增立即可见。Vue 构建、Ruff、契约、索引、发布检查及 `git diff --check` 通过。

### 边界与下一步

- R14–R20 对应 18 条原始反例全部自动化通过，形成投递与面试可追溯里程碑。真实 GLM 未调用，辅助反馈仅使用替身。R21 开始整理四个工作区、按需加载和导航恢复。

## R21 重构四个工作区，减少重复读取和错位（2026-12-28）

### 已完成

- 岗位卡片新增“分析此岗位”，点击时按需读取当前简历并复用提交锁；无简历先引导选择。归档岗位默认不混入卡片列表，刷新期间按钮禁用避免竞态。
- 历史详情分为匹配依据、简历与材料、面试，默认只渲染匹配依据，切岗复位；版本、回答、公司资料和练习按需挂载。技能解释改为显式按钮，发送技能名与 JD 摘要，每批最多 8 项并复用结果。
- hash 仅保存 view、run_id、原始 job_index 和分区，刷新/返回可恢复，正文、偏好、detail_token 和草稿会话号不入地址。岗位/历史/看板按工作区读取所需列表，不再每次全读全部资源。
- `/health/capabilities` 只公开 max_jobs，前端默认 20 并在可用时读取配置；健康检查不初始化模型。

### 实际验证

- Vue 类型检查与生产构建通过；原测试更新为显式操作路径，断言内容未减少。浏览器 **17 passed**，覆盖真实卡片直达、材料/面试分区、缺快照禁用、技能解释失败重试及公司资料刷新。
- 与 R22 合并执行全量 Python **521 passed**（1 条 Starlette 上游弃用提醒）；Ruff、契约、索引、发布检查及 `git diff --check` 通过。

## R22 解释评分分母，接入处理优先级（2026-12-28）

### 已完成

- MatchResult 新增可选 score_explanation，逐项返回配置权重、可计算性、原始值、实际权重、贡献、证据状态和缺项原因；评分 1.3 与历史分数不变，旧报告继续显示原分与原解释。
- ScoreBreakdown 展示“仅覆盖 N/100 权重”和全部维度，不可计算维度明确不计分。
- 投递清单支持按匹配分或处理顺序，接 `GET /runs/{id}/priorities` 并显示原因/下一步。优先级显式 ready→confirm→needs_info→conflict→followup，组内按意向、截止、原分和原索引，支持固定时钟并消除动态导入。

### 实际验证

- 评分与优先级定向 **38 passed**：技能 35、加无关项目 50、加无关工作 60 的权重和 100/70/58.33 分完全一致；缺项原因、分组顺序和固定时钟通过。
- 前端构建及上述 **521 passed / 17 passed** 全量回归通过，历史报告和 job_index 保持原样。

### 边界与下一步

- 合成排序仍不代替独立人工盲评，本轮未调整权重或收集新人工标签。R23 开始统一模型尝试计量、恢复与缓存边界。

## R23 模型计量、重试预算、流式进度和缓存（2026-12-28）

### 已完成

- 新增 `llm.attempt_finished`，每次物理调用记录 method、result、attempt_no、耗时和用量；`llm.completed` 汇总逻辑操作。function calling 两次失败 + json_object 第三次成功计为 1 操作、3 调用、输入 30、输出 6。
- SDK 受控路径隐式重试改为应用层按 LLM_MAX_RETRIES 管理，重试失败也有物理序号；新增 json_object 配置别名，保留 ADR-091 修复与 Schema 校验。
- 新增 `GET /library/operations/{id}` 查询材料/轮次状态和资源，不返回正文。流式增加 operation.finished 与 stream.disconnected。
- 缓存记录命中/淘汰，解析键包含组件类型、模型与结构化方法；容量和即时过期策略不变。

### 实际验证

- `usage-repair-accounting` 已覆盖，**19 条原始反例全部 covered**。
- 计量、流、材料与缓存定向 **40 passed**：三次用量、传输重试、操作查询、129 个 JD 缓存淘汰和模型隔离通过。全量 Python **524 passed**，浏览器 **17 passed**。
- 前端构建、Ruff、类型生成、问题索引、发布检查及 `git diff --check` 通过。

## R24 扩展草稿交接和故障恢复（2026-12-28）

### 已完成

- 工作台仅允许 HTTP 回环根路径，非法外网、子路径、凭据、查询参数和端口在保存时直接报错。弹窗区分已打开、已收到预览与交接待处理，后台 delivery-result 会更新后续状态。
- 以 chrome.storage.session 保存信封、origin 和过期时刻，内存 Map 仅加速。注入后主世界等待同源接收确认，60 秒内最多三次尝试，错误导航/过期/确认后清理；重复 session 返回相同确认，不重复加入。
- 网页确认只用于去重，已有未确认草稿明确拒绝覆盖；满容量时保留草稿。配置与信封新增 8 条 Vitest。

### 实际验证

- 扩展 typecheck、build 通过，**26 passed**（18 提取基准 + 8 配置/信封）。
- 独立临时 Chromium 有头模式实际加载 MV3：`scripts.verify_extension` 返回 extraction=true、acknowledgement=true、user_accepted=true、write_requests=0。合成 JD 满足 120 字阈值，用户带入后正文一致，确认前无写入或模型请求。
- 浏览器全套 **18 passed**，新增重复接收确认场景；真实 BOSS 与 Edge 未覆盖，后台休眠的准点物理清除不承诺。

### 下一步

- R25 完成连续新旧库、CI、启动和部署验收。Docker daemon 当前不可用，将单独记录未验证项。

## R25 连续验收、部署和文档交付（2026-12-28）

### 已完成

- CI 保留 Python、类型生成、前端构建/浏览器和发布检查，新增独立扩展 job（typecheck、Vitest、build）、库契约生成 diff、问题索引及 `scripts.verify_workbench_offline` 连续场景。
- 连续验收入口覆盖同一临时库的档案确认、岗位版定稿、材料生成与操作重放、实投绑定、乱序事件、提醒延后、面试复盘、统计和删除预览；从空库与构造 v5 库分别运行，重启后核对报告、轮次和会话。
- `doctor --local` 检查 Python、前端、SQLite 可写与端口；完整 doctor 保留模型、向量、重排和知识库检查。start.cmd 默认本地启动，`start.cmd --full` 执行完整诊断，缺 .env 时提示可用范围。
- README 增加 R08–R13 后端/页面/离线/真实验证/限制表、启动降级与最新行为；旧 R08–R13 状态、开发文档、第三方 NOTICE、M1 本地差异均已同步。真实模型未调用，mock 与真实 MV3 分开记录。

### 实际验证

- 连续新库：passed，2 岗位、2 匹配、8 个连续阶段、模型调用 0；v5 旧库：passed，同口径，重启验证均通过。
- 全量 Python **524 passed**（1 条 Starlette 上游弃用提醒）；浏览器 **18 passed**；扩展 typecheck、build 与 **26 passed**。
- 真实 MV3 临时 Chromium 交接再次通过，write_requests=0；Vue 构建、Ruff 检查与格式、库契约/类型生成、19/19 问题索引、发布检查、离线 eval、`git diff --check` 全部通过。
- `doctor --local` ready=true。Docker daemon 连接失败（`dockerDesktopLinuxEngine` 不存在），因此本轮未重建或运行容器；未执行真实 GLM、真实 BOSS、Edge 或远端 CI，未宣称这些环境通过。

### 回退与交付边界

- 迁移均用合成新库和构造旧库，未替换用户数据。异常时按模块关闭辅助生成、事件写入或扩展交接，保留历史只读、原事件和本地导出；旧库先备份恢复再切换，不把新结构直接交给旧写程序。
- R14–R25 全部轮次完成，19 条原始反例均有实际运行测试。后续外部验收顺序建议：远端 CI 与 Docker → 真实 GLM 合成输入 → 真实 BOSS/Edge → 独立人工盲评集。

## R25 最终补漏复核（2026-12-28）

- 存档/即时分析 operation_id 已接入恢复与异载荷 409；存档资源与完成状态同事务提交。事件提交联动当前岗位、提醒、统计和焦点，selectedRun 已统一，旧包可 fork，确认事实以独立条目进入审核。
- 实投时间线展示定稿/材料/来源类型，只有 submitted 后显示已投版本；面试会话按 attempt/run 恢复。单次结构化物理请求上限 3，15 分钟即时快照过期有测试。
- 补漏定向 **53 passed**；最终全量 Python **528 passed**（1 条 Starlette 上游弃用提醒）；最终浏览器 **18 passed**。
- 最终连续空库与 v5 库均 passed，真实 MV3 再次 extraction/acknowledgement/user_accepted=true、write_requests=0。最终 Ruff、类型生成、19/19 索引、发布检查及 `git diff --check` 通过。
- 未验证范围不变：Docker、真实 GLM、真实 BOSS、Edge 和远端 CI；独立人工盲评集待建设。

## 外部验收一：远端 CI 与 Docker（2026-12-28）

### 远端与本地闸门

- 提交 `b6a8af177536ac03f49456439d0ad713a968a40d` 已推送 `main`。实际 [GitHub Actions run 52287222786](https://github.com/gaofengzd/JobPilot/actions/runs/52287222786) 的 `offline`（job 161701625552）与 `extension`（job 161701625197）均为 completed / success，未以历史 run 或本地结果代替。
- 后续验证工具提交 `f96d8bae2f3f317ada1b8af69e1334ff559ab352` 的 [GitHub Actions run 52300603198](https://github.com/gaofengzd/JobPilot/actions/runs/52300603198) 也已完成：offline（job 161746258485）与 extension（job 161746257832）均 success，包含冻结盲评集检查。证据为 `log/remote-ci-f96d8ba.json`；汇总 JSON 为 `docs/release/external-acceptance-2026-12-28.json`。
- 验收文档提交 `044d0e5908e0d565d56ca9fd04f471c166d5724b` 的 [run 52301616162](https://github.com/gaofengzd/JobPilot/actions/runs/52301616162) 同样 offline / extension success，证据为 `log/remote-ci-final.json`。
- 推送前实测 Ruff 检查与格式、Python **528 passed**（1 条 Starlette 上游弃用提醒）、Vue 构建、浏览器 **18 passed**、扩展 typecheck/build 与 **26 passed**。类型/库契约生成、19/19 问题索引、发布检查、连续空库/v5 库和 `git diff --check` 均通过；组合命令的 5 分钟超时只中断了后续扩展步骤，扩展随后独立完整通过。

### 容器实测

- Docker Desktop / Linux 引擎 `29.3.0` 实际构建 `jobpilot:1.1-external`，镜像 ID `sha256:b16d05cf642878733493598e8a7154ac35a925d4f4e57650910fa5078b69f45f`，运行用户 `jobpilot`。首次 `docker run` 与镜像解包并发超过 120 秒，未进入容器检查；解包完成后重新验收。
- 新增 `scripts/verify_container.py`，使用合成 SQLite 和注入测试服务预置历史，不读取用户库。容器内 LLM 地址固定为不可用回环端口，本阶段外部模型调用为 0；BGE 权重只读挂载且禁用模型下载。
- 最终 `log/docker-acceptance.json` 为 **passed**：网页 HTTP 200、Docker health=healthy，历史含 1 个匹配；本地 BGE + 重排返回 1 条命中且 `reranked=true`，岗位备注写入后停止并启动同一容器，历史与 19 字节最小 Markdown 导出摘要完全一致，`restart_verified=true`。
- 无权重挂载的独立容器仍能读取历史并导出同一正文；缺失向量权重时检索按既有契约返回 HTTP 500 / `MatchCalculationError`，不伪造检索结果。主/降级容器日志保存在 `log/docker-acceptance-main.log` 与 `log/docker-acceptance-degraded.log`。
- 第二次验证发现最小简历 Markdown 合法正文恰为 19 字节，已将验证脚本的任意“大于 20 字节”断言改为完整正文断言；未修改应用导出实现。验证脚本 Ruff 与格式检查通过，临时容器已删除。

### 当前边界

- 容器中的历史由测试替身预置，不能据此宣称容器内真实 GLM 分析通过。真实 GLM 合成输入、真实 BOSS/Edge 与独立人工盲评分别验收并记录，后两者不得用合成站点或模型标签代替。

## 外部验收二：真实 GLM 合成输入（2026-12-28）

- 实际执行 `PYTHONUTF8=1 uv run --locked --no-sync python -m eval.workbench_eval --live --output log/workbench-live-external.json`，配置模型为 **glm-5-turbo**，仅发送脚本内的合成简历和两条合成 JD。报告五项均为 `ok=true`，模型调用与本地 BGE/FAISS 检索分开计量。
- 首次双岗对比 `status=success`，后端岗 **89.58**、前端岗 **17.38**，耗时 155885 ms（含本地向量冷加载），4 次物理调用，输入 5036 / 输出 726 tokens。重复双岗对比分数一致，295 ms，缓存命中，新增物理调用 0。
- 即时分析 `status=success`，1 组优缺点，1796 ms，物理调用 1，输入 870 / 输出 17 tokens；技能解释 1279 ms，物理调用 1，输入 383 / 输出 48 tokens。本地材料检索 `ok=true`、`reranked=true`，70244 ms，物理模型调用 0。全程共 **6 次物理调用**，输入 **6289** / 输出 **791** tokens；未配置价格，费用保持 null，不估算。
- 首个后端 JD 的初次结构化输出出现 `unmarked_skill_classification`，两项技能分类标记未通过校验。应用执行一次受控修复，随后过滤不可核验的 `required_skills` 字段并完成报告；未放宽事实校验或把模型补全当事实。最终合成排序满足该用例预期，但这不证明所有 JD 的分类完整性或普遍准确率。
- 同报告中的 11 条技能案例与 4 组排序仍是规则合成期望，排序 1.3 的 NDCG@3 / Spearman=1.0 不是独立人工标签结果。证据保存在 `log/workbench-live-external.json`。

## 外部验收三：真实 BOSS 与 Edge（2026-12-28）

- 本机实际 Edge **159.0.4402.78**，以临时 profile 加载当前 `extension/dist` MV3，不读取用户浏览器登录态。`scripts.verify_extension` 新增显式 `--source-url` 与 Edge 渠道，真实站点入口为 `extension/tests/live-handoff.e2e.mjs`，默认离线入口保持独立。
- 实际只读打开[公开 BOSS 岗位](https://www.zhipin.com/job_detail/83fd81bc330e07750nZ73NW4EVtS.html)，HTTP 导航状态 200，但最终导航到 `https://www.zhipin.com/web/passport/zp/security.html`，原始响应 41402 字符，页面随后为 `about:blank`，没有可核验的岗位正文。原始日志为 `log/edge-boss-live.log`，限制结论为 `log/edge-boss-platform-limit.json`。
- 第一次测试通过 CDP 打开弹窗后在空页提取失败；第二次记录上述安全端点，Edge `chrome.action.openPopup()` 调用未返回错误。随后已补充安全重定向识别，后续遇到该限制直接返回 `platform_limited`，不把空页权限错误当作 BOSS 提取失败或通过。
- **真实 BOSS 正文提取、工作台接收确认和用户带入均未完成**，未登录、未绕过验证、未提交或自动投递，也未扩大扩展站点权限。没有使用合成页面代替真实站点成功结论。
- 修改后的默认 `scripts.verify_extension` 再次通过真实临时 Chromium MV3：extraction=true、acknowledgement=true、user_accepted=true、write_requests=0，日志为 `log/extension-offline-after-live.log`。真实 Edge 脚本通过 `node --check`，宿主 Python 检查与格式通过；这是离线回归证据，不消除上述真实站点限制。

## 外部验收四：双人盲评数据就绪，人工部分待完成（2026-12-28）

### 已冻结的数据与工具

- 新增 `eval/blind_eval.py`、`eval/datasets/blind_ranking_v1.json` 和 `eval/annotations/blind_v1/`。版本 **blind-ranking-2026.1** 的 SHA-256 为 `8cfe17a1584f05ae3a7140353dcf0a42ff0b16ba856aefa22745a0318fce01d1`。
- 后端、前端、数据分析各 **10 组三岗对比**，共 **30 组、90 个岗位、15 个独立简历来源**。dev 18 组 / 54 岗位，holdout 12 组 / 36 岗位；同一 source family 的两组只在同一集合，不按岗位或单组泄漏。
- A/B CSV 使用不同确定性顺序，只含合成简历、岗位和空标签列，不含 scenario、split、系统分数或模型建议。源数据含 15 个明确硬冲突场景与 6 个信息不足场景，这些是输入设计而非人工标签。
- `annotation_guide.md` 规定 0–3 相关性、1–3 唯一顺序、硬冲突 yes/no/unclear、信息不足 yes/no 和必要理由。两名人员必须填写不同 person_ref、完成时间、独立声明 true、模型辅助 false。复核表保存双方标签、最终标签、复核人、时间和理由。
- 指标计算器分别报告 NDCG@3、Spearman、top1 的有效分母，硬冲突漏报、信息不足及 1.1/1.3 top1 变化和岗位对逆序；unclear 不进入硬冲突指标分母。只有标签、声明与全部复核完成后才运行模型评分和出报告。报告保存两份标签、声明与复核表的 SHA-256，成功后 manifest 才转为 completed 并记录报告摘要。
- CI 新增 `uv run --locked python -m eval.blind_eval --check`，验证冻结文件而不覆盖人工标签。本机生成与 `--check` 均 passed；`tests/test_blind_eval.py` **7 passed**，包括临时目录内合成标签的提交→分歧→复核→指标全流程。临时测试标签不是人工证据。
- 外部验收工具变更后的全量 Python **535 passed**（1 条 Starlette 上游弃用提醒）；Ruff 检查与格式、发布检查、19/19 问题索引、冻结数据检查及 `git diff --check` 均通过。

### 尚未完成的人工验收

- 正式 `annotator_a.json`、`annotator_b.json` 的 person_ref、completed_at 和声明均为空；两份 CSV 标签均为空。实际 `--evaluate` 在 `Annotator a has no valid independent human declaration` 停止，证据为 `log/blind-eval-pending.log`。
- **目前没有两名独立人员标注、分歧复核或人工指标报告**，未生成正式 `metrics.json` 或 `predictions.json`，也没有可报告的独立人工 NDCG/Spearman/硬冲突漏报数值。manifest 保持 `pending_two_independent_people`。
- 下一步必须由两名真实人员按指南独立标注，收齐后运行 `uv run --locked --no-sync python -m eval.blind_eval --evaluate`，复核 `review.csv` 后再次执行生成最终报告。不能用两个 AI 评审或程序预期替代人工。
