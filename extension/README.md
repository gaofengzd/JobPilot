# JobPilot 岗位采集扩展（Chrome / Edge · Manifest V3）

在正在阅读的岗位详情页点击扩展图标，核对标题、公司、城市、来源与 JD 后，一键「带入 JobPilot」本机工作台。扩展不携带简历、模型密钥或任何远程脚本；交接走本机回环地址，草稿经 60 秒会话一次性投递。

## 目录

- `manifest.json` — MV3 清单（最小权限）
- `popup.html` + `src/popup.ts` — 弹窗：提取、预览、带入 / 复制纯文本
- `src/worker.ts` — service worker：新建工作台标签、暂存草稿、投递一次并清理
- `src/extract.ts` — 字段提取（迁移自 JobForgeX，MIT；见 `../docs/third-party.md` R10/M3）
- `src/deliver.ts` — 交接信封与回环地址校验
- `tests/` — 离线页面夹具与提取单测（vitest + jsdom）

## 开发构建

```bash
cd extension
npm install
npm run build      # 输出 dist/
npm test           # 运行提取单测
npm run typecheck  # 类型检查
```

构建产物 `dist/` 仅含 `manifest.json`、`popup.html`、`popup.js`、`worker.js`、`extract-injected.js`，不包含任何上游请求、密钥、远程脚本或调试原文。

## 适配站点

扩展为下列招聘站的岗位**详情页**提供了字段选择器：

- 海外：LinkedIn、Indeed、Glassdoor、Greenhouse、Lever、JobStreet、Seek、Workable、Ashby、Naukri
- 国内：BOSS 直聘（`zhipin.com`）——详情页 `/job_detail/<id>.html`，以及搜索页 `/web/geek/jobs` 右侧详情面板 `.job-detail-box`

> BOSS 直聘注意：请**先打开具体岗位再点扩展图标**——独立详情页，或在搜索页点列表项让右侧详情面板渲染出来。停留在搜索列表页（未点开岗位）时没有正文可提取；完整 JD 可能需要登录后可见。选择器基于公开 DOM 结构，平台前端更新后可能失效，届时可用下方的「粘贴文本 / 截图识别」兜底。

## 加载已解压扩展

1. 启动本机工作台：后端服务默认 `http://127.0.0.1:8000/`（开发态前端为 Vite `http://127.0.0.1:5173/`，可在弹窗底部填写实际地址并「保存地址」）。
2. Chrome / Edge 打开 `chrome://extensions`（或 `edge://extensions`），开启「开发者模式」。
3. 点「加载已解压的扩展程序」，选择本目录下的 `dist/` 文件夹。
4. 打开一个岗位详情页，点击扩展图标，核对预览后点「带入 JobPilot」。

## 权限说明（最小权限）

| 权限 | 用途 |
|---|---|
| `activeTab` | 仅在点击图标后读取当前标签页 |
| `scripting` | 注入提取脚本与一次性投递 |
| `storage` | 保存工作台地址（local）与 60 秒短期草稿（session） |
| `tabs` | 新建并跟踪工作台标签 |
| `host_permissions`（仅回环） | `http://127.0.0.1/*`、`http://localhost/*`，用于向本机工作台投递 |

扩展不申请所有网页的常驻访问、账号、Cookie 或浏览历史。代码在 `deliver.ts` 再次校验投递目标必须为回环地址。

## 更新 / 卸载

- 更新：改代码后重新 `npm run build`，在扩展管理页点「重新加载」。
- 卸载：扩展管理页点「移除」。回退只需停用扩展；工作台的「粘贴文本 / 链接搜索 / 截图识别」与已存岗位多选流程不受影响。

## 兜底方式

若扩展不可用或页面受限（登录墙、缺字段、多个岗位），请直接在工作台使用：

- 「粘贴文本」：复制岗位正文后粘贴；
- 「链接／搜索」：Greenhouse / Lever 岗位链接，或招聘板内搜索；
- 「截图识别」：上传岗位截图。

## 日志与隐私

- 扩展与工作台日志均不记录正文或完整 URL 查询串；来源 URL 在提取时即清理跟踪与会话参数。
- 工作台收到草稿后仅作转义预览，需用户确认后才填入编辑器；保存走既有 `POST /jobs`（同链接冲突返回 409，用户确认后带 `replace_existing=true`），即时分析走 `POST /runs/instant`。
