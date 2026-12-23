# AGENTS.md — auto-trend

每日 GitHub Trending LLM 分析与静态日报站（Python 3.12 + Jekyll / GitHub Pages + GitHub Actions）。跨仓库协作、PR 与审查规范见 `../AGENTS.md` 与 [CODING_STANDARDS.md](./CODING_STANDARDS.md)。

## 默认分支与关键目录

- **默认分支**：`master`（PR 目标分支为 `master`）。
- `scripts/` — 核心管线（`main.py`、`config.py`、`history.py`、`fetcher.py`、`analyzer.py`、`renderer.py`、`rss.py`、`index_data.py`、`verify_report.py`）
- `prompts/analysis.md` — LLM 分析提示词
- `tests/` — 离线 `pytest` 单元测试；`e2e/` — Playwright（CI 不跑，默认不主动跑浏览器截图）
- `docs/` — GitHub Pages 站点、`docs/daily/` 与 `docs/feed.xml`
- `.github/workflows/` — `daily.yml`、`llm-check.yml`、`ci.yml`、`deep-module-audit.yml`

## 本仓硬约束

- **`docs/feed.xml` 下游消费契约**：被 `rss-reader` 与 `rss-feed` 消费；修改 `scripts/rss.py` 或 RSS 2.0 XML 字段（`<title>` / `<link>` / `<guid>` / `<pubDate>` / `<description>`）时必须保持兼容。
- **CI 边界**：仅运行 `LLM_API_KEY=sk-test pytest tests/ -v`，不运行 Playwright 或浏览器截图。
- **安全边界**：`LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL` 仅通过环境变量或 Secrets 注入。

## 验证命令

```bash
LLM_API_KEY=sk-test pytest tests/ -v
```
