# Third-Party Notices

JobPilot 在合规范围内复用了以下第三方开源组件。各组件按自身许可条款分发，许可全文见所列位置。

## Resume-Matcher

- 仓库：https://github.com/srbhr/Resume-Matcher
- 固定提交：`ebd3a1c2f63b510ed13f705645465081292583c1`
- 许可：Apache License 2.0
- 许可副本：`third_party/Resume-Matcher/LICENSE`
- 复用范围：`apps/backend/app/services/resume_preservation.py` 中 `_novel_numbers`、`_is_date_like_number` 与 `_NUMBER_RE` 的数字/受保护字段判断，移植至 `app/business/resume_guard.py`（含本地中文化扩展）。移植详情见 `docs/third-party.md`。
- 修改说明：本地目标文件已按单条「原句 / 改写」文本对重构，并新增中文数量词、中文日期、责任升级与否定反转检测。
- ATS 诊断另复用 `apps/backend/app/services/ats.py` 的 `compute_date_consistency`、`compute_section_completeness` 和 `text_match.py` 的 `keyword_in_text`，目标 `app/business/ats_review.py`；本地改用 JD 原文、中文边界和别名规则，不引入上游 ATS 权重，不回写 JobPilot 匹配分。

Copyright (c) Resume-Matcher contributors，按 Apache License 2.0 分发。原始版权与归属声明见上述许可副本；本项目对移植代码的修改在上述许可条款下进行。

## JobForgeX

- 仓库：https://github.com/KunalScriptz/jobforgex
- 固定提交：`37316382552518f2d2ff93bcb326c74cd74c0144`
- 许可：MIT License
- 许可副本：`third_party/JobForgeX/LICENSE`
- 复用范围：`extension/content.js` 中 `text`、`pickMeta`、`guessTitle`、`guessCompany`、`guessDescription`、`guessLocation`、`prettify`、`cleanCompany`、`scrape` 的字段提取逻辑，移植至 `extension/src/extract.ts`。移植详情见 `docs/third-party.md`。
- 修改说明：本地目标文件按最小权限与中文场景重构——去掉 DOM 写操作/自动展开/网络请求，新增选区优先、多岗位不拼接、中文城市识别与来源 URL 清理，正文读取跳过脚本与隐藏内容。

Copyright (c) 2026 JobForge contributors，按 MIT License 分发。原始版权声明见上述许可副本；本项目对移植代码的修改在上述许可条款下进行。
