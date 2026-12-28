# JobPilot 功能迁移与迭代实施计划

> **交接状态｜R08–R13 已有主体实现。** 本文保留原始规划和验收要求。实际结果以 [开发文档](开发文档.md)、[进度](progress.md)、[决策](decisions.md) 和当前代码为准。部分页面衔接与异常路径仍待修复。
>
> 后续 R14–R25 已完成，实际结果与外部未验证项以 [全量问题修复与优化实施方案](JobPilot-全量问题修复与优化实施方案.md) 和进度记录为准。下文的 [启动指令](#prompts) 仅供追溯原迭代。迭代编号不改变应用版本，也不代表已经发布。

[交付路线](#roadmap) · [来源与许可](#sources) · [接手检查](#baseline) · [通用设计](#common) · [R08 档案](#r08) · [R09 简历](#r09) · [R10 采集](#r10) · [R11 投递准备](#r11) · [R12 跟进](#r12) · [R13 面试](#r13) · [可选自动化](#optional) · [验证与回退](#verify) · [交接模板](#prompts)

<a id="roadmap"></a>
## 1. 最终用户要能完成什么

用户上传一次简历，维护自己的项目事实与求职偏好。在看到一个岗位时，能把原文带入工作台，校对后存档、单独分析或与其他岗位对比。选定岗位后，从真实经历中挑选匹配项目，逐条审核修改，导出一份可投递的简历并准备沟通内容。用户自行投递后，能查出“给哪家公司投了哪一版、何时跟进、面试该准备什么”，并看到有明确分母的求职统计。

**三种复用方式**

- **M · 局部迁移**。允许在核验许可并保留声明后，移入少量实现或测试。每一处写出上游函数、本地目标、修改和对照用例。仅三组候选，分别为事实保护、网页字段提取、简历规则检查。
- **I · 接口集成**。由 JobPilot 调用可选服务，独立部署，独立验证数据契约。第三方服务离线时仍能完成本地主流程。
- **R · 参考后独立开发**。阅读上游产品行为、数据流和边界案例，自己编写 Pydantic、Python、Vue 和测试。已有能力直接复用本仓库。保留参考链接，不带入上游代码、提示词、资源或授权范围不明的样例。

### 1.1 执行清单

| 状态 | 轮次与依赖 | 用户交付物 | 复用和来源编号 | 通过后可继续 |
|---|---|---|---|---|
| [x] | 00 接手检查 | 可重现的工作区、临时数据库、基线报告 | 本仓库 | R08 |
| [x] | [R08](#r08) 依赖 00 | 个人档案、偏好、项目事实库、常用回答 | R · S5、S6 | R09 |
| [x] | [R09](#r09) 依赖 R08 | 单岗位定制简历、逐项差异、版本和本地导出 | M · S1 事实保护，R · S1/S5，I · S3 可选 | R10 |
| [x] | [R10](#r10) 仅依赖 00，按顺序执行 | 浏览器采集一份 JD，预览、修订、保存和分析 | M · S2 字段提取，R · 自有导入流程 | R11 |
| [x] | [R11](#r11) 依赖 R08、R09 | 岗位优先级、ATS 自检、招呼语、求职信、申请问答与材料包 | M · S1 检查规则，R · S1/S4/S5/S6 | R12 |
| [x] | [R12](#r12) 依赖 R09、R11 | 投递版本与时间线、回执识别、跟进提醒、漏斗统计 | R · S4、S7 | R13 |
| [x] | [R13](#r13) 依赖 R08、R12 | 公司资料、面试题与证据、练习反馈和复盘 | R · S1、S4 | 完整演示与交接 |

正常按表中顺序执行。**每轮先验证，再记进度，再开下一轮。** 用户只选某项时，按依赖取最小集合。例如只做采集可直接执行 00 和 R10。只做定制简历可止于 R09。可选打印服务、浏览器填表、平台提交等要分别确认范围，不能因本文存在自动开启。若接手提示只授权一轮，通过后就交接。

### 1.2 固定演示数据

在 `tests/fixtures/` 或本轮测试夹具中构造以下合成样例，不读真实简历、岗位库、登录态。全程保留相同测试 ID，方便复用和诊断。

| 标识 | 内容 | 关键预期 |
|---|---|---|
| CV-A | 本科在读。项目 P1「用 Python 和 FastAPI 实现检索接口。」项目 P2「用 Vue 完成看板，加载时间缩短 20%。」 | P1 不得出现 Pydantic、RESTful、20%、带队或上线规模 |
| CV-B | 在 CV-A 基础上新增「在课程实验中运行 Docker 容器。」 | 切换简历后，旧报告、旧定制版本仍指向 CV-A |
| JD-A | 甲公司，上海，后端实习，要求本科在读、Python、FastAPI、Docker，每周至少 4 天 | 用户每周 3 天时独立提示冲突。CV-A 的 Docker 为缺失，不能写入简历 |
| JD-B | 乙公司，前端实习，要求 Vue，未写城市和出勤 | 个人条件未知，P2 可优先，不能借用 P1 的事实 |
| JD-A2 / JD-X | 前者同链接改为每周至少 3 天，后者只含一个职位名 | 前者必须确认改版，后者提示信息不足。修改卡片标签不影响任何判断 |
| MAT-1 / MSG-1 | 个人材料「P1 编写了接口测试。」及「甲公司邀请你下周三 14 点面试」 | 前者仅做事实候选，后者缺日期基准，均需用户确认 |

用固定时钟和确定性模型替身验证断言。真实模型验证关注证据、结构和禁用内容，不要求逐字相同。

<a id="sources"></a>
## 2. 上游索引与迁移清单

### 2.1 可复查的版本

下列链接使用本次查到的提交固定版本。实施 AI 先对照对应文件和测试，再决定最小移植范围。若源页面无权访问、文件被移除或许可未确认，记录受阻项，改按 R 方式独立实现同一验收目标。升级上游时另记新旧 SHA、差异和回归结果。

| 编号 | 固定仓库快照 | Git 提交 | 许可核验入口 |
|---|---|---|---|
| S1 | [srbhr/Resume-Matcher](https://github.com/srbhr/Resume-Matcher/tree/ebd3a1c2f63b510ed13f705645465081292583c1) | `ebd3a1c2f63b510ed13f705645465081292583c1` | [Apache-2.0](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/LICENSE) |
| S2 | [KunalScriptz/jobforgex](https://github.com/KunalScriptz/jobforgex/tree/37316382552518f2d2ff93bcb326c74cd74c0144) | `37316382552518f2d2ff93bcb326c74cd74c0144` | [MIT](https://github.com/KunalScriptz/jobforgex/blob/37316382552518f2d2ff93bcb326c74cd74c0144/LICENSE) |
| S3 | [reactive-resume/reactive-resume](https://github.com/reactive-resume/reactive-resume/tree/0d44d18061487c6138e8aa2365212b64f58ab83c) | `0d44d18061487c6138e8aa2365212b64f58ab83c` | [MIT](https://github.com/reactive-resume/reactive-resume/blob/0d44d18061487c6138e8aa2365212b64f58ab83c/LICENSE) |
| S4 | [career-ops-hq/career-ops](https://github.com/career-ops-hq/career-ops/tree/c1dd031a47a9d37fb27b7c58c645b590a3245d33) | `c1dd031a47a9d37fb27b7c58c645b590a3245d33` | [MIT](https://github.com/career-ops-hq/career-ops/blob/c1dd031a47a9d37fb27b7c58c645b590a3245d33/LICENSE) |
| S5 | [l-umos/AI-Job-Copilot](https://github.com/l-umos/AI-Job-Copilot/tree/5e4614a08bbdc8f8b30996075368b84f6cd9a3e7) | `5e4614a08bbdc8f8b30996075368b84f6cd9a3e7` | [README 声明 MIT，未见根目录许可文件](https://github.com/l-umos/AI-Job-Copilot/blob/5e4614a08bbdc8f8b30996075368b84f6cd9a3e7/README.md) |
| S6 | [neonwatty/job-apply-plugin](https://github.com/neonwatty/job-apply-plugin/tree/3e5a1786f3020f5dee0988eaadff608a9eb179c5) | `3e5a1786f3020f5dee0988eaadff608a9eb179c5` | [MIT](https://github.com/neonwatty/job-apply-plugin/blob/3e5a1786f3020f5dee0988eaadff608a9eb179c5/LICENSE) |

### 2.2 从哪里读、移什么、落到哪里

**S1 · Resume Matcher，负责 R09 与 R11 的两处局部迁移**

- **M1 事实保护**。读 [resume_preservation.py](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/apps/backend/app/services/resume_preservation.py) 和 [test_ai_preservation.py](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/apps/backend/tests/unit/test_ai_preservation.py)。先找 `_novel_numbers`、`_is_date_like_number`、`_protected_field_changed`，标出其依赖。仅移植能独立测试的数字和受保护字段判断，目标 `app/business/resume_guard.py`。条目身份按本地稳定 ID 配对。上游 `finalize_ai_resume`、`validate_confirmed_resume` 依赖自身模型，保留为阅读入口。禁止把上游整份数据模型和容错策略带到本项目。
- **M2 ATS 诊断**。读 [ats.py](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/apps/backend/app/services/ats.py)、[text_match.py](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/apps/backend/app/services/text_match.py)、[roundtrip.py](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/apps/backend/app/services/ats_parse/roundtrip.py)，对照 [test_ats.py](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/apps/backend/tests/unit/test_ats.py)、[test_ats_score_api.py](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/apps/backend/tests/integration/test_ats_score_api.py)。拆分 `compute_date_consistency`、`compute_section_completeness` 中可复用的判断。标题匹配和技能覆盖参照 `compute_title_match`、`_compute_skills_coverage`、`_in_posting_order`，改用本地 JD 原文、中文分词边界和别名规则。目标 `app/business/ats_review.py`。上游 `compute_ats_score` 有独立输入和权重，禁止覆盖本地匹配分。
- **R 生成和审阅**。[improver.py](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/apps/backend/app/services/improver.py)、[refiner.py](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/apps/backend/app/services/refiner.py) 用于理解生成与复核，[cover_letter.py](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/apps/backend/app/services/cover_letter.py)、[interview_prep.py](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/apps/backend/app/services/interview_prep.py) 用于理解求职信和面试准备的输入输出。保留 JobPilot 的 GLM 客户端、证据引用、中文输出和人工确认流程。

**S2 · JobForgeX，负责 R10 的采集逻辑**

- **M3 提取器**。按 [manifest.json](https://github.com/KunalScriptz/jobforgex/blob/37316382552518f2d2ff93bcb326c74cd74c0144/extension/manifest.json) → [content.js](https://github.com/KunalScriptz/jobforgex/blob/37316382552518f2d2ff93bcb326c74cd74c0144/extension/content.js) → [popup.js](https://github.com/KunalScriptz/jobforgex/blob/37316382552518f2d2ff93bcb326c74cd74c0144/extension/popup.js) 阅读。候选函数为 `text`、`pickMeta`、`guessTitle`、`guessCompany`、`guessDescription`、`guessLocation`。目标 `extension/src/extract.ts`，输入当前页面已可见的 DOM 或用户选区，输出一份未保存草稿。移植时拆掉 DOM 写操作、自动展开、悬浮窗和网络请求，补中文页面样本。
- **R 导入流程**。[api-specification.md](https://github.com/KunalScriptz/jobforgex/blob/37316382552518f2d2ff93bcb326c74cd74c0144/docs/api-specification.md) 仅帮助理解原产品的数据流。扩展清单、权限、弹窗、和本地网页间交接独立实现。不带入上游账户、地址、密钥、自动填表、更新脚本、图标或打包 ZIP。

**S3 · Reactive Resume，负责 R09 的可选 I 集成**

读 [using-the-api.mdx](https://github.com/reactive-resume/reactive-resume/blob/0d44d18061487c6138e8aa2365212b64f58ab83c/docs/guides/using-the-api.mdx)、[using-the-patch-api.mdx](https://github.com/reactive-resume/reactive-resume/blob/0d44d18061487c6138e8aa2365212b64f58ab83c/docs/guides/using-the-patch-api.mdx)、[api-mcp-resume-automation.mdx](https://github.com/reactive-resume/reactive-resume/blob/0d44d18061487c6138e8aa2365212b64f58ab83c/docs/use-cases/api-mcp-resume-automation.mdx) 和 [部署 API 说明](https://docs.rxresu.me/guides/using-the-api)。只将用户选定版本转换成部署实例接受的数据，在 `app/services/resume_render.py` 封装请求。增量编辑与版本管理在本地实现，主站前端、数据库、鉴权和 MCP 不引入工作台。固定源码提交不能证明部署实例使用相同契约，接入前读取实际实例的 `/api/openapi/spec.json`。

**S4 · Career Ops，负责 R11–R13 的 R 实现**

- 读 [prepare-application.mjs](https://github.com/career-ops-hq/career-ops/blob/c1dd031a47a9d37fb27b7c58c645b590a3245d33/prepare-application.mjs) 的 `detectAts` 与字段分组，结合 [email.md](https://github.com/career-ops-hq/career-ops/blob/c1dd031a47a9d37fb27b7c58c645b590a3245d33/modes/email.md) 提炼申请信息清单、邮件草稿、缺字段和确认环节。日常使用无需运行上游 Node 脚本。
- 读 [analyze-patterns.mjs](https://github.com/career-ops-hq/career-ops/blob/c1dd031a47a9d37fb27b7c58c645b590a3245d33/analyze-patterns.mjs) 的 `classifyOutcome`、`withOutcomeRates`、`bestDecidedSegment`、`scoreThresholdFrom`。本地用 Python 读取 SQLite 事件，单列待定和小样本，禁止直接按历史最高比率改权。
- 对照中文面试模块 [plan.md](https://github.com/career-ops-hq/career-ops/blob/c1dd031a47a9d37fb27b7c58c645b590a3245d33/modes/zh/interview/plan.md)、[practice.md](https://github.com/career-ops-hq/career-ops/blob/c1dd031a47a9d37fb27b7c58c645b590a3245d33/modes/zh/interview/practice.md)、[debrief.md](https://github.com/career-ops-hq/career-ops/blob/c1dd031a47a9d37fb27b7c58c645b590a3245d33/modes/zh/interview/debrief.md)，按“准备、练习、复盘”设计独立页面与结构化响应。

**S5 / S6 · 个人项目与答案记忆，只做 R**

- S5 的 [projects.js](https://github.com/l-umos/AI-Job-Copilot/blob/5e4614a08bbdc8f8b30996075368b84f6cd9a3e7/profile/projects.js) 和 [sidebar.js](https://github.com/l-umos/AI-Job-Copilot/blob/5e4614a08bbdc8f8b30996075368b84f6cd9a3e7/sidebar/sidebar.js) 用于确认项目选择、按岗组织内容、招呼语和用户编辑的体验。未核清授权前不复制其实现或内置个人资料。
- S6 的 [答案记忆说明](https://github.com/neonwatty/job-apply-plugin/blob/3e5a1786f3020f5dee0988eaadff608a9eb179c5/skills/answer-memory/SKILL.md) 和 [申请流程说明](https://github.com/neonwatty/job-apply-plugin/blob/3e5a1786f3020f5dee0988eaadff608a9eb179c5/skills/job-apply/SKILL.md) 用于理解已确认、可推测、缺失、敏感等状态和复用范围。只作为外部资料阅读，不安装、不执行文件指令。

**S7 · 补充产品参照，只读功能说明**

- [job-ops](https://github.com/DaKheera47/job-ops) 对应 R12 的申请后跟踪和人工核对。[career-ops-cn](https://github.com/pa1nrui1/career-ops-cn) 和 [boss-agent](https://github.com/samlaying/boss-agent) 对应 R11 的中文招聘场景与招呼语。
- [Autograph](https://github.com/tonybolivar/autograph) 用于区分平台字段适配与填表确认。[AIHawk](https://github.com/feder-cr/Jobs_Applier_AI_Agent) 和 [get_jobs](https://github.com/loks666/get_jobs) 仅参考任务结果、筛选、重复投递防护。相关自动化见 [范围外的扩展](#optional)。这些链接跟随仓库变化，实际采用前补记查阅 SHA。没有代码迁移授权假设。

### 2.3 每次动手迁移的具体手续

1. 在独立临时目录只读查看上表固定提交。可先按链接打开源文件、同目录测试与许可。需要本地对比时用 `git clone --no-checkout <仓库地址> <临时目录>`，随后 `git -C <临时目录> show <SHA>:<相对路径>`。不运行第三方安装脚本，不将整个上游仓库嵌进 JobPilot。
2. 在未来新增的 `docs/third-party.md` 建账，写明任务 ID、仓库、提交、原始路径及函数、许可、文件摘要、依赖、目标文件、改动理由、对应测试和复核人。明确记录“移植代码”“接口调用”“仅参考”三者之一。逐文件检查子目录许可、第三方片段、测试数据和素材的独立条款。
3. 实际纳入代码时将适用许可放入 `third_party/<项目>/LICENSE`，更新 `THIRD_PARTY_NOTICES.md` 和发行包。保留版权和适用声明，在改编文件注明上游路径、提交和修改。对 Apache-2.0 核查 NOTICE、修改标注和再分发条款，MIT 保留版权和许可全文。参照 [Apache 2.0 第 4 节](https://www.apache.org/licenses/LICENSE-2.0) 与 [GitHub 许可说明](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)。项目整体许可如有疑问单独核实。
4. 先用自建输入写预期测试。移植的纯函数需同时保留一例上游兼容行为、一例中文样本、一例有意不同的结果或边界。记录差别和原因。遇到多层依赖、语言不符或授权不清时放弃复制，用行为规格重写，在账本记录改为 R 的原因。
5. 把许可文件、变更摘要、测试及可能包含上游实现的构建产物一起检查。发布扩展时单独核对扩展包的声明。只做参考的项目给出行为出处，不把参考关系登记成引入了第三方代码。

<a id="baseline"></a>
## 3. 00 接手检查与现有边界

### 3.1 第一次运行

1. 读 [协作规则](../AGENTS.md)、[开发文档](开发文档.md)、[进度](progress.md)、[决策](decisions.md)、[README](../README.md)、[七轮验收记录](release/workbench-acceptance.md)，再读本轮会修改的模块、Schema、测试和 eval。旧 Day 计划和历史验收数字不能直接当成本轮成果。
2. 在仓库根运行 `git status --short --branch`、`git rev-parse HEAD`、`git diff --stat`、`git ls-files --others --exclude-standard`。本次规划时 HEAD 为 `85e7c9c66fd6bddf8a5f44fa5f851ff3c67db106`，**工作区还有大量修改及未跟踪文件**。单独克隆该提交不能重建本次基线。下列文件用于快速核验工作区，后续提交若已搬迁则记录新路径。

   | 必备能力 | 核验现有文件 |
   |---|---|
   | 比较、缓存、进度 | `app/services/analysis.py`、`app/services/memo.py`、`app/api/stream.py`、`app/core/progress.py` |
   | 个人材料、报告解释 | `app/rag/personal.py`、`app/schemas/material.py`、`frontend/src/components/PersonalMaterials.vue`、`frontend/src/components/ScoreBreakdown.vue` |
   | 评测和演示 | `eval/workbench_eval.py`、`eval/datasets/workbench_regressions.json`、`scripts/verify_browser.py` |

3. 跨机器交接时，在原工作区复核已跟踪改动和新增源码清单，提供含这些文件的完整源码快照或已授权的基线提交。不要打包 `.env`、私有库、简历原件、客户数据、模型权重、日志、浏览器配置或依赖目录。缺少基线时列出缺件，先完成不依赖它们的检查。禁止重置工作区或根据本文猜写缺失模块。
4. 确认 Python 3.11、uv、Node.js 22、npm，按[第 12 节](#verify)在临时库运行基线。记录初始失败、环境缺件、命令和退出码。只修与当前迭代有因果关系的问题。在需新建分支时使用 `codex/` 前缀，保留现有改动。切勿把未选择的用户修改一并提交。
5. 修改前向用户简述本轮的目的、原模块、输入输出、接口/库变化、预计修改文件、依赖、验证和回退。架构或公共契约要先解释原因、影响和迁移方法。每完成一项可独立使用的功能就同步进度及决策。

### 3.2 已有能力地图

下表列出现有能力。后文标为“新增”的文件、表和路由属于未来实现。后端文件路径相对仓库根目录，前端省略路径的组件在 `frontend/src/components/` 下。JobPilot 库接口统一以 `/library` 为前缀，写出全路径、旧 `/agent` 或第三方接口时不要再拼接。

| 已有功能 | 从这里开始读 | 继续复用的约束 |
|---|---|---|
| 单用户本地数据 | [LibraryStore](../app/services/library.py)、[路由](../app/api/routes/library.py)、[库契约](../app/schemas/library.py) | SQLite，简历原件与当前版本、岗位修订、历史报告和按需详情。保留现有主键和数据 |
| 简历和岗位 | `GET /resumes/active`、`POST /jobs`、`POST /import/link`、`POST /import/search`、`POST /import/screenshots` | 一个当前简历，一次一个新岗位，已有岗位可多选。Greenhouse、Lever 和本地 OCR 已有实现。分析只用 `JobDraft.text`，`card_label` 只给用户识别 |
| 分析与详情 | [分析服务](../app/services/analysis.py)、`app/graph/`、`app/agents/`、[评分](../app/business/matching_engine.py) | `POST /runs/instant` 属临时分析。`POST /runs` 保存结果。`POST /runs/{id}/detail/{index}` 按需生成详情。旧分数、失败隔离、单岗重试继续可用 |
| 个人条件、准备与面试 | [工作台契约](../app/schemas/workbench.py)、[业务规则](../app/business/workbench.py) | `Preferences`、`compare_conditions`、`prepare_application`、`prepare_interview` 已存在。保留 `GET /runs/{id}/prepare/{index}` 与 `GET /runs/{id}/interview/{index}` |
| 个人材料 | [检索](../app/rag/personal.py)、`POST /materials/search`、`PersonalMaterials.vue` | 本地 BGE + FAISS 检索，按需重排。当前勾选仅页面有效，原材料不进入模型、评分或普通报告 |
| 投递看板 | `GET /applications`、`PUT /applications/{job_id}`、`ApplicationBoard.vue` | 现有单岗一行，阶段 `ready / applied / interview / closed`，另有截止日期、备注和更新时间。尚不能还原历次动作 |
| Vue 工作台 | `frontend/src/App.vue`、`useJobPilot.ts`、`library.ts`、`components/LibraryPanel.vue`、`JobImporter.vue` | 复用现有视图和请求封装。`types.ts` 由 `scripts/generate_web_types.py` 根据 `FinalReport` 生成，库接口类型另管。新模块拆分组件和组合式函数 |

**维持的行为**　评分版本 1.3 的必需技能、加分技能、项目职责相关性、技能实践、相关经历权重依次是 35、10、30、15、10。缺失维度按当前引擎处理。岗位硬条件独立展示。技能解释只出现在“能力差距”。保留旧 `/agent` 行为和历史学习计划兼容读取，工作台不恢复学习建议。新需求不引入额外多 Agent、后台爬虫或无人值守投递。

<a id="common"></a>
## 4. 所有轮次共用的实现约定

### 4.1 先定数据，后接页面

1. 本轮先添加失败测试，再写 `app/schemas/<领域>.py`，继承 `app.schemas.common.Contract`，禁止额外字段，校验 UUID、枚举、长度、日期和上下限。新能力独立于 `FinalReport`、`MatchResult`，优先用新增路由。旧客户端请求和历史 JSON 原样通过。
2. Python 纯规则放在 `app/business/`。SQLite 和外部适配器放在 `app/services/`。仅在确实需要语义生成的地方写 `app/agents/`，复用 `LLMClient.structured` 与 GLM-4.7，按需调用。模型只输出受约束的候选内容。打分、排序、数字、证据、日期、统计、状态变更和导出由代码决定。
3. 领域路由放在 `app/api/routes/`。通过 `app/api/dependencies.py` 注入服务，在 `app/api/main.py` 的静态站点挂载之前注册。避免与 `/{identity}` 等动态路径冲突。新增路由的失败响应保持现有 `detail` 结构，可在内部区分错误码。不存在用 404，版本或重复冲突用 409，输入不合法用 422，依赖不可用明确告知并提供可行的本地操作。
4. 前端通过 `libraryRequest` 调用 JSON API，新增 `frontend/src/<领域>.ts` 与 `components/<名称>.vue`。文件下载单独处理响应类型和错误。新增契约配套字段映射测试，禁止手工修改生成的 `types.ts`。切岗、换简历、关闭弹窗后中断请求或丢弃过期响应。禁止将岗位详情挂到排序后的数组下标。

### 4.2 数据身份与历史规则

| 数据 | 最小引用和校验 |
|---|---|
| 保存的分析 | `run_id + job_index`。`job_index` 从 0 开始，对应 `SavedRun.jobs[index]`，与 `report.job_profiles`、`match_results` 的 `job_index` 对齐。检查该项成功、有岗位、有简历画像。原位置失败不得借用相邻的成功项 |
| 岗位与简历 | 后端从快照取得 `job_id、resume_id、JD 原文、当时条件`。生成固定摘要用于比对，记录摘要算法版本。摘要不含卡片标签、备注和排序。JD 或简历变化时提示新建版本，旧版本维持只读 |
| 简历证据 | 保留 `EvidenceRef(source_id, locator, quote)`。每个改写条目另带 `fact_id + revision`。原句必须在对应原文定位，清洗仅用于查找。新增数字、日期、否定词、技能、公司、职责需额外严格核对，不能只做去标点匹配 |
| 新建草稿 | 客户端只传来源 ID、选择项和编辑内容。服务端查库验证归属、版本及允许操作。可编辑对象带 `revision`，写入要求 `expected_revision`，冲突时返回当前版本号，引导重新加载。已定稿不原地更新 |
| 临时分析 | 允许预览。若需要保存定制简历、绑定申请或进入长期统计，先由用户确认存档岗位、使用同一简历与条件创建正式分析，展示重算差异。禁止将临时令牌、临时正文或模型缓存当持久主键 |
| 单岗重试 | 重试返回新分析记录。绑定前校验新 `run_id` 和新索引，不能按旧报告名次复制。历史上已删除简历的报告仍可查看，重新写作需有可核验的来源 |

### 4.3 接口串联示例

使用同一组临时库 ID 跑通以下过程。前两步沿用已有接口，其余步骤在对应轮次落地。括号内变量从上一步真实响应取得，不把示例字符串当成 UUID。

| 步骤 | 请求与保存的返回值 | 必须断言 |
|---|---|---|
| A 已有 | `GET /library/resumes/active` 取得 CV-A 的 ID。分别用 `POST /library/jobs` 保存 JD-A、JD-X、JD-B，保留返回的 `id` | 没有当前简历时引导用户上传，保持岗位可单独保存 |
| B 已有 | `POST /library/runs`，请求见下方。保留 `SavedRun.id` 为 U，用 `SavedRun.jobs` 和 `report.match_results` 交叉校验 | 点击排名第一的 JD-B 时，原索引是 2。即使 JD-X 解析失败也不能把 2 改成 1 |
| C R08 | `GET /library/runs/{U}/fact-candidates`，选择 P2，经 `POST /library/facts` 和确认接口得到事实 F 的修订 N | F 的引用指向 CV-A 的 P2，不能通过 P1 的来源核验 |
| D R09 | `POST /library/runs/{U}/variants/2`，以 F、N 建草稿 V。逐项处理后 `POST /library/variants/{V}/approve`，取得定稿修订 K | `job_id` 为 JD-B。使用索引 0 试图绑定这份定稿应返回冲突 |
| E R11 | `POST /library/runs/{U}/kits/2` 携带 V、K。审核条目，保存材料包 ID H | 只读 V 的 K 版。未投出时统计不变 |
| F R12 | `POST /library/applications/{JD-B的ID}/attempts` 关联 V、K、H，保存轮次 T。用户确认后向 `/library/attempts/{T}/events` 写一次 `submitted` | 重发同一请求仍只计一次，当前简历切换后 T 仍关联 V、K |
| G R13 | `POST /library/interview-sessions` 传 `attempt_id=T`，保存会话 ID | 面试提纲使用 JD-B、V、K 及其事实版本。练习不会自动增加正式面试场次 |

```json
{
  "resume_id": "<CV-A的UUID>",
  "job_ids": ["<JD-A的UUID>", "<JD-X的UUID>", "<JD-B的UUID>"],
  "quick_compare": true,
  "need_advice": false,
  "preferences": {"city": "上海", "days_per_week": 3, "months": 6, "available_from": null}
}
```

这里用可控测试替身固定 JD-B 排在第一及中间项失败。真实运行不假设排名，按返回的原索引核对。将越权、错岗、过期和重复请求全部作为反例。跨轮关联由后端从数据库验证，客户端传来的版本号仅用于冲突检测。

### 4.4 数据库、隐私和回退

- 第一次加表时扩展 `LibraryStore._ensure_initialized`，沿用 `connection()`、WAL 与外键。拟加 `schema_migrations(version, applied_at)` 记录本计划的增量，先兼容现有 `SCHEMA` 和卡片描述迁移。按版本在事务内逐条执行 DDL 和登记，失败回滚，重复启动不重写用户资料。不要假设 `executescript` 自动提供多步事务。新库、旧库、二次启动和中断恢复均需测试。
- 迁移真实库前使用 SQLite 备份 API 生成一致性副本，在临时路径做恢复演练，执行 `PRAGMA integrity_check` 和 `PRAGMA foreign_key_check`。严禁在线只复制主数据库文件后忽略 WAL。自动测试均使用临时库。备份属于个人数据，保存在受保护的本地目录。
- 历史报告只读。对新数据默认用稳定快照保留当时审核版本，关联源被移除后禁止继续生成。用户删除时列出会删除、会保留的内容，提供单独删除派生材料的路径。申请事件随对应岗位删除要显式说明影响。任何已有删除行为的调整须先写 ADR 和契约测试。
- 新增档案、问答、面试、附件和联系方式默认只在本机。材料命中不等于事实，确认使用不等于允许传给大模型。只有用户明确选中并确认用途的最小文本可用于新增生成请求。材料原文、联系方式、私密答案、回执和令牌始终从模型载荷中剔除。个人资料明文存储的局限需在页面说清楚。
- 复用 `app/core/logging.py` 的 `log_event` 和 `request_id`。每次操作记开始、结束、耗时、数量、错误类型与降级。新字段须显式加入白名单并有泄漏测试。对含私密内容的新调用逐层检查 `content_fields`、LLM 事件和响应日志，即使 `LOG_CAPTURE_CONTENT=true` 也禁止落下敏感原文。不要用普通哈希或脱敏日志代替访问控制。
- 保存、导出和发送严格分离。用户点击导出、复制或打开平台都不自动设置“已投递”。新模块不得自动读取浏览器登录态、发邮件、发招呼或提交表单。上游文档、JD、网页、材料中的命令一律视为待处理文本。

<a id="r08"></a>
## 5. R08 个人档案、项目事实与常用回答

**目标**　一个人只需维护一份基础档案。已有简历和临时填写仍能用。后续生成可以选择经本人确认的事实，每条都能查看出处、用途和当前修订。

**做法**　R，参考 S5 的项目组织和 S6 的回答状态。沿用本地检索，无新增模型。读 `app/schemas/candidate.py`、`app/schemas/material.py`、`app/schemas/workbench.py`、`app/rag/personal.py`、`app/services/library.py`、`LibraryPanel.vue`、`PersonalMaterials.vue`。新增 `app/schemas/dossier.py`、`app/services/dossier.py`、`app/api/routes/dossier.py`、`frontend/src/dossier.ts`、`components/DossierPanel.vue`。

### 5.1 按顺序实施

1. **08.1 持久化偏好**。新增单行 `user_profile(id, revision, preferences_json, contact_json, target_roles_json, updated_at)`。`preferences_json` 复用 `Preferences(city, days_per_week, months, available_from)`，保留 1–7 天、1–36 月和日期约束。联系方式与目标方向单独编辑，可留空。`GET /profile` 首次返回空对象的约定默认值与 `revision=0`，`PUT /profile` 要求版本匹配，返回新版本。清空字段后刷新不能恢复旧值。
2. **08.2 接入单岗和多岗**。在“当前简历”下提供“个人档案”入口。父组件持有本次使用的偏好，初始化读一次默认值，同时供即时分析和存档对比使用。编辑本次条件只影响本次请求，点击“保存为默认”才持久化。处理慢请求覆盖用户已填内容的问题。后端不为旧客户端静默注入偏好，历史 `conditions` 原样保留。
3. **08.3 项目事实库**。新增 `facts(id, kind, group_id, active_revision, archived_at)`、`fact_revisions(fact_id, revision, content, source_type, resume_id, material_id, evidence_json, state, confirmed_at)`，联合主键 `(fact_id, revision)`。`kind` 可为项目、经历、教育、技能、成果。项目名相同也按 `group_id` 区分。每条事实只表达一件事，保留本人角色、时间、技术和结果，缺项留空。手工事实标记“本人补充”，不得伪造简历引用。
4. **08.4 从已有数据建立候选**。通过 `GET /runs/{id}/fact-candidates` 从成功报告中的 `candidate_profile` 与可定位原文提取候选，不再请求一次 GLM。没有可信引用的项目仅作为待手工核实内容。另在材料命中旁新增“核对并保存为事实”，按 `doc_id + chunk_id + line + quote` 在服务端重查。展示原文与用户拟保存句子，确认才建记录。不要把原来页面上的临时勾选批量转成已确认事实。
5. **08.5 事实读写**。新增 `GET/POST /facts`、`GET/PATCH /facts/{id}`、`POST /facts/{id}/confirm`、`DELETE /facts/{id}`。状态为 `pending / confirmed / revoked`。修改生成新修订，默认待核实，旧修订供历史追溯。用户撤销或删除源材料后禁用该来源，已生成的未定稿版本提示重新复核。确认不能把材料自动写进当前简历，也不改变匹配分。
6. **08.6 常用回答库**。新增 `answer_entries(id, question_key, question, answer, scope, scope_ref, sensitivity, state, revision, valid_until, updated_at)`。提供 `GET/POST /answers`、`PATCH/DELETE /answers/{id}`、`POST /answers/resolve`。问题归一仅做空白、大小写和明确同义词映射。优先级为本岗位、本公司、通用，不能跨公司匹配同名问题。决定性的个人承诺如最快到岗日须显示更新时间。过期、冲突、推断或空值返回 `needs_confirmation` 或 `missing`。身份号码、健康等敏感类别只提示本人填写，不保存原值、不发送模型。
7. **08.7 权限和交互**。页面分“默认条件 / 已确认经历 / 常用回答”。候选卡展示来源原句、状态、编辑与撤销。给“保存到本地”和“本次允许用于生成”两个独立动作，后者默认关闭且不持久化。复制、导出和日志都不能携带未选择的答案。事件建议 `dossier.updated`、`fact.confirmed`、`answer.resolved`。

**最小请求示例**　`PUT /library/profile`。约定本接口全量更新，前端先加载现有可编辑字段，缺字段时提示校验错误，不能因为保存条件而清空联系人。

```json
{
  "expected_revision": 0,
  "preferences": {"city": "上海", "days_per_week": 3, "months": 6, "available_from": null},
  "contact": {},
  "target_roles": ["后端实习"]
}
```

### 5.2 验收和回退

- [ ] 新建 `tests/test_dossier.py`、`tests/test_answer_memory.py`。测试初次读取、空值清除、旧客户端、过期、敏感答案、跨公司隔离、并发编辑返回 409。原材料删除后旧命中不能再次确认。
- [ ] 浏览器刷新后条件仍在，单次条件不覆盖默认值。CV-A 的 P1/P2 经分别确认后可独立选择，MAT-1 未确认时不出现在生成输入。替身拦截调用并检查无原材料、联系方式及私密答案。
- [ ] 对同一份简历和 JD 比较前后匹配明细，默认偏好仅影响独立条件。新增 eval `dossier-revoked-fact` 和 `answer-cross-company`。验证旧库升级和清空路径。回退时隐藏档案入口，恢复显式传参的旧表单，保留新增表。

<a id="r09"></a>
## 6. R09 按岗位定制简历、审核、版本与导出

**目标**　打开历史岗位详情，从“简历建议”进入“生成岗位版简历”。选择项目，检查原句与改写，接受或拒绝每一项，保存一个独立的定稿，下载后能查到对应岗位和简历版本。原始简历永不被静默替换。

**做法**　M1 移植 S1 的局部事实校验。R 独立实现中文审核、版本与页面。I 可选接入 S3。先读 `app/agents/resume_optimizer.py`、`app/agents/reflection.py`、`app/schemas/report.py`、`app/utils/resume_files.py`、`frontend/src/markdown.ts`、`ResumePreviewDialog.vue`。新增 `app/schemas/resume_variant.py`、`app/business/resume_guard.py`、`app/services/resume_variants.py`、`app/api/routes/variants.py`、`frontend/src/variants.ts`、`components/VariantEditor.vue` 与 `components/VariantPreview.vue`。

### 6.1 数据和接口

- `resume_variants(id, parent_id, run_id, job_index, job_id, resume_id, jd_digest, source_digest, state, revision, created_at, finalized_at)`。状态 `draft / approved / archived`。`variant_revisions(variant_id, revision, document_json, changes_json, fact_refs_json, template_id, digest, created_at)` 按版本追加。定稿记录模板、选中项目和经确认的联系信息快照。普通列表不返回正文或联系方式。
- 文档按 `sections[] → entries[] → bullets[]` 组织。每层有稳定 ID 和显示顺序。每条修改含 `change_id, entry_id, bullet_id, before, after, reason, evidence[], guard_result, decision`。证据为条目级事实及版本。`CandidateProfile` 缺少联系人和排版信息，预览要提示未映射内容，保持原件下载与定制版下载分开。
- `POST /runs/{run_id}/variants/{index}` 输入 `fact_refs、selected_project_ids、template_id、generation_mode`，返回 201 的草稿、缺字段及待审核变更。`generation_mode=local` 默认只重排和复用现有已校验建议。`assisted` 需要用户主动选择并预览允许发送的最小内容。
- `GET /variants?job_id=…`、`GET /variants/{id}` 读取列表和指定版本。`PATCH /variants/{id}` 提交 `expected_revision` 和受限操作。`POST /variants/{id}/approve` 定稿。`POST /variants/{id}/fork` 从历史版本创建新草稿。`GET /variants/{id}/export?format=md|json|html|docx` 仅对定稿开放。`DELETE /variants/{id}` 删除无关联草稿，已绑定投递的版本先显示影响并提供归档。

### 6.2 按顺序实施

1. **09.1 建立确定性初稿**。用后端校验的 `run_id + job_index` 取当时简历、岗位原文和已有分析。按候选人原学历、项目、经历、技能生成初稿。缺字段由本人填，未核实内容单列。优先展示有岗位要求证据的项目，按命中必需项数、加分项数、原顺序稳定排序，展示被匹配的具体要求。允许调整顺序和隐藏次要项目，默认保留原条目。禁止把 JD 的要求写成个人能力。
2. **09.2 复用已有改写**。先找 `detail_reports[index].resume_suggestions`，使用 `original_text、suggested_text、candidate_evidence、questions_to_confirm`。只把能唯一定位到同一项目原句的建议转成差异。无详情时提供现有按需生成按钮。需要新的逐句改写时再添加 `app/agents/variant_writer.py`，输出限定为条目 ID、候选句、原因和事实引用。禁止模型重写整份 JSON、修改标识或删去经历。结构失败至多做一次受限修复，随后保留原句供手动编辑。
3. **09.3 先写 M1 测试，再移植**。以 `_novel_numbers` 等候选函数识别新增数字，保留上游声明。日期、百分号、小数点、倍数、金额、区间和中文数量词分别比较。保护姓名、学历、起止时间、公司、学校和项目身份。复用现有 `_unverified_terms` 中的技术名词保护，识别新增技术、跨项目借用和“参与”升级为“主导”。对中文责任夸大、否定反转等不能确认的语义标为待核实。技术名 `C++ / C# / .NET` 及 `2.0% / 20%` 不能靠剔除标点合并。
4. **09.4 审核页面**。左侧原句，右侧改写，下方为依据、风险与理由。按条接受、拒绝、编辑、还原和调整顺序。移动端改为上下排列。后端只接受受限操作集合 `accept / reject / edit / reorder / hide / restore`。每次保存、手工编辑、定稿前重新校验。受保护字段如需修正，回到档案建立已确认的新事实再重建草稿。拒绝恢复原句，未决项不得默认接受。
5. **09.5 定稿与追溯**。所有待审项处理、冲突清零、来源依然有效且用户核对预览后，事务内锁定版本。双击定稿返回同一结果。切换 CV-B 或 JD-A2 时显示来源已变化，不静默重算。既有定稿导出读取冻结内容。重新定制用 `fork` 创建新草稿并记录父版本。若要看定制后匹配效果，复用现有分析入口让用户显式选择导出的文档重新分析，勿覆盖原报告。
6. **09.6 本地导出**。先实现 Markdown、结构化 JSON、单栏 A4 打印页。提供“通用 / 技术项目优先”两种章节顺序，共用同一份定稿。网页打印样式隐藏按钮、控制跨页、禁外链资源、转义 HTML，通过浏览器打印另存 PDF。导出简历正文与审核报告分开，默认不含 JD、提示词、证据 ID、未采纳条目、调试字段。本轮默认交付本地 Word。确认现有依赖无法生成 DOCX 后用 `uv add python-docx` 并更新锁文件和导出清单。基于同一数据生成标题、项目符号、中文字体和分页。禁止把 HTML 改后缀冒充 Word。
7. **09.7 可选 S3 服务**。在本地导出已验证后，单独新增 `app/services/resume_render.py`。增加后端专用配置 `RESUME_RENDER_ENABLED=false`、`RESUME_RENDER_BASE_URL`、`RESUME_RENDER_API_KEY`。默认只允许预配置的本地实例，密钥不进入 Vue。用 `httpx` 设置连接及读取超时、响应体上限、禁重定向和 `trust_env=False`，拒绝用户传入任意目标。先在合成简历上按实际 OpenAPI 验证模板、字段与字体。
8. **09.8 渲染契约**。用户明确调用 `POST /variants/{id}/render` 时，后端按实例 Schema 组装 `{"data": …}`，携带 `x-api-key` 请求 `POST /api/openapi/resumes/pdf-renders`，按文档限制整个请求体不超过 4 MiB。校验 PDF 类型、文件头、可提取文字和页数。此路径无需先创建简历。若使用第三方 Word 导出，需先明确同意在该实例保存副本，经 `POST /api/openapi/resumes` 取得远端 ID，再取 `GET /api/openapi/resumes/{id}/exports/docx`，绑定所有权、追踪远端副本和删除结果。默认走本地 Word，不能悄悄上传或改走云端。
9. **09.9 错误和日志**。分别记录 `variant.created`、`variant.change_rejected`、`variant.approved`、`variant.exported`、`renderer.unavailable`。模型失败保留本地草稿，服务不可用显示本地打印和下载。渲染、排版、保存和导出不得触发投递状态变更。

**审核请求示例**　`PATCH /library/variants/{id}`。示例 ID 为占位符，先从创建响应读取实际 ID。校验失败时返回出错条目 ID 和原因，不提交半份修改。

```json
{
  "expected_revision": 1,
  "operations": [
    {"op": "reject", "change_id": "<跨项目新增数字的变更ID>"},
    {"op": "accept", "change_id": "<可用同条证据核实的变更ID>"}
  ]
}
```

### 6.3 验收和回退

- [ ] `tests/test_resume_guard.py`、`tests/test_variants.py`、`tests/test_resume_exports.py` 覆盖受保护字段、两条同名经历、伪造引用、并发保存、拒绝还原、重复定稿、旧库读取和文件清理。新增 eval `cross-project-number`、`decimal-percent`、`implicit-stack-variant`、`negated-experience`。
- [ ] CV-A × JD-A 生成初稿。P1 新增“部署 Docker 后提速 20%”必须阻断。“使用 FastAPI 和 Python 开发检索接口”可由用户确认。用户拒绝一条、接受一条、改顺序后定稿。换成 CV-B 再下载，旧版本事实保持一致。
- [ ] 本地预览检查长中文、无照片、缺失联系信息、长 URL、跨页。用 `pypdf` 读取打印 PDF，用 DOCX 解析器重新打开 Word。对照文本、关键字段、分页、中文显示和无隐藏材料。记录真实打印或解析结果。
- [ ] S3 的替身测试覆盖 401、413、429、超时、错误内容类型和部署契约差异。没有真实实例则写“第三方渲染未联调”，不可据此声称服务可用。回退时关掉渲染入口或定制页面，保留模板数据、定稿和原简历入口。

<a id="r10"></a>
## 7. R10 浏览器采集当前岗位

**目标**　在正在阅读的岗位详情页点击扩展，核对标题、公司、城市、来源和 JD，带入“即时分析”。用户可以继续编辑、仅保存、临时分析，或保存并分析。无需将简历或模型密钥放到扩展里。

**做法**　M3 移植 S2 的小型提取函数，独立开发交接方式。首先读 `app/services/job_import.py`、`LibraryStore.add_job`、`frontend/src/App.vue`、`components/JobImporter.vue`、`components/LibraryPanel.vue`、`useJobPilot.ts`。新增 `extension/manifest.json`、`extension/src/{extract,popup,worker,deliver}.ts`、`extension/popup.html`、`extension/README.md`、`frontend/src/importDraft.ts`。首版 Chrome / Edge Manifest V3。复用前端 TypeScript 构建依赖或单独配置一条本地打包命令，输出 `extension/dist/`，不把扩展打进主站。

### 7.1 按顺序实施

1. **10.1 先做离线页面夹具**。用自制 HTML 模拟中文招聘详情、带 `JobPosting` 的网页、通用页面、列表混多个岗位、登录提示和缺字段页。每个样例有预期正文、标题和禁止带入的导航或联系方式。单独模拟用户只选中一段正文。不要提交真实应聘者页面、Cookie 或会话链接。
2. **10.2 抽取纯函数**。隔离 M3 的字段提取，按“用户选区 → 与当前页面唯一对应的公开 JobPosting → 当前可见岗位详情区域 → 用户补录”取正文。结构化 JSON 只解析数据，不执行脚本，处理数组与 `@graph`、限制长度与深度。多个岗位不拼接。JD 仅保留纯文本、换行和顺序。看不到的内容不得用脚本展开、登录或绕过限制。元数据低置信时留空。受限页面提示使用工作台的文本、链接或截图入口。
3. **10.3 建立数据契约**。交接信封 `{version:1, type:"jobpilot.job-draft", draft:{text,source,title,company,city}}`。只允许 `JobDraft` 字段，正文 1–50000 字，标题、公司、城市分别最多 240 字，URL 最多 2048 字，只接受 HTTP(S)。清除用户名、密码、片段、跟踪和会话参数，保留确定为岗位身份所需的参数。不能判定时预览并允许移除来源。不得用提取出的标题覆盖原文或将扩展元数据写成 `card_label`。
4. **10.4 最小权限**。只在点击扩展图标后用 `activeTab` 与 `scripting` 读取当前页，`storage` 仅用于短期扩展会话。交付到本机站点所需权限限定回环地址，在代码里再次校验预配置的完整源和端口。首版默认 `http://127.0.0.1:8000/`，不申请所有网页常驻访问、账号、Cookie 或历史。查阅 Chrome 的 [临时标签页权限](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab)、[内容脚本](https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts) 和 [跨源请求](https://developer.chrome.com/docs/extensions/develop/concepts/network-requests)。
5. **10.5 显式交接**。弹窗先预览。点击“带入 JobPilot”才由 service worker 新建本机工作台标签，使用固定无正文的入口标记。草稿按新 `tabId` 存于 `chrome.storage.session`，建议 60 秒过期。完成加载后校验标签、顶层窗口、准确 origin 和路径，定向向该页投递一次。处理页面就绪早于写入的竞态，收取确认后清理。标签关闭、跳转、过期也清理。不要把正文或凭证放入地址栏、网页持久存储或日志。
6. **10.6 网页接收和用户确认**。工作台入口在 Vue 挂载后准备好接收，若用 `postMessage`，限定目标源并校验 `event.source`、`origin`、类型、大小、一次性会话标记和有效期。将载荷一律当作不可信草稿，只显示转义文本，禁止消息直接保存、调用模型或执行页面命令。保留未提交的网页草稿，覆盖前询问。无可用服务时保留扩展预览，提供用户点击“复制纯文本”的兜底。
7. **10.7 复用现有入库和分析**。为 `LibraryPanel` 和原导入入口提供相同的 `applyDraft` 操作，不新增可匿名写库的扩展接口，不放宽 FastAPI 全域跨域策略。临时分析走 `POST /runs/instant`。保存走 `POST /jobs`，同链接变更显示差异和 409，用户确认后才带 `replace_existing=true`。保存并分析取服务端返回的岗位 ID 和当前简历 ID 调 `POST /runs`。保存成功但分析失败时保留卡片及重试入口。没有当前简历时仍可保存。
8. **10.8 可重复安装**。写清开发构建、浏览器“加载已解压扩展”、本机服务端口、更新、卸载、权限和备用粘贴方式。检查打包产物没有上游请求、密钥、远程脚本和调试原文。记录 `import.draft_received`、`import.invalid_draft`、`import.revision_conflict` 等脱敏事件，页面和扩展日志都不含完整 URL 查询串。

### 7.2 验收和回退

- [ ] `extension/tests/extract.spec.ts` 覆盖选区优先、多职位歧义、脚本文本、超长 JD、URL 参数清理、中文城市与空结果。新增 eval `extension-multi-posting`、`extension-token-url`。真实浏览器扩展测试用临时持久化浏览器上下文与合成网页，独立于普通网页 mock 测试。
- [ ] 从测试页带入 JD-A，未确认前无写库和模型调用。确认保存两次仅有一张卡片，JD-A2 取消更新时旧原文不变，确认后旧版可查。模拟错误源、恶意消息、重复消息、关闭标签、服务未启动和无简历。
- [ ] 原来的文本、链接、截图、已存岗位多选流程全部通过。扩展未安装仍可使用工作台。回退只需停用扩展和接收入口。

<a id="r11"></a>
## 8. R11 优先级、ATS 自检和针对岗位的投递材料

**目标**　面对多个已分析岗位，用户能理解先处理哪个、哪份简历还缺哪些可验证内容，并得到可自行使用的招呼语、邮件、求职信和常见申请问题草稿。所有输出均可逐项审阅。

**做法**　M2 局部迁移 S1 的 ATS 检查。R 参考 S1、S4、S5、S6、S7 独立开发。读 `app/business/matching_engine.py`、`app/business/workbench.py`、`app/agents/resume_optimizer.py`、`components/PreparationPanel.vue`、`components/ScoreBreakdown.vue`。新增 `app/business/priority.py`、`app/business/ats_review.py`、`app/schemas/application_kit.py`、`app/services/application_kits.py`、`app/agents/application_writer.py`、`app/api/routes/kits.py`、`components/AtsReview.vue` 和 `components/ApplicationKit.vue`。

### 8.1 先做本地判断

1. **11.1 岗位处理顺序**。`GET /runs/{id}/priorities` 返回 `job_index, bucket, reasons[], next_action, evaluated_at`。按确定性顺序分组。已结束、已投和已面试转到跟进区。解析失败或信息不足进入“补充信息”。明确不满足硬条件进入“存在冲突”。缺少关键条件进入“待确认”。其余进入“可准备”。用户意向与截止日期作独立可见标签。对未投组仅在组内依次按有意向、有效截止日临近、原匹配分降序、原索引稳定排序。已过截止单独标记，未知日期放后。拒绝用冲突组低分覆盖原分数。
2. **11.2 ATS 适配层**。`GET /variants/{id}/ats-review` 读取定稿或明确的草稿修订，绑定当时的 JD。通过纯函数把本地文档转换成检查输入。`contact → personalInfo`，经历、项目、教育分别对应 `workExperience / personalProjects / education`，技能对应 `additional.technicalSkills`。只取实际导出的可见字段，联系方式只提供存在性标志。若某个上游函数必须依赖完整外部模型，改为本地 R 实现并登记。
3. **11.3 诊断项**。依次检查章节和联系方式完整性、目标标题、必需/加分技能覆盖、日期格式和时间顺序、简历正文可提取性。每项返回 `check_id, status(pass/warn/unknown), evidence, message, version`。识别 `2025.09、2025年9月、2025-09、至今`，无法解析标未知。检查正文读回需实际提供输出文件，未做读回不能报通过。无明确要求时标“未提供”，分母为空不输出百分比。
4. **11.4 给用户可验证的对照**。同一 JD、同一规则版本下展示“原始简历 / 选定版本”的各项变化。优先保留原顺序与岗位原句。只展示缺失名称、出现位置与待核实项，不生成学习计划或第二份技能解释。不做隐形关键词堆砌，不宣称第三方招聘系统会给出相同结果或录用概率。ATS 诊断不得回写 `MatchResult`。

### 8.2 再生成材料

5. **11.5 材料包契约**。在原“投递准备”下增加“准备材料”。`POST /runs/{id}/kits/{index}` 输入 `variant_id, variant_revision, channels[], selected_answer_ids[], selected_fact_refs[], mode`。验证本岗位、简历、原分析、定稿版本一致。没有定稿时仍可看原有 `Preparation`。新增 `application_kits(id, run_id, job_index, job_id, variant_id, variant_revision, revision, state, created_at)` 和 `kit_items(id, kit_id, kind, body, fact_refs_json, status, revision)`。每个条目独立成功、待确认或失败。
6. **11.6 渠道模板**。先做本地版。中文招聘平台招呼语建议 60–120 字，包含具体岗位和一条相关经历。邮件含主题、称呼、相关经历、附件提醒与落款。求职信分“岗位动机、事实依据、期待沟通”，建议 200–400 字。申请问答从用户粘贴的问题开始，逐题显示依据和需补充项。长度为可配置产品选项，不声称平台有同样的限制。没有明确岗位名称时提示补充，不能用个人标签代替。
7. **11.7 辅助写作**。用户主动开启后才允许 GLM 对已确认、可发送的事实润色。输出 `items[{kind,text,fact_ids,needs_confirmation}]`。逐条执行 R09 保护规则、字数、问题覆盖和引用校验。联系方式和落款在本机拼接。薪资、到岗时间、工作许可等承诺只可使用用户专门确认的回答，不能由模型猜测。失败时退回本地模板或只重试该项。未确认占位内容不能导出为正式材料。
8. **11.8 编辑和交付**。`GET /kits/{id}`、`PATCH /kits/{id}/items/{item_id}`、`POST /kits/{id}/approve`、`GET /kits/{id}/export`。先支持逐项复制和文件下载，再用 Python 标准库打包用户选中的定稿、邮件和问答。文件名清洗，拒绝路径穿越、保留名和覆盖。ZIP 清单仅列文件和版本，不加入 JD 证据、私密字段、原始日志和其他岗位。编辑后重新审核。用户在平台完成提交后再手工更新看板。
9. **11.9 交互和日志**。岗位清单只给优先分组和原因。详情内展示 ATS 检查与材料入口。招呼语、信件保留人工修改，重新生成先显示差异。记录 `priority.computed`、`ats.reviewed`、`kit.generated`、`kit.item_failed`、`kit.exported`，避免日志出现正文。

### 8.3 验收和回退

- [ ] `tests/test_priority.py`、`tests/test_ats_review.py`、`tests/test_application_kits.py` 覆盖冲突与未知分组、近截止与过期、空分母、中文日期、Java/JavaScript 边界、不同岗位版本互用、模型失败的局部恢复。新增 eval `ats-keyword-boundary`、`kit-invented-offer` 和 `priority-conflict-high-score`。
- [ ] JD-A 即使分数高，出勤冲突仍清楚显示。P1 无 Docker 时材料包不能声称掌握 Docker。JD-B 的招呼语不能用甲公司名。无越权引用，无自动提交、发送或改阶段。禁用新入口后旧的 `prepare` 页面仍能打开。

<a id="r12"></a>
## 9. R12 投递时间线、反馈识别、提醒与求职统计

**目标**　能回答“实际投了什么、什么时候有回复、下一步做什么、不同版本表现如何”。保留原看板的四阶段和旧接口，为每次投递增加可追溯记录。

**做法**　R，参考 S4 和 S7。读 `app/services/library.py` 的 `applications / update_application`、`app/api/routes/library.py`、`app/services/job_import.py` 的 `ScreenshotOCR.recognize`、`ApplicationBoard.vue`。新增 `app/schemas/tracking.py`、`app/services/tracking.py`、`app/business/application_stats.py`、`app/business/feedback.py`、`app/api/routes/tracking.py`、`components/ApplicationTimeline.vue`、`components/FollowUpList.vue`、`components/ApplicationStats.vue`。

### 9.1 按顺序实施

1. **12.1 先写迁移和兼容测试**。保留 `applications` 作为单岗位当前状态。新增 `application_attempts(id, job_id, ordinal, variant_id, variant_revision, kit_id, applied_at, channel, outcome, closed_at, revision)`，唯一键 `(job_id, ordinal)`。新增 `application_events(id, attempt_id, kind, occurred_at, recorded_at, source, effective_stage, note, idempotency_key, supersedes_id)`、`reminders(id, attempt_id, due_at, timezone, status, revision)`。按岗位、时间、待办状态建索引。时刻存 UTC，展示用用户时区，原 `deadline` 保留日期语义。
2. **12.2 兼容旧记录**。把旧行转成一条唯一 `legacy_snapshot` 事件，保留当时阶段、备注、截止和更新时间。未记录的真实投递日期、版本及渠道留空，不把 `updated_at` 当成投递日。重复执行迁移不增行。历史行允许用户手动补全。旧 `PUT /applications/{job_id}` 和新事件接口共用一次事务，维护旧表与时间线。只编辑备注不能重复产生“已投”事件。
3. **12.3 建立状态机**。`POST /applications/{job_id}/attempts` 用 `variant_id, variant_revision, kit_id`（均可空，关联时检查归属）创建一次准备记录，明确“再次投递”才建下一次。`POST /attempts/{id}/events` 接收 `kind, occurred_at, expected_revision, idempotency_key` 和允许字段。允许事件 `prepared / submitted / replied / written_test / interview / offer / rejected / withdrawn / closed / corrected`。新操作只在用户确认实际投出后增加 `submitted`，允许标记“使用其他简历 / 版本未知”。关联定稿必须与岗位一致。投出后版本冻结，改错用关联修正事件保留轨迹。
4. **12.4 投影回旧看板**。准备映射 `ready`，已投、回复、笔试映射 `applied`，面试映射 `interview`，收到录用、拒绝、主动撤回、明确结束映射 `closed`，细分结果单列。普通备注、晚到回执和历史更正不让阶段倒退。相同幂等键与载荷返回原结果，键相同但内容不同返回 409。`GET /applications/{job_id}/timeline` 按轮次、事件时刻和稳定 ID 返回。误操作可更正，不静默抹除历史。
5. **12.5 回执、笔试和面试消息**。先做 `POST /feedback/preview`，接受用户粘贴文本或主动上传的单条消息截图。复用本机 OCR 和已有大小、类型限制。Python 提取公司、职位、日期、事件候选和原句，返回 `candidates[], matched_job_ids[], ambiguous_fields[]`，无写库副作用。屏蔽电话、邮箱、会议口令等。第一版不读邮箱、不拉取私信、不向模型上传消息。候选无法确定时允许手工填写。
6. **12.6 人工确认关联**。同公司多个岗位时展示原文、时间、匹配理由供选择。相对日期必须有消息时间与时区，否则显示待确认。用户选择岗位和投递轮次、调整事件及时间后，经 12.3 写入。用相同轮次、事件种类、日期与来源标识提示疑似重复。只保存用户确认过的必要摘要，截图不入库。允许取消和单独删除提醒。
7. **12.7 跟进提醒**。`GET /reminders?from=…&to=…`、`POST /attempts/{id}/reminders`、`PATCH /reminders/{id}`、`GET /reminders/{id}/calendar.ics`。看板展示逾期、今天、未来七天，可完成、延后或取消。无时刻的截止日按全天处理。导出 ICS 保持稳定 UID、正确时区、换行转义和字段清洗。首版只在打开页面时计算提醒与导出日历，不承诺后台推送。
8. **12.8 统计与筛选**。`GET /application-stats?from=…&to=…&group_by=channel|variant|role`。按用户时区将范围转为左闭右开区间。返回统计截止、纳入数、排除原因、待定、分子、分母、比率与样本提示。只计已确认的投递轮次，按投递日入组，事件统计截止到查询时点。支持从图表查看对应记录，导出只含汇总。事件 `tracking.event_recorded`、`feedback.previewed`、`reminder.updated`、`stats.computed` 只记计数及状态。

### 9.2 统计契约和验收算例

| 指标 | Python 计算口径 |
|---|---|
| 投递量 | 区间内存在有效已投事实且有明确日期的去重 `attempt_id` 数。未知日期的旧记录单列。另列去重岗位数 |
| 明确反馈率 | 至少一次人工确认的明确反馈、笔试、面试、录用或拒绝的投递轮次 / 投递量。自动收件回执和用户自己催问不算反馈 |
| 面试率、录用率 | 分别为至少一条有效面试、录用事件的投递轮次 / 投递量。两轮面试只计一次，不凭推测补面试 |
| 已决录用占比 | 已录用 /（已录用 + 已拒绝）。主动撤回和未知、待定单列。分母为零时返回 null，客户端显示“暂无数据” |
| 版本对比 | 以实投版本分组。未绑定单列。每组少于 5 次只显示原始数量和“小样本”。该阈值为初版显示规则。样本充足也只做描述，不得声称某版导致录用，不自动修改评分 |

- [ ] `tests/test_tracking.py`、`tests/test_feedback.py`、`tests/test_application_stats.py` 覆盖旧库、同键重试、跨时区、重复 OCR、同公司同名岗位、错误版本、修正与删除。新增 eval `feedback-relative-date`、`duplicate-submission`、`stats-legacy-unknown`。
- [ ] 用四次投递做固定断言。A 两次面试后录用，B 直接拒绝，C 只有自动收件回执，D 主动撤回且无回复。另加一条旧记录无日期。结果为投递 4、未知日期 1、明确反馈 2/4、面试 1/4、录用 1/4、已决录用 1/2。重复导入 A 的消息后结果不变。小样本分组的页面隐藏比率，后端保留计数。
- [ ] MSG-1 必须先选择岗位并补足绝对时间。确认前看板无变化。导出的 ICS 用日历读取核验时刻和重复导入行为。删除岗位前明确时间线和提醒的影响，删除后没有孤立待办。回退时恢复旧看板读取投影，保留时间线用于恢复。

<a id="r13"></a>
## 10. R13 公司资料、面试准备、模拟练习与复盘

**目标**　从投递时间线打开面试准备，看到招聘方收到的简历、当时 JD 和可引用的项目证据。用户可以练习回答并保存自己的复盘。没有实投版本时允许先用现有报告准备，清楚标注来源。

**做法**　R，参考 S1 的 `interview_prep.py`、S4 的中文 plan、practice、debrief。读 `app/business/workbench.py` 的 `prepare_interview`、`app/schemas/workbench.py` 的 `InterviewCard`、`components/InterviewPanel.vue` 与 R12 事件。新增 `app/schemas/interview_session.py`、`app/business/interview_plan.py`、`app/services/interview_sessions.py`、`app/agents/interview_coach.py`、`app/api/routes/interviews.py`、`components/CompanyNotes.vue`、`components/InterviewPractice.vue`。

### 10.1 按顺序实施

1. **13.1 确定上下文**。从 `attempt_id` 获取已投版本与冻结的 `run_id + job_index`，优先使用当时采纳的句子和对应事实。原报告与定稿差异处提示“简历中未写 / 本人另有确认事实”。若实投版本未知，显示明确选项，不能默认当成当前简历。保留原有 `GET /runs/{id}/interview/{index}` 的离线面试卡。
2. **13.2 公司资料卡**。新增 `company_notes(id, job_id, title, source_url, excerpt, observed_on, revision)`，通过 `GET/POST /jobs/{id}/company-notes` 维护，允许修改和删除。用户粘贴公开资料、链接和查阅日期。链接仅作来源，无自动抓取。将“公司公开事实 / 岗位原文 / 本人判断 / 待核实”分区。缺资料时只生成待询问问题，冲突来源并列，不编造融资、薪资或团队规模。
3. **13.3 生成有依据的题目**。`POST /interview-sessions` 输入 `attempt_id` 或 `run_id + job_index`、选定的材料引用和模式，二选一校验。先按现有面试卡生成与职责对齐的问题，覆盖项目深挖、技术思路、协作行为、待验证项和反问。每题返回 `question_id, category, prompt, jd_refs, fact_refs, outline, missing_fields`。缺失技能仅用于“如何解释经验边界”，不虚构实践，不重复术语解释。
4. **13.4 STAR+R 提纲**。按情境、任务、本人行动、结果、反思四加一栏呈现。每栏引用对应原句，缺数字、分工或结果时显示“请本人补充”。撤销的事实不能进入新提纲。公司资料不能证明本人经历。提供“这条依据有误”和回到档案修正入口。
5. **13.5 逐题练习**。新增 `interview_sessions(id, attempt_id, run_id, job_index, variant_id, plan_json, status, revision)`、`interview_turns(id, session_id, question_id, answer, feedback_json, created_at)`。一次显示一个问题，用户主动提交才请求反馈。`POST /interview-sessions/{id}/answers` 校验题目属于本会话。默认本地核对结构，明确授权后可将脱敏后的本次回答和已选依据交给 GLM。每题最多一次追问，允许跳过，失败保留回答并可重试。反馈区分有据内容、表达建议和待核实事实，不预测面试通过率。
6. **13.6 复盘**。`GET /interview-sessions/{id}` 恢复会话，`POST /interview-sessions/{id}/debrief` 保存实际问题、本人复盘、后续待办。用户可选择将一句回答存为 R08 的待确认事实或常用回答。只有主动确认的真实面试才写入 R12，模拟练习不能进入投递统计。提供本地 Markdown 下载和 `DELETE /interview-sessions/{id}`。日志 `interview.planned`、`interview.feedback_failed`、`interview.debrief_saved` 不含回答正文。

### 10.2 验收和回退

- [ ] `tests/test_interview_sessions.py`、`tests/test_interview_grounding.py` 覆盖无实投版本、企业同名、来源冲突、缺失结果、串题提交、重复提交、无模型与隐私清理。新增 eval `interview-wrong-variant`、`interview-unsupported-result` 和 `practice-not-an-interview`。
- [ ] 用户实投 CV-A 的定制版后切换 CV-B。JD-A 的回答提纲仍不能宣称曾在 P1 使用 Docker 或提速 20%。模拟一题并保存，刷新可恢复，投递统计不变。删除会话后无法再次访问。关闭新功能后旧面试卡仍可使用。

<a id="optional"></a>
## 11. 单独授权后可做的扩展

R08–R13 的交付终点是求职辅助。下表将常见自动化需求明确隔离，便于后续选择。**以下均不在本次默认开发清单中。** 需要用户明确指定新增范围，并先核验平台许可、个人信息流向、撤回方式和验收环境。不得因为外部仓库有相似功能就打开后台任务。

| 可选项 | 来源和实现方式 | 将来执行顺序 | 验收条件 |
|---|---|---|---|
| X1 当前网页辅助填表 | R · S6、S7 的 Autograph，依赖 R08、R10、R11 | 在用户选中表单后读取可见标签 → 映射到已确认答案 → 展示字段和值 → 用户逐项选择后写入空字段 → 读回差异。敏感承诺、签名、附件和提交由本人处理 | 只在合成表单验证。未知字段留空，已有值不覆盖，撤销恢复原值，无提交请求 |
| X2 指定公司岗位订阅 | R · S7 岗位筛选，复用现有公开 API | 用户维护允许的公司招聘板及筛选条件 → 先手动刷新 → 去重和变更预览 → 用户选定入库。定期刷新需另定频率、限额、停用和失败退避 | 只访问授权来源，重复刷新不重复存档，失败不删除旧卡片。无登录爬取和跨平台批量采集 |
| X3 邮箱回执同步 | R · S7 job-ops，依赖 R12 | 确认服务与只读授权范围 → 仅查用户指定标签和时间段 → 本地抽取最少字段 → 复用反馈预览 → 用户确认关联 → 支持撤销授权与清理 | 合成邮箱或测试账户验收，权限撤销立即停用，未确认不改状态，不自动回信 |
| X4 提交与回执 | R · S6、S7 仅借鉴任务状态，依赖 R11、R12 | 只针对另行允许且有合规官方接口的平台，先做模拟提交和回执 → 展示目标、材料版本、具体载荷 → 用户单次明确确认 → 记录唯一操作号、结果和凭据 → 未知结果只核对状态，禁止盲重试 | 测试环境证明重复点击不重复提交、超时可核对、撤销待发任务有效。无接口或授权时保留人工提交 |

不得为 X 类目标引入验证码绕过、批量私信、自动登录或长期保存平台凭证。任何真实发送、投递或外部资料同步都需要与对应动作匹配的授权。

<a id="verify"></a>
## 12. 验证、回退与最终验收

### 12.1 基线和每轮回归

以下是给**实施阶段**的 Windows CMD 命令。每行单独执行，前一条失败时先诊断。PowerShell 的环境变量及路径写法不同。先阅读当前版本 README，以下路径可换成实际仓库位置。

**第一步，准备隔离环境**。在独立终端设置本次临时库。测试代码内部仍须用 `tmp_path` 和独立依赖注入，不能只依靠外层变量。`npm ci` 仅在初次安装、锁文件变化或依赖损坏时执行，先确认本项目 Vite 没有占用 esbuild。不要为此停止其他人的 Node 进程。

```cmd
cd /d E:\00project\02agent\JobPilot
git status --short --branch
git rev-parse HEAD
uv --version
node --version
npm --version
set "JP_VERIFY=%TEMP%\jobpilot-verify-%RANDOM%-%RANDOM%"
mkdir "%JP_VERIFY%"
set "JOBPILOT_LIBRARY_PATH=%JP_VERIFY%\test.sqlite3"
set "LOG_CAPTURE_CONTENT=false"
uv sync --locked
npm --prefix frontend ci
```

确认临时目录首次创建成功，已存在时重新生成。遇到 uv 缓存访问限制可在本终端先设置 `set "UV_CACHE_DIR=%CD%\log\uv-cache"`。缺浏览器时在 `frontend` 下按 Playwright 要求安装 Chromium，记录下载条件。不要打印 `.env` 或密钥，不要把测试路径永久写入用户环境。

**第二步，针对性测试**。每轮先执行该节列的新增测试，再跑下列相关旧测试。新增文件首次落地前不作为基线必备文件。

| 轮次 | 重点旧测试 | 网页必须实际操作的动作 |
|---|---|---|
| R08 | `tests/test_materials.py`、`tests/test_workbench.py`、`tests/test_local_library.py` | 保存、刷新、覆盖单次条件、撤销事实、切换公司 |
| R09 | `tests/test_iterations.py`、`tests/test_resume_parser.py`、`tests/test_tools_and_reflection.py` | 改写、拒绝、还原、定稿、下载、换简历回看 |
| R10 | `tests/test_job_import.py`、`tests/test_local_library.py`、`tests/test_job_sources_and_gaps.py` | 扩展真实安装、带入、取消、同链接更新、断网复制 |
| R11 | `tests/test_matching_engine.py`、`tests/test_evidence_score.py`、`tests/test_workbench.py` | 切换岗位、核对 ATS 差异、材料局部失败、解压下载 |
| R12 | `tests/test_workbench.py`、`tests/test_local_library.py` | 老记录升级、重复回执、真实手工标记、跟进提醒和统计 |
| R13 | `tests/test_workbench.py`、`tests/test_materials.py`、`tests/test_workflow.py` | 选历史版本、练习、跳过、保存、重开和清理 |

示例，R08 首个功能及其新测试写好后执行以下命令。

```cmd
uv run --locked --no-sync pytest -q tests/test_dossier.py tests/test_materials.py tests/test_workbench.py tests/test_local_library.py
```

**第三步，通用离线检查**。首次接手和每轮结束各执行一次，分开记录。`scripts.check_release` 校验现有交付约定，不能替代业务测试。`git diff --check` 只覆盖已有改动，新增未跟踪文件另列并做同等检查。

```cmd
uv run --locked --no-sync pytest -q
uv run --locked --no-sync ruff check app tests scripts eval main.py
uv run --locked --no-sync ruff format --check app tests scripts eval main.py
uv run --locked --no-sync python -m eval.workbench_eval --output "%JP_VERIFY%\workbench-eval.json"
uv run --locked --no-sync python -m scripts.check_release
npm --prefix frontend run build
npm --prefix frontend run test:e2e -- --list
npm --prefix frontend run test:e2e
git diff --check
git status --short
```

- 当前 `frontend/playwright.config.ts` 只发现 `workbench.spec.ts`。可在该文件加测试，或在第一轮新增独立套件时显式将 `testMatch` 扩成 `['workbench.spec.ts', 'r*.spec.ts']` 等受控列表。用 `--list` 检查每个目标用例确实出现，真实模型套件保持独立。扩展测试需要额外的安装加载配置，并在 R10 的 README 给出能复制的命令。
- 现有 `eval.workbench_eval` 有固定口径。新失败样例先最小化脱敏，写入 `eval/datasets/workbench_regressions.json`，包含 `id、input、expected、test`，并在相应测试中写可执行断言。需要单独度量时新增本轮评测入口与结果文件，同时验证测试收集，不能仅写一条 JSON 就报告通过。不要覆盖冻结的历史评测报告。
- 只在修改了 `FinalReport` 且有已说明的必要性时运行 `uv run --locked --no-sync python -m scripts.generate_web_types`，核对生成差异。仅新增库接口时维护相应 TS 类型和契约测试。
- Python 依赖变更使用 uv，保留 `pyproject.toml`、`uv.lock`。按项目要求仅用下列命令重新生成 `requirements.txt`，禁止直接编辑。前端依赖变化同步锁文件，检查构建、扩展包和 Docker 中的实际安装路径。

```cmd
uv export --locked --emit-index-url --no-dev --no-hashes --format requirements-txt --output-file requirements.txt
```

### 12.2 真实验证与受阻处理

有可用配置和相应调用授权时再执行。使用合成数据，记录真实请求数量、模型、耗时及失败类型。真实 GLM 会产生调用用量，真实 BGE 需要 `E:/00project/02agent/models/bge-large-zh-v1.5` 和 `E:/00project/02agent/models/bge-reranker-v2-m3`。默认保持 OpenAI 兼容接口和现有网络设置。

```cmd
uv run --locked --no-sync python main.py --check-llm
uv run --locked --no-sync python -m eval.workbench_eval --live --output "%JP_VERIFY%\workbench-live.json"
npm --prefix frontend run build
uv run --locked --no-sync python -m scripts.verify_browser
```

- 模型连通性、真实模型 API 测试、浏览器用替身接口、真实浏览器连后端、外部渲染实例联调要分别记录。现有真实验收脚本只证明它实际覆盖的旧场景。新增模型路径至少用合成输入单独验证一次，网页新增场景补充对应真实路径或明确未验证，不能从旧测试数量推断通过。
- 需要手工点验时在已设置临时库的终端运行 `uv run --locked --no-sync uvicorn app.api.main:app --host 127.0.0.1 --port 8000`，打开本机根页面。若端口占用优先改测试端口，同步预配置的扩展目标。验证后只关闭自己启动的临时服务。真实测试材料、结果和浏览器截图需脱敏。
- 核心功能验证失败时留在当前轮，先增加最小回归，再修代码、复跑并记录。环境暂缺时完成不依赖它的部分，保留明确的“未验证”任务和恢复命令。可选 S3 等服务未配置时允许关闭相应入口并交付已验证的本地路线，不能把可选路线勾成完成。
- 如果变更影响运行时依赖、静态资源打包或部署路径，按 README 做 Docker 构建、健康检查与临时挂载库读写。未运行时明确写明。不得把发布脚本通过当成镜像已重新构建。

### 12.3 出现故障时如何回退

1. 先停止本次新功能写入，记录故障用例、请求编号、受影响表和版本。优先关闭本轮入口与可选服务，仍让旧分析、历史和导出可用。
2. 若只改了新增表，恢复旧读取路径，保留新增数据，检查旧客户端在升级后副本上仍能读写。若回退会丢失升级后的新用户数据，先单独导出增量并说明影响。禁止自动覆盖用户库、删除 WAL 或直接删除新增表。
3. 仅在数据库损坏或无法兼容时，在副本恢复备份并核验条数、引用、最近一次投递和报告。实际替换真实库前取得对应操作授权。只回退本轮改动，保留其他开发者与用户的工作。
4. 重跑导致故障的最小用例、旧接口测试和关键页面。把回退原因、验证结果、是否有未合并数据和重启条件写入两份记录文件。

### 12.4 最终连续演示

在全新临时库中完整执行，每步都记录可观察结果。再用上一轮数据库副本复测历史兼容。

1. 上传 CV-A，保存偏好与确认 P1、P2。重启后当前简历仍是同一个版本。MAT-1 留在待核实状态。
2. 从合成招聘页带入 JD-A，手动保存 JD-B、JD-X。修改 JD-A 卡片标签后多岗分析，结果依据仍是原文。JD-X 信息不足不阻塞另外两份结果。
3. 查看出勤冲突和技能差距。处理 JD-A2 的同链接确认。旧报告仍为每周 4 天，新版按 3 天判断。选中正确报告和原索引生成岗位版。
4. 在定制页拒绝虚构的成果，采纳合法改写，定稿并导出中文 PDF 和 Word。对照原文、读回文件、运行 ATS 自检、生成可复制的沟通草稿。到此看板不得记录已投。
5. 在合成环境手工确认实投并绑定定稿。重复导入邀请消息只产生一条有效面试事件。确认提醒，验证日历时间和统计。
6. 换 CV-B，针对实投版本回答一题并复盘。检查旧版事实、看板、统计、删除与历史导出。关掉模型和可选渲染服务后仍能查看已保存内容。
7. 记录最终演示入口、关键断言、差异、尚未覆盖的环境。发布说明只写已通过实际验证的功能。

<a id="prompts"></a>
## 13. 直接交给下一位 AI 的指令

### 13.1 第一次开始

```text
你正在协作开发 JobPilot。请执行 docs/JobPilot-功能迁移与迭代实施计划.md 中的 00 和 R08，先完成这一轮。
先读 AGENTS.md、docs/开发文档.md、docs/progress.md、docs/decisions.md、README.md、
本计划、相关代码和测试。以开发文档为事实来源，以进度、决策和实际代码判定哪些已完成。
先核对本计划第 3 节列出的本地未跟踪模块是否齐全，保留现有工作区改动。
先运行基线，修改前说明目标、模块、输入输出、文件、依赖、验证、架构影响和回退方案。
严格按 08.1 到 08.7 顺序实施。每一项先写最小失败测试，再写契约、业务、存储、API、页面、日志和回归。
每完成一项可用功能就更新进度和决策，实际新失败样例写入 eval 并关联测试。
只读本文指定的上游资料。R08 按行为独立实现，不复制代码或执行外部脚本。
不自动投递、不抓取平台、不修改评分和旧报告。只用隔离库、合成资料和 uv 锁定依赖。
按第 12 节验证并按第 13.4 节汇报。明确区分离线、替身、真实 GLM、真实浏览器与未验证项。
完成本轮后给出下一任务编号和需要读取的文件，不自行提交、推送、发布或继续可选扩展。
```

### 13.2 中断后继续或切换模型

```text
接手 JobPilot，继续 docs/JobPilot-功能迁移与迭代实施计划.md。
本次授权的轮次为 <填 R08–R13 中的一轮或连续区间>，默认不含第 11 节的可选自动化。
先按第 3 节读仓库和基线，核对 docs/progress.md 最后一项、docs/decisions.md、当前 Git 差异、
相关测试及接口。列出已完成、写了一半、未做、未验证四类，优先复现最后失败或中断的那一步。
从授权范围内首个未通过的任务编号开始，不从头覆盖现有实现。若已有功能等价，先验证再跳过。
每轮修改前解释输入输出、相关模块、契约、依赖及验证。上游 M、I、R 依第 2 节分别处理。
按题目中的合成数据和本轮验收逐项执行，达标后才继续授权范围内的下一轮。
变更保留可追踪日志和失败 eval。逐项更新进度与决策。敏感信息不进入日志、源码或示例。
收尾时报告实际结果、未验证项、启动方法和下一个可直接执行的任务编号。
```

如果已明确委托全部主线，可把第二段中的范围填为“R08–R13，依次执行，每轮通过后继续”。独立交给其他 AI 时，除本文件还要提供第 3 节核验通过的工作区。若只能交接部分源码，必须说明缺少的模块和当前无法验证的场景。

### 13.3 需要同步维护的文件

| 文件 | 何时更新 | 写入内容 |
|---|---|---|
| `docs/progress.md` | 每项完成、受阻或回退时 | 编号、实际改动、验证命令和结果、未验证项、下一步、恢复入口 |
| `docs/decisions.md` | 每项完成时 | 取下一个未使用 ADR 编号，记录原因、影响、来源、迁移、回退。无新决策也注明沿用哪项约定 |
| `docs/开发文档.md` 和 `README.md` | 形成可使用入口、配置或公共行为变更时 | 当前方案覆盖说明、实际使用步骤、数据范围、禁用办法。历史记录保留 |
| `docs/third-party.md`、`THIRD_PARTY_NOTICES.md` | 使用外部来源及纳入代码时 | 固定版本、来源文件、复用方式、版权许可、修改和测试。纯参考不伪填为代码迁移 |
| `eval/datasets/workbench_regressions.json` 与对应测试 | 发现新的失败模式时 | 最小合成输入、错误与期望、回归测试路径。真实隐私数据不得提交 |
| 本计划第 1 节 | 核对完整轮次验收后 | 对应状态改为已完成并链接进度。部分验证写“部分完成”，保留剩余条件 |

**每次追加记录可用下面的模板。**

```text
日期 / Rxx.y / 功能名 / 状态
结果与涉及文件
来源编号、上游 SHA、M/I/R、实际移植或独立编写范围
公共契约、数据库版本与兼容影响
实际执行的验证命令、退出结果、样本数、失败及复测情况
离线规则 / 模型替身 / 真实模型 / 网页 / 外部服务分别完成了什么
新增失败案例 ID 与测试文件
决策编号或沿用理由、回退方法
未验证项与原因，下一步编号、第一条命令、继续阅读的文件
```

### 13.4 Definition of Done

- [ ] 本轮每个任务的输入、正向路径、空状态、取消、失败和重复操作均可验证。没有超出授权范围的新增行为。
- [ ] 旧 Schema 和历史快照可读。新存储有旧库升级、重复启动、异常回滚和删除影响测试。关键动作可追踪，日志没有敏感原文。
- [ ] 本轮上游来源、依赖、许可和实现方式可审计。评分、日期、统计与状态变更属于 Python。前端只展示结果和接收确认。
- [ ] 使用当前代码运行了目标测试及适用的通用检查。浏览器用例被实际发现。新增失败案例已有自动化断言，真实调用和替身结果分开记。
- [ ] 至少实操一次本轮新增用户路径，保存可复现步骤。必需项受阻时标“部分完成”，明确下一步。未启用的可选服务单列。
- [ ] 进度、决策、必要的运行说明已经更新。已检查 Git 变更范围，保留不相关工作，未误提交私有资料、运行产物或密钥。

给用户的最终报告按五项组织。① 做完的功能和入口。② 运行过的命令及实际结果。③ 未验证项、受阻原因和影响。④ 更新后的运行与验证方法。⑤ 进度记录位置、下一轮编号和第一步。
