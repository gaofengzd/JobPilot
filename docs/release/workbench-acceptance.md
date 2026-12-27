# JobPilot 工作台七轮验收记录

本记录对应当前工作区，包版本保留 1.1.0。七轮编号用于定位变更。旧版 acceptance.json、demo.webm 和 demo.png 未作为这次验收依据。

| 轮次 | 解决的问题 | 实现入口 | 回归依据 |
| --- | --- | --- | --- |
| 1 · ADR-076 | 即时条件缺失、单岗失败扩散、跨经历数字 | app/graph/nodes.py、app/agents/resume_optimizer.py | tests/test_iterations.py、tests/test_workflow.py |
| 2 · ADR-077 | 重复解析、历史详情重复存储 | app/services/analysis.py、memo.py、library.py | tests/test_iterations.py、tests/test_local_library.py |
| 3 · ADR-078 | 单条职责拉高相关性、实践与提及无法区分 | app/business/matching_engine.py | tests/test_evidence_score.py、eval/datasets/ranking_cases.json |
| 4 · ADR-079 | 批量等待无进度、即时详情重算 | app/api/stream.py、app/graph/nodes.py、frontend/src/progress.ts | tests/test_stream.py |
| 5 · ADR-080 | 简历中缺少技能但其他材料可能有证据 | app/rag/personal.py、PersonalMaterials.vue | tests/test_materials.py |
| 6 · ADR-081 | 排序、耗时、用量缺少可复核基准 | eval/workbench_eval.py | tests/test_workbench_eval.py、docs/progress.md 第六轮 |
| 7 · ADR-082 | 分数难理解、返回列表丢位置、报告不便阅读 | ScoreBreakdown.vue、frontend/src/markdown.ts | frontend/e2e/workbench.spec.ts、live.spec.ts |

## 验收结论

- 386 项 Python 离线测试通过，1 条 Starlette 弃用提醒。静态发布检查、Ruff 和前端生产构建通过。
- 12 项 Chromium 模拟接口回归通过，其中包含 SSE 进度响应、材料核对与导出隔离。Windows 沙箱下测试 Vite 收尾滞留，核对进程后手动关闭了测试实例，命令返回 0。
- 真实网页 2 项通过。临时库保存合成简历或样例 PDF，测试夹具只指定浏览器选用的简历。真实模型完成分析，验证切换详情、技能解释请求、报告下载与页码定位。截图在本机 log/workbench-demo.png。
- 真实服务场景 5 项通过。相同岗位按同一顺序重复对比，分数为 89.58 与 17.38，成功模型调用由 4 次降至 0。首次含模型加载和校验重试。材料检索实际加载本地向量与重排模型。原始统计在本机 log/workbench-live.json。
- 既有技能集合期望 11/11 相符。4 组合成排序只验证证据等级和规则顺序，没有独立人工偏好标注。不能据此推算真实人群中的精度、成本或时延。

## 从项目根目录复测

先按 README 配置模型、uv 环境和前端依赖。最后两条命令会调用真实模型并消耗额度。默认离线检查不需要提交个人数据。

```cmd
uv run --locked pytest -q -p no:cacheprovider
uv run --locked ruff check app tests scripts eval main.py
uv run --locked ruff format --check app tests scripts eval main.py
uv run --locked python -m scripts.check_release
uv run --locked python -m eval.workbench_eval
npm --prefix frontend run build
npm --prefix frontend run test:e2e -- --reporter=list
uv run --locked python -m eval.workbench_eval --live --output log/workbench-live.json
uv run --locked python -m scripts.verify_browser
```
