# 第三方来源账本

按 [实施计划](JobPilot-功能迁移与迭代实施计划.md) 第 2 节要求，逐条记录「移植代码 / 接口调用 / 仅参考」及许可、改动与对照测试。纯参考关系不得登记为引入第三方代码。

## 账本条目

### R09-M1 · Resume-Matcher 事实保护（移植代码）

| 字段 | 内容 |
|---|---|
| 任务 | R09 简历定制的事实保护（09.3） |
| 仓库 | srbhr/Resume-Matcher |
| 固定提交 | `ebd3a1c2f63b510ed13f705645465081292583c1` |
| 原始文件 | `apps/backend/app/services/resume_preservation.py` |
| 原始函数 | `_novel_numbers`、`_is_date_like_number`、`_NUMBER_RE` |
| 许可 | [Apache-2.0](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/LICENSE)，副本见 `third_party/Resume-Matcher/LICENSE` |
| 本地目标 | `app/business/resume_guard.py` |
| 依赖 | 标准库 `re`/`collections.Counter`/`decimal`；本地 `app.agents.resume_optimizer._unverified_terms`、`app.utils.resume_files.normalize_text` |
| 改动 | 只移植可独立测试的「数字/受保护字段」判断；不移植上游 `finalize_ai_resume`、`validate_confirmed_resume`、`_merge_description_rows` 等依赖其自身数据模型的整段逻辑。入口由「整份简历 entry 字典」改为单条「原句 / 改写」文本对。 |
| 改动理由 | 上游函数依赖其自身的 Reactive-Resume 风格 entry 数据模型与容错策略，按计划禁止带入；本地简历为文本/结构，仅需按条目级文本做数字与术语保护。 |
| 对照测试 | `tests/test_resume_guard.py`：一例上游兼容行为（英文 `20ms` 数字保持不变/新增拦截）、一例中文样本（三百/五百、百分之二十）、一例有意不同的边界（`2.0%` 与 `20%` 不得合并、`C++`/`C#` 保留分隔符、中文日期不当作指标数字）。 |
| 复核 | 待复核 |

**本地扩展（非上游代码）**：`_cn_to_int`、`_cn_numeric_claims`（中文数量词）、中文日期标记（`年月日`/`至今`）、责任升级（`参与→主导`）与否定反转检测，均为本仓库独立编写，不属移植范围。R16 另将术语判断下沉为 business 纯函数，并补充中文紧邻数字、NFKC、全半角及万/亿量纲处理；这些本地差异未重新核验上游实现，M1 复核状态继续保持“待复核”。

**其他上游入口（仅阅读，未移植）**：`finalize_ai_resume`、`validate_confirmed_resume`、`_protected_field_changed` 依赖上游 entry 字典结构，仅作为阅读入口；本地受保护字段（姓名、学历、起止时间、公司、学校、项目身份）改由 `resume_variants` 服务在文档结构层面冻结（定稿只允许编辑条目内 bullet，不开放身份字段编辑）。

### R10-M3 · JobForgeX 岗位字段提取（移植代码）

| 字段 | 内容 |
|---|---|
| 任务 | R10 浏览器采集当前岗位（10.2） |
| 仓库 | KunalScriptz/jobforgex |
| 固定提交 | `37316382552518f2d2ff93bcb326c74cd74c0144` |
| 原始文件 | `extension/content.js` |
| 原始函数 | `text`、`pickMeta`、`guessTitle`、`guessCompany`、`guessDescription`、`guessLocation`、`prettify`、`cleanCompany`、`scrape` |
| 许可 | [MIT](https://github.com/KunalScriptz/jobforgex/blob/37316382552518f2d2ff93bcb326c74cd74c0144/LICENSE)，副本见 `third_party/JobForgeX/LICENSE` |
| 本地目标 | `extension/src/extract.ts` |
| 依赖 | 无第三方运行时依赖；仅标准 `URL`/`JSON.parse` |
| 改动 | 拆掉 DOM 写操作、自动展开（"Show more" 点击）、悬浮窗与网络请求；文本读取改为本地 `visibleText`（跳过 script/style/hidden，避免脚本文本进入正文）；增加「用户选区优先」与「多岗位不拼接」两层判断；增加中文城市识别与中文工作模式后缀清洗；结构化数据只做 JSON 解析（限制递归深度与字符串长度）；增加来源 URL 清理；去除把整页 body 当作正文的兜底。 |
| 改动理由 | 上游 `content.js` 面向英文招聘站点且会点击"Show more"展开、把整页 body 当兜底，均超出最小权限范围；本地按计划要求只读当前可见 DOM 与用户选区，并补中文页面样本。 |
| 对照测试 | `extension/tests/extract.spec.ts`：一例上游兼容行为（英文站点选择器/JSON-LD 提取）、一例中文样本（`zh-job-detail.html` 标题/公司/城市/正文）、多例有意不同的边界（多岗位不拼接、脚本文本不进正文、URL 参数清理、超长 JD 截断、登录墙/缺字段留空）。 |

**本地扩展（非上游代码）**：`extension/src/{popup,worker,deliver,extract-injected}.ts`、`extension/manifest.json`、交接信封与 60 秒会话投递、`frontend/src/importDraft.ts` 的接收与校验，均为本仓库独立编写，不属移植范围。

### R11-M2 · Resume-Matcher ATS 诊断（移植代码）

| 字段 | 内容 |
|---|---|
| 任务 | R11 优先级、ATS 自检与投递材料（11.2–11.3） |
| 仓库 | srbhr/Resume-Matcher |
| 固定提交 | `ebd3a1c2f63b510ed13f705645465081292583c1` |
| 原始文件 | `apps/backend/app/services/ats.py`、`apps/backend/app/services/text_match.py` |
| 原始函数 | `compute_date_consistency`、`compute_section_completeness`、`_DATE_PATTERN`、`keyword_in_text` |
| 许可 | [Apache-2.0](https://github.com/srbhr/Resume-Matcher/blob/ebd3a1c2f63b510ed13f705645465081292583c1/LICENSE)，副本见 `third_party/Resume-Matcher/LICENSE` |
| 本地目标 | `app/business/ats_review.py` |
| 依赖 | 标准库 `re`；本地 `app.business.matching_engine.match_key/skill_pattern` |
| 改动 | 移植「日期格式一致性」与「章节完整性」的判断口径；`keyword_in_text` 保留 CJK 子串 + 拉丁术语边界语义；标题匹配与技能覆盖按计划改为本地 JD 原文、中文边界与别名规则（复用 `match_key`/`skill_pattern`），不引入上游 `compute_ats_score` 的权重与整份字典输入。 |
| 改动理由 | 上游 `compute_ats_score` 有自己的输入字典与权重，且会写回匹配分，按计划禁止覆盖本地 `MatchResult`；本地简历为 `ResumeDocument`，经纯函数转换为检查输入。 |
| 对照测试 | `tests/test_ats_review.py`：一例上游兼容行为（`python` 不匹配 `pythonic` 的拉丁边界）、一例中文样本（`机器学习` 子串命中）、多例有意不同的边界（中文日期 `2025年9月`/`2025.09`/`至今`、Java/JavaScript 边界、空分母不输出百分比）。 |

**本地扩展（非上游代码）**：时间顺序检查、Markdown 导出读回（可提取性）、`_in_posting_order` 的中文适配、`compute_checks`/`compare` 的对照视图，均为本仓库独立编写。

## 约定

- 实际纳入代码时，适用许可置于 `third_party/<项目>/LICENSE`，并更新 `THIRD_PARTY_NOTICES.md`。
- 移植的纯函数需同时保留：一例上游兼容行为、一例中文样本、一例有意不同的结果或边界，并记录差别与原因。
- 出现多层依赖、语言不符或授权不清时放弃复制，改按行为规格重写，并在此登记改为 R 的原因。
