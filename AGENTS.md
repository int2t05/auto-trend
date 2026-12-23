# AGENTS.md — auto-trend

每日 GitHub Trending LLM 分析与静态日报站（Python 3.12 + Jekyll / GitHub Pages + GitHub Actions）。

## 默认分支与关键目录

- **默认分支**：`master`（临时 PR 分支统一以 `master` 为目标分支，严禁直推 `master`）。
- `scripts/` — 核心管线（`main.py`、`config.py`、`history.py`、`fetcher.py`、`analyzer.py`、`renderer.py`、`rss.py`、`index_data.py`、`verify_report.py`）
- `prompts/` — LLM 分析提示词（`analysis.md`）
- `tests/` — `pytest` 单元测试（离线，无需真实 LLM API Key）
- `e2e/` — Playwright 端到端测试（仅按需本地执行，CI 不跑 Playwright / 浏览器截图）
- `docs/` — GitHub Pages（Jekyll）站点、生成日报 `docs/daily/` 与订阅源 `docs/feed.xml`
- `.github/workflows/` — 每日生成（`daily.yml`）、LLM 探活（`llm-check.yml`）、PR CI（`ci.yml`）与热点审计（`deep-module-audit.yml`）

## 核心保留约束

- **`docs/feed.xml` 下游消费契约**：`docs/feed.xml` 被 `rss-reader` 与 `rss-feed` 消费；修改 `scripts/rss.py`、`docs/feed.xml` 路径或 RSS 2.0 XML 字段（`<title>` / `<link>` / `<guid>` / `<pubDate>` / `<description>`）时必须保持兼容。
- **CI 边界**：`.github/workflows/ci.yml` 仅运行 `LLM_API_KEY=sk-test pytest tests/ -v`，不运行 Playwright 或浏览器截图。
- **安全边界**：严禁读取、打印或提交任何密钥、`.env`、`cookies`；`LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL` 等仅通过环境变量或 GitHub Secrets 注入。

## 角色分工与协作流程

- **主代理（协调与决策）**：负责任务拆解、派单、汇总验证证据、PR 合并与清理。
- **开发代理**：`Codex CLI` 优先（固定使用 `-s workspace-write`，禁用已废弃的 `--full-auto`）；负责实现、根因修复与单测。
- **审查与验证代理**：独立子代理负责双轴 `code-review`（Standards 轴对照 [CODING_STANDARDS.md](./CODING_STANDARDS.md)，Spec 轴对照关联 Issue/需求）与测试验证；**严禁实现代理自审**，审查结论须回写至 PR 正文 `Code Review（PR 前必审）`。

## 深模块测试原则

- 新增单元/集成测试只穿过模块的窄接口（seam）验证外部行为与契约，避免复述内部实现细节或脆弱断言。
- 重构前优先识别接口厚、实现薄的浅模块及近乎重复逻辑。

## 验证命令

```bash
LLM_API_KEY=sk-test pytest tests/ -v
```

## PR 自动合并门槛与清理

满足以下 **4 条门槛** 时方可自动合并（任一未过则暂停并交人工确认）：
1. 独立双轴 `code-review` 通过且结论已回写 PR 正文（无未解决阻塞项）；
2. GitHub CI（`ci.yml`）全绿；
3. 纯双向门（two-way door）：不含 `docs/feed.xml` 契约破坏、工作流权限扩大或不可逆数据格式变更；
4. PR 净改动 `<= 300` 行。

合入后执行彻底清理：
`gh pr merge --delete-branch` → 清理对应子代理 `worktree` → `git worktree prune` → `git fetch --prune origin` → `git branch -d <本地临时分支>` → `git pull --ff-only origin master`。

## Windows PowerShell 排障备注

- 若 `gh` 或 `git push` 在 Windows PowerShell 下报 TLS/证书错误，可仅在当前命令进程临时清除：`Remove-Item Env:SSL_CERT_FILE, Env:GIT_SSL_CAINFO, Env:http_proxy, Env:https_proxy -ErrorAction SilentlyContinue`。
