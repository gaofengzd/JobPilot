# JobPilot 工作台三分钟演示

## 启动与准备

在 CMD 中配置 `.env` 后运行 `start.cmd`。若 8000 已占用，先 `set JOBPILOT_PORT=8765`。
打开启动窗口提示的网址，保存一份脱敏简历。在「即时分析」点击「载入岗位示例」填入示例 JD，点击分析会真实调用 GLM。
目录内 demo.webm 和 demo.png 为早期版本记录，当前交互以本脚本和实际页面为准。

## 演示顺序

- 0:00–0:30　保存脱敏简历，在当前简历下导入一份个人项目记录。将两份完整岗位原文分别保存到岗位库。
- 0:30–1:00　勾选两个岗位对比。展示解析和匹配进度，说明单岗失败可以独立重试。
- 1:00–1:40：查看候选画像、岗位卡片和投递清单。展开评分依据，说明覆盖率和项目相关性由 Python 计算，不是录用概率。
- 1:40–2:20　对照硬条件和分项得分，核对技能证据。展开能力差距，查找个人材料，演示手动确认和原文定位。
- 2:20–2:40：切换第二个岗位，按需生成详情；页面修改输入不会污染旧报告的输入快照。
- 2:40–3:00：下载 JSON/Markdown，展示请求编号、日志与 acceptance.json 的离线/真实验证区别。

等待模型的时间可在讲解时覆盖，不能剪辑成虚假的固定低延迟承诺。

## 失败场景

- 空输入：网页拒绝提交；无效/过大文件：服务端返回受控错误。
- 某条 JD 失败：保留其他结果，并展示逐岗位错误。
- 缺少对应材料时保留简历中的差距，未核实的经历不会进入报告。
- 模型网络失败：页面显示安全错误和请求编号；使用编号定位日志，不能将该请求算作成功。

## 复测命令

独立复测无需占用日常开发端口。使用合成文本和示例 PDF，浏览器请求经过前端、SSE、FastAPI 和真实模型。运行前确认已安装 Playwright Chromium。

```cmd
npm --prefix frontend run build
uv run --locked python -m scripts.verify_browser
```

以下为分项命令。

```cmd
uv run --locked python -m eval.workbench_eval
uv run --locked python -m eval.workbench_eval --live --output log/workbench-live.json
uv run --locked python -m scripts.verify_live --api http://127.0.0.1:8765
cd frontend
npm run test:live
```

前两条使用本机代码，第二条会调用真实模型。后两种联调方式需要额外启动真实服务。浏览器默认连接 8765，使用其他地址时设置 JOBPILOT_LIVE_URL。
`npm run test:e2e` 则是 fixture 回归，不是模型验收。
