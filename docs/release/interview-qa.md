# JobPilot Interview Questions

## Why is matching calculated in Python?

Coverage, partitions, scores, denominators, and evidence constraints must be
repeatable and testable. The model is used for extraction and bounded tool
selection, not as an authority for numeric business rules.

## Why use LangGraph?

The workflow has explicit state, conditional advice routing, bounded repair,
and a final validation boundary. LangGraph makes those transitions inspectable
without turning every module into an independent agent.

## Why is the RAG knowledge base limited?

It supplies curated learning references for verified gaps. It does not need to
cover every profession because it is not the source of job facts or candidate
skills. An empty or unsupported retrieval result remains an explicit warning.

## Why FastAPI and Vue 3?

FastAPI provides typed contracts and OpenAPI for the service boundary. Vue 3
and TypeScript provide the browser interface while keeping matching, scoring,
and workflow rules in the API. The retired Streamlit prototype is no longer
part of the maintained runtime.

## What are the main failure boundaries?

Unsupported facts, invalid evidence, model/configuration failures, upload
limits, and retrieval failures are surfaced as controlled errors or partial
reports. The system does not silently fill missing facts or substitute a
different job when the selected job fails.


## v1.1 收尾中可复现的工程问题

1. **为什么 PDF 不能用 File.text()？** PDF 是二进制文档，直接读字符串会将容器结构当作简历内容。现在服务端解析内存字节，传递带页码/行号的 ResumeDocument；不先重复做一次 LLM 解析。
2. **为什么固定输入快照？** 展示旧报告时表单可继续编辑；详情若读当前表单就会把简历 B 与报告 A 的 JD 混用。提交时复制字符串和岗位行，文件对象作为不可变 Blob 保留；请求代次防止旧响应写入新报告。
3. **为什么某些 JSON 校验错误不是模型失败？** 严格整数 key 在 Python dict 与 JSON 模式有区别：JSON 对象 key 必须是字符串。网络响应应使用 model_validate_json，不能先 json.loads 再按 Python 严格模式验证。
4. **离线测试与真实模型测试有什么区别？** Playwright fixture 验证网页行为，注入服务验证业务边界，真实 API/浏览器验证 SDK 配置与模型/Embedding 联通；小样本评测仍不代表跨行业准确率。
5. **为什么 Linux 使用 CPU Torch 源？** 默认部署在 CPU 上运行 BGE，CUDA 依赖不会提升推理却大幅增大安装体积。用 uv 的显式 per-package source 锁定 Linux CPU 版本，导出 requirements 时保留 index。
6. **为何不用 RAG 覆盖所有职业？** RAG 提供受控资料覆盖范围内的学习来源；技能差距来自简历/JD 匹配。未覆盖场景保留 Gap 并提示资料不足，系统无需声称拥有全行业知识库。
