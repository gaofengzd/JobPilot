# 评测数据集

数据集使用合成或脱敏输入及人工期望，不把模型当前输出直接当标准答案。

Day 9 基础口径固定为 33 条：3 个简历、10 个 JD、10 个匹配、5 个 RAG、5 个异常案例。仓库还保留批量、工作流、引用支持和超过基础数量的回归案例；额外案例不改变 33 条基线定义。

`citation_cases.json` 保存人工 Citation Support 判断；`failure_analyses.json` 保存已观察失败的原因、修复、回归入口和来源。`error_cases.json` 持续追加新失败案例。

`grounding_cases.json` 是简历原文定位规则的确定性边界集，由 `tests/test_resume_parser.py` 逐例执行；它测试的是 Python grounding 规则，不调用模型，也不作为 GLM 抽取准确率结果。

运行器支持 deterministic、local、full 三种模式，结果写入 `eval/reports`。只有 full 会调用 GLM；只有 local/full 会真实加载本地 BGE。报告必须保留模式和限制，不能把不同运行类型合并成同一种验证。


## v1.1 交付回归

`release_cases.json` 记录上传 PDF 被误当文本、详情读取可变输入、隐私日志默认关闭和岗位上限的验收案例，映射至 Python/Playwright 回归。它们不混入历史 33 条基础指标，避免改变历史分母。当前完整评测继续按实际数据集数量计算。

硬条件回归数据见 `hard_condition_cases.json`。通过 `uv run pytest tests/test_workbench.py -k hard_condition_eval` 验证状态及 JD 原文定位，无模型调用。

学历与技能证据补充回归见 `education_cases.json` 和 `matching_quality_cases.json`。通过 `uv run pytest tests/test_education.py tests/test_matching_engine.py` 验证。该回归覆盖学历与在读条件、两侧证据、项目和经历中的技能源，以及明确基础知识与实践要求的区分。数据使用合成样本，仍独立于 Day 9 基础口径。

## 工作台评测

`uv run --locked python -m eval.workbench_eval` 检查 10 条既有匹配案例和 1 条质量补充案例，按匹配集合比较 precision、recall 和覆盖率误差。另用 `ranking_cases.json` 的 4 组合成排序规则对比 1.1 与 1.3。同一组四个岗位依次为提及、无证据、经历、项目，标签为 1、0、3、2。NDCG@3 对同分取平均增益，Spearman 使用平均秩，常量分数组不计入相关系数。这里仅验证规则是否按设计工作，不能证明求职成功率或真实偏好提升。

复用同一格式可增加独立人工排序集。由标注者先读脱敏简历与岗位再各自打 0 至 3 分，分歧复核后记录标注来源，冻结样本再对比。当前没有独立人工排序数据。

`--live --output log/workbench-live.json` 使用独立临时 SQLite 和合成样本。单次首轮与复用耗时包含服务初始化差异，不能作为稳定提速倍数。可传 `--prices 输入单价 输出单价`（人民币/百万 token）。统计仅含有用量记录的成功调用，缺单价或缺用量时不估价。失败请求以命令退出码和各场景 ok 为准。

`workbench_regressions.json` 是问题索引，自动化断言位于同名关联测试中。
