# JobPilot

JobPilot 是面向个人求职的岗位分析工作台：保存一份常用简历、分析新岗位或从岗位库勾选对比，查看有证据的技能匹配、岗位排名、能力差距、JD 优缺点、技能解释与简历建议。

版本 **1.1.0**。技术栈：Vue 3 + TypeScript、FastAPI、LangGraph、Pydantic、GLM-4.7、BGE 与 FAISS。项目事实来源：[开发文档](docs/开发文档.md)，实际验收结果：[进度](docs/progress.md)，设计取舍：[决策](docs/decisions.md)。

## Windows CMD：启动网页

需要 Python 3.11、uv、Node.js 22 或更新的 LTS，以及本地 BGE 权重。项目使用 uv 和 `.venv`，不需要激活环境或配置系统代理。

首次配置：

```cmd
cd /d E:\00project\02agent\JobPilot
if not exist .env copy .env.example .env
```

在 `.env` 中填写 `LLM_API_KEY`，检查以下配置：

```dotenv
LLM_MODEL=glm-4.7
LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4/
LLM_STRUCTURED_METHOD=function_calling
LLM_THINKING_TYPE=disabled
EMBEDDING_MODEL_PATH=E:/00project/02agent/models/bge-large-zh-v1.5
EMBEDDING_DEVICE=cpu
RERANKER_MODEL_PATH=E:/00project/02agent/models/bge-reranker-v2-m3
JOB_WORKERS=3
MAX_JOBS=20
LOG_CAPTURE_CONTENT=false
```

随后运行：

```cmd
start.cmd
```

脚本安装锁定依赖、构建 Vue、运行本机就绪诊断，然后启动 FastAPI。浏览器打开 **http://127.0.0.1:8000/**；终端保持打开，Ctrl+C 停止。健康检查 `/health` 只确认 API 存活，不能代替真实模型检查。

已安装依赖与前端已构建时，可直接运行：

```cmd
uv run --locked python -m scripts.doctor
uv run --locked uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

如果 8000 被占用，先确认已有服务，或将命令端口改为另一个可用端口。不会自动停止其他程序。启动脚本可在 CMD 中先执行 `set JOBPILOT_PORT=8765`，再运行 `start.cmd`。

## 开发方式

前后端分别启动仍受支持。终端一在项目根目录运行：

```cmd
uv sync --locked
uv run --locked uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

终端二：

```cmd
cd frontend
npm ci
npm run dev
```

访问 http://localhost:5173。开发 API 默认 `http://127.0.0.1:8000`，可用 `frontend/.env` 的 `VITE_API_BASE_URL` 覆盖；生产构建默认使用页面同源地址。

## 使用流程

1. 打开「即时分析」，粘贴或上传当前简历。支持不超过 5 MB 的 UTF-8 TXT/Markdown 或带文本层的 PDF。后续自动复用已保存版本，更新时点「替换简历」。新上传文件可在第一行点击「预览简历」查看原件。早期版本只有已保存的文本，重新上传原件后可查看原始文件。
2. 在第二行「分析岗位」的「分析新岗位」区域粘贴 JD、读取公开链接或识别截图。链接和截图的结果会填入同一个编辑区。核对后点「开始分析」，或用该岗位旁的「保存到岗位库」存档。临时 JD 的分析结果不写入历史。
3. 在「分析已有岗位」中选择一个岗位，或在「多岗位对比」中勾选至少两个岗位后提交。已归档岗位也可选择。默认每次最多 20 个，可用 `MAX_JOBS` 配置至 50。
4. 在「我的岗位」搜索或筛选存档卡片。卡片依次显示入库时间、职位描述、意向和岗位原文。「职位描述」用于区分岗位，分析读取「岗位原文」。自动生成的描述最多 20 字，手动编辑不限字数，离开编辑框或按 Ctrl+Enter 保存。
5. 在「对比历史」回看已保存岗位的匹配结果和依据，查看技能解释、简历建议，生成投递准备和面试卡。在「投递看板」维护跟进状态。匹配分是固定规则指标，与录用概率无关。

岗位库报告的「岗位条件与依据」会单列学历核验。技能匹配会查阅简历中的技能、项目和经历。只保存了岗位名称、地址的记录会显示「信息不足」，补录完整 JD 后可重新分析。已保存的旧报告仍显示当时的结果。

链接导入支持 Greenhouse 和 Lever 公开岗位，也可搜索给定公司招聘板。其他来源可粘贴正文或截图。截图支持 PNG、JPEG、WebP，每岗位最多 5 张、每张 5 MB。识别在本机执行，图片不入库。

批量对比中遇到单岗解析或匹配失败，可在历史卡片上单独重试。重试使用原简历版本与原 JD，生成一条独立记录。原简历被删除后，可用当前简历重新发起对比。技能解释不可用时，仍可查看技能匹配与差距。

岗位详情的「能力差距」会用一两句话解释每个缺失技能是什么，解释只在该区块展示。模型无法确认的术语显示「暂未确认该术语的含义」，点击「重试技能解释」可重新请求。

SQLite 默认保存在 `data/private/jobpilot.sqlite3`，可通过 `JOBPILOT_LIBRARY_PATH` 覆盖。容器部署时挂载 `/app/data/private`。删除岗位或简历版本后，旧报告仍保留当时的岗位原文和证据。「即时分析」使用同一份当前简历处理临时 JD 和已保存岗位。

## 工作台更新

- 即时分析与存档对比使用同一份当前简历、岗位原文和个人条件。存档对比默认跳过优缺点抽取，勾选「同时分析存档岗位优缺点」可开启。处理时可以看到进度和初步分数，最终报告为准。
- 详情页展示各维度、技能证据等级及可用信息。1.3 评分按必需技能 35、加分技能 10、项目职责相关性 30、技能实践 15、相关经历 10 计权。逐条职责找最相关项目再取均值，缺少输入的维度不计入分母。信息有限的高分需要人工核实。硬条件独立显示，旧报告保持原始评分。
- 「当前简历」下展开「管理个人项目材料」，粘贴或导入不超过 3 万字的 UTF-8 TXT/Markdown。岗位详情展开「从个人材料核对经历」，选技能查看材料和原文。确认只在当前页面有效。材料明文保存在本机 SQLite，跨简历版本共用，删除简历不会删除个人材料。
- 即时详情快照单进程最多 12 份，15 分钟后或服务重启时需要重新分析。长期回看请先保存岗位，从已保存的岗位发起对比。Markdown 用于阅读，JSON 保留结构化明细，两者可能含个人信息，请妥善保管。
- 运行 `uv run --locked python -m eval.workbench_eval` 生成离线结果。在同一命令后附加 `--live --output log/workbench-live.json` 会使用合成输入调用配置的大模型，产生 API 用量。详见 [评测口径](eval/datasets/README.md) 与 [演示脚本](docs/release/demo-script.md)。

真实网页复测请先执行 `npm --prefix frontend run build`，再运行 `uv run --locked python -m scripts.verify_browser`。该命令需要本地 Chromium 和已配置的 GLM，会产生模型用量。测试使用随机回环端口及临时 SQLite，结束后关闭服务，截图写入 `log/workbench-demo.png`。

## 设计与边界

```mermaid
flowchart TD
  UI[Vue 页面] --> API[FastAPI 文本 / 文件入口]
  API --> Graph[LangGraph 显式工作流]
  Graph --> Parse[GLM 结构化抽取 + Python 原文校验]
  Parse --> Match[Python 技能集合 / 评分 / 批量统计]
  Match --> Gap[逐岗位 Gap 与 JD 证据]
  Gap --> Explain[GLM 按需解释缺失技能]
  Gap --> Personal[本地个人材料检索与人工核对]
  Gap --> Advice[已有事实简历建议]
  Advice --> Reflection[Python Reflection / 有界修复]
  Reflection --> Report[FinalReport / success · partial · failed]
```

- LLM 负责语义抽取与受控工具请求；计算、评分、统计和事实检查由 Python 完成。
- Grounding 对两边执行统一查找清洗，忽略空白、标点和不可见字符，原始内容保持；最多三条物理连续行，不放行语义改写。
- 技能匹配保留术语边界与显式别名，不能将 JavaScript 当作 Java。
- 工作台仅在「能力差距」按需展示 GLM 技能解释。旧 `/agent` 的学习检索独立保留。个人材料只用于本地核对，原文不会作为简历事实或输入自动交给大模型。
- Embedding 使用本地 `bge-large-zh-v1.5`。个人材料查找用 FAISS 召回、本地 `bge-reranker-v2-m3` 重排。重排不可用时保留向量顺序。
- 岗位优缺点只基于 JD，来源链接导入仅访问 Greenhouse/Lever 公开招聘接口。项目面向个人使用，支持手动记录投递状态。

## API

交互文档：http://127.0.0.1:8000/docs

| 接口 | 行为 |
| --- | --- |
| `GET /health` | 无模型依赖的存活检查 |
| `POST /resume/parse` | 上传文件，返回带证据 CandidateProfile |
| `POST /jobs/analyze` | 单 JD 结构化抽取 |
| `POST /jobs/batch` | 已有画像与多个 JD 的匹配和统计 |
| `POST /agent/run` | JSON 文本完整工作流 |
| `POST /agent/run-file` | multipart 文件完整工作流 |

文件工作流字段：`file` 为文件，`payload` 为 JSON 字符串，内容为 `raw_jobs`、可选 `job_sources`、`selected_job_index` 和 `need_advice`。返回与文本工作流相同的 `FinalReport`。

## 日志与错误排查

日志打印到终端，并轮转保存于 `log/jobpilot.log`（每文件 5 MB，保留 3 个备份）。时间包含本地时区偏移。API、Graph、模型及检索日志共享请求编号；页面错误中的编号与响应头 `X-Request-ID` 可用于定位。

默认记录事件、字段路径、耗时、模型地址、用量与内容散列，不记录完整简历或密钥。需要查看最多 2000 字符原文预览时，在启动后端的 CMD 设置 `set LOG_CAPTURE_CONTENT=true`；排障后关闭并清理包含个人信息的日志。

真实连通性检查：

```cmd
uv run --locked python main.py --check-llm
```

返回 `jobpilot-ok` 才代表该次真实请求成功。模型客户端使用明确端点与 `trust_env=False`，避免残留代理改写模型流量。若失败，请按请求编号查日志，不通过关闭事实校验绕过错误。

## 验证与评测

离线测试使用注入服务，不调用真实模型：

```cmd
uv run --locked pytest -q
uv run --locked ruff check app tests scripts eval main.py
uv run --locked ruff format --check app tests scripts eval main.py
uv run --locked python -m scripts.generate_web_types
uv run --locked python -m scripts.check_release
cd frontend
npm run build
npx playwright install chromium
npm run test:e2e
```

Windows 临时目录权限异常时，在 PowerShell 指定独立目录：

```powershell
$verifyTemp = Join-Path $env:TEMP ('jobpilot-' + [guid]::NewGuid().ToString('N'))
uv run --locked pytest -q -p no:cacheprovider --basetemp $verifyTemp
```

浏览器回归使用明确的 API fixture，验证交互而非模型质量。真实验收（服务启动后）会产生 API 用量：

```cmd
uv run --locked python -m scripts.verify_live --api http://127.0.0.1:8000
uv run --locked python -m eval.run_eval --mode full --output-prefix eval/reports/v1.1-full
```

真实 API 验收结果写入 `eval/reports/v1.1-live/`。正式历史报告 `eval/reports/day9-v0.6.*` 保持冻结，不用新结果覆盖。当前验收结果见 `docs/release/acceptance.json` 与 progress.md；历史小样本准确率不代表跨行业可靠性。

## Docker 单地址运行

```cmd
docker build -t jobpilot:1.1 .
docker run --rm --env-file .env -e EMBEDDING_MODEL_PATH=/models/bge-large-zh-v1.5 --mount type=bind,source=E:\00project\02agent\models,target=/models,readonly -p 127.0.0.1:8000:8000 jobpilot:1.1
```

浏览器仍访问 http://127.0.0.1:8000。模型权重和密钥不进入镜像；可额外挂载 `/app/log` 保存日志。本项目面向个人本机使用，没有公网认证与限流。


## 岗位工作台验收（2026-12-02）

- Python 测试 306 项通过，含实际本机 OCR。Playwright 5 项通过，浏览器场景使用 API 测试替身。真实 GLM/BGE/FAISS 使用脱敏样例跑通岗位库对比与详情复用。详细分轮结果见进度文档。
- 当前工作台版未重跑 Docker 运行验收。

## v1.1 历史验收结果（2026-11-27）

- 锁定环境离线 pytest：297 passed；Ruff/格式检查、Vue 类型检查和生产构建通过。
- 浏览器 API-fixture 回归：4 passed；真实 GLM/BGE 网页验收：2 passed，覆盖多岗位详情、下载和 PDF 上传。
- 五场景真实 API：5/5 success。完整 full：35 条基础案例，执行失败 0；简历精确 3/3、JD 精确 11/12、required/preferred F1 约 0.971/0.977；匹配 10/10、RAG Hit@1/4 均 5/5、Tool 2/2、Workflow 1/1。
- JD 的一条差异、首轮 provider 失败和重跑结果均已保留；这些小样本结果不代表所有职业或请求都成功。
- Docker 构建、健康检查、网页与一次真实完整分析通过（首次冷加载验收约 140 秒）。验收清单见 `docs/release/acceptance.json`；GitHub CI 已配置，尚未推送执行。

## 开发与求职材料

- [架构与目录](docs/architecture/overview.md)
- [演示脚本](docs/release/demo-script.md)
- [简历项目描述](docs/release/project-description.md)
- [面试问答](docs/release/interview-qa.md)

使用 uv 修改依赖并提交 `pyproject.toml`、`uv.lock`；`requirements.txt` 只能使用以下命令生成：

```cmd
uv export --locked --emit-index-url --no-dev --no-hashes --format requirements-txt --output-file requirements.txt
```

支持本机岗位持久化、岗位截图 OCR 和 Greenhouse/Lever 指定公开来源。该入口只提取岗位信息，不访问平台账号或自动投递。未来只在实际使用与评测证明需要后考虑这些能力。
