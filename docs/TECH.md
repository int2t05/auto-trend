# Auto-Trend 技术文档

## 架构总览

```
GitHub Actions cron（主窗口 UTC 00:17，另有两个兜底窗口）
  │
  ├─ 1. history.load_recent_repo_names() 读取前 7 天日报中的项目
  ├─ 2. fetcher.fetch_trending_repos()   抓 GitHub Trending 页面 HTML
  ├─ 3. fetcher.fetch_all_readmes()       并发抓各项目 README (raw.githubusercontent.com)
  │
  ├─ 4. analyzer.analyze_repo()          逐个项目调 LLM 做 7 维结构化分析
  ├─ 5. analyzer.analyze_trends()         跨项目趋势总结
  │
  ├─ 6. renderer.render_daily_report()   新项目置顶、近期重复项目置底
  ├─ 7. rss.render_rss_feed()            扫描 docs/daily/*.md 生成 RSS feed（每份日报一条 item）
  ├─ 8. index_data.render_index_data()   扫描 docs/daily/*.md 重建首页索引数据 docs/_data/reports.json
  ├─ 9. verify_report.verify_report()    结构完整性校验，拦截 LLM 截断
  │
  └─ 10. git add + commit + push  →  GitHub Pages 自动发布
```

薄层设计，零数据库，零后端服务。整个 pipeline 由 GitHub Actions 驱动，一个 Python 脚本跑完全程。站点本身作为一个纯 GitHub Trending 分析的 RSS 源（`/feed.xml`）。

前端为纯静态页（Jekyll 渲染 `docs/`），无构建步骤，详见「前端」一节。

## 技术栈

| 层 | 选择 | 说明 |
|---|------|------|
| 语言 | Python 3.12+ | async/await 原生支持 |
| HTTP | httpx (async) | 异步并发抓取，比 requests 快 3-5x |
| HTML 解析 | BeautifulSoup4 | 解析 GitHub Trending 页面 |
| LLM SDK | openai | 兼容任何 OpenAI-API 网关 |
| 重试 | tenacity | 指数退避，LLM 调用失败自动重试 3 次 |
| 调度 | GitHub Actions | cron 定时触发，免费 2000 分钟/月 |
| 测试 | pytest + pytest-asyncio + pytest-mock | 异步测试 + mock |
| 发布 | GitHub Pages | 直接渲染 `docs/` 目录下的 Markdown |

## 模块设计

### 1. `scripts/config.py`

环境变量读取层。所有配置通过环境变量注入，代码中无硬编码。

```python
LLM_API_KEY      = os.environ["LLM_API_KEY"]        # 必填
LLM_BASE_URL     = "https://api.openai.com/v1"       # 可选
LLM_MODEL        = "gpt-4.1-mini"                    # 可选
DAILY_REPO_LIMIT = 20                                # 可选
GITHUB_TOKEN     = ""                                # 可选，提升 GitHub API 配额
GIT_USER_NAME    = GITHUB_ACTOR 回退                  # 可选，CI git 提交身份
GIT_USER_EMAIL   = <name>@users.noreply.github.com   # 可选，CI git 提交身份
```

### 2. `scripts/fetcher.py`

**职责**：获取 GitHub Trending 数据。

- `_parse_trending_html(html)` — 解析 Trending 页面 DOM，提取项目名、描述、语言、当日 Star 增长
- `_stars_today(article)` — 从 `span` 中提取 `"1,234 stars today"`，返回当日新增 Star 数（与页面上显示的总星数 `a.Link--muted` 区分）
- `fetch_trending_repos(limit)` — GET `github.com/trending`，并行调 GitHub API 补全总星数
- `fetch_readme(owner, repo)` — 从 `raw.githubusercontent.com` 抓 README.md（先试 master 分支，再试 main）
- `fetch_all_readmes(repos)` — `asyncio.gather` 并发抓取，每个 README 截断到 8000 字符

**repo 数据格式**：
```python
{
    "owner": "alice",
    "name": "cooltool",
    "full_name": "alice/cooltool",
    "description": "A cool tool",
    "language": "Python",
    "stars_today": 1234,          # 当日新增 Star 数（int），来自 "1,234 stars today"
    "url": "https://github.com/alice/cooltool",
    "total_stars": 100000,        # 由 GitHub API 补全（stargazers_count）
    "readme": "# Cool Tool\n\n..."  # 由 fetch_all_readmes 添加
}
```

### 3. `scripts/analyzer.py`

**职责**：调 LLM 做结构化分析 + 在 LLM 边界规整字段类型。

- `Analyzer` 类，构造函数接受可选 `client` 参数（便于测试注入 mock）
- `analyze_repo(repo)` — 单项目分析，输出 7 维 JSON：
  - `summary` — 一句话概括（中文 ≤80 字）
  - `highlights` — 1-2 个独特设计或技术决策
  - `core_features` — 2-3 条具体的技术亮点
  - `use_cases` — 适用场景
  - `competitive_comparison` — 竞品对比
  - `maturity` — 成熟度（早期/成长期/成熟）
  - `trend_signal` — 趋势信号
- `_normalize_analysis(analysis)` — 在 `json.loads` 之后立即规整字段类型：string 字段（summary/use_cases/competitive_comparison/maturity/trend_signal）强制为 str，list 字段（highlights/core_features）强制为 `list[str]`。LLM 偶尔把 string 字段返回成数组，这里在边界兜底，避免下游渲染崩溃
- `audit_analysis(analysis)` — 返回缺失或为空的字段名列表，main 据此决定是否重试分析
- `analyze_trends(analyses)` — 跨项目趋势总结，输出 300-500 字中文段落
- 使用 `response_format={"type": "json_object"}` 确保结构化输出
- `@retry(stop=stop_after_attempt(3), wait=exponential)` 指数退避重试 3 次

**System Prompt**：定义在 `prompts/analysis.md`，要求 LLM 做判断而非复述 README。

### 4. `scripts/history.py`

**职责**：从 `docs/daily/` 中读取指定日报日期前 7 天的项目标题，返回近期出现过的仓库名集合。缺少某天日报时跳过该日；历史状态直接来自已提交的 Markdown，不另存数据库或状态文件。

### 5. `scripts/renderer.py`

**职责**：将结构化数据组装为 Markdown 日报。纯函数，无副作用。

项目详情按近期是否出现过分组：近 7 天日报中未出现的项目在前，出现过的项目在后；每组内部仍按当日新增 Star 降序排列。

日报结构：
```
# GitHub Trending 日报 · YYYY-MM-DD

## 概览          ← 项目统计 + 语言分布（两段）

## 趋势观察       ← LLM 跨项目趋势判断，全文只出现一次

## 今日榜单       ← Markdown 表格：# / 项目 / 语言 / 今日新增 / 总星数，顺序与详情一致

## 项目详情       ← 新项目在前、近 7 天重复项目在后，组内按当日新增 Star 降序
```

趋势观察放在榜单之前：先给判断，再给数据。表格单元格沿用纯文本转义，并额外转义竖线；语言缺失时显示 `—`。

项目的 7 个分析字段写法统一：一句话摘要是引用块，其余六个字段（亮点、核心功能、适用场景、竞品对比、成熟度、趋势信号）都是标签独占一行、正文另起一段。

每个项目头部展示当日新增与总星数：
```
 `Python` ⭐ +1,234 今日新增 · 100,000 总星数
```

### 6. `scripts/rss.py`

**职责**：将每日日报生成为 RSS 2.0 XML（`docs/feed.xml`），供订阅者通过 RSS 链接获取更新。纯函数，无副作用。

- `render_rss_feed(daily_dir)` — 扫描 `docs/daily/*.md`，每份日报对应一条 `<item>`：
  - title: "GitHub Trending 日报 · YYYY-MM-DD"
  - link: `/daily/YYYY-MM-DD.html`
  - pubDate: 日报日期（UTC 00:00，RFC 822）
  - description: 从 Markdown "## 趋势观察" 段落提取（截断 300 字符）
- 按日期降序排列（最新在前）
- 每次生成时全量扫描，无状态累积

### 7. `scripts/index_data.py`

**职责**：扫描 `docs/daily/*.md`，生成首页索引数据 `docs/_data/reports.json`。纯函数，无副作用。

- `build_report_index(daily_dir)` — 每份日报解析为 `{date, count, languages, excerpt}`，按日期降序：
  - `count`：项目小节（`### [`）数
  - `languages`：概览里「主要语言分布」一行，最多 5 种
  - `excerpt`：趋势观察首段；旧日报没有该小节时回退到概览里的观察段落。截到 110 字以内，优先在句末标点收尾，硬截时不切断英文单词
- `render_index_data(daily_dir)` — 渲染 JSON 文本，每期一行，便于 diff；日报不变则文件不变

`docs/_data/` 是 Jekyll 的数据目录，不会发布到站点。首页在 Pages 构建期读取：日期列表以 `site.pages` 为准，这份数据只补充篇数、语言与摘要；文件缺失或落后时首页退化为只显示日期。

### 8. `scripts/verify_report.py`

**职责**：生成后结构完整性校验，拦截 LLM 截断。轻量：只查结构，不查内容质量。

4 项检查（按小节定位，不依赖小节先后顺序，新旧两种日报结构都适用）：
1. `## 趋势观察` 小节存在且正文 ≥50 字符
2. 代码块（``` ）配对闭合
3. `## 项目详情` 小节里每个 `### [repo]` 有 summary（`>` 开头行），缺失率 ≤20%
4. 趋势观察结尾收束（句号/问号/感叹号/分割线收尾）

### 9. `scripts/main.py`

**职责**：编排整个 pipeline。

- 支持命令行指定日期：`python scripts/main.py 2026-05-20`
- 默认取 UTC 当天日期
- 从日报日期前 7 天的 Markdown 项目标题读取历史集合，并传给 renderer 排序
- 生成日报后依次写出 `docs/feed.xml` 与 `docs/_data/reports.json`，CI 下三者一并提交
- `CI` 环境变量控制是否执行 git commit/push（本地运行不 push）
- 每个项目分析失败重试 3 次（`MAX_ANALYSIS_ATTEMPTS`），全失败则用 FALLBACK dict 兜底
- 整个 pipeline 最多重跑 3 次（`MAX_PIPELINE_ATTEMPTS`），由 `verify_report` 校验失败或 `run_pipeline` 运行时异常触发
- 单项目分析失败不阻塞全局趋势总结
- git 提交身份：`GIT_USER_NAME`/`GIT_USER_EMAIL` 显式设置优先，CI 缺省回退 `GITHUB_ACTOR` 的 noreply 地址，均未设置（本地开发）则沿用本地 git 已有身份

## 前端

纯静态：Jekyll 渲染 `docs/`，样式与脚本是普通静态文件，无构建步骤、无第三方库。

**设计系统**：独立的蓝白简洁风。白底 `#ffffff`、近黑文字 `#1d1d1f`、蓝色 `#0066cc` 为唯一强调色（今日新增星数、当前项、链接、未读日期）；浅灰 `#f5f5f7` 做弱填充，细线 `#d2d2d7` / `#f0f0f0` 分层，首页三块内容用一层很轻的阴影。全站系统无衬线字体，数字用等宽数字（`tabular-nums`），只有行内代码用等宽字体。没有深色模式。全部色值集中在 `docs/assets/site.css` 顶部的令牌里。

| 文件 | 职责 |
|------|------|
| `docs/_layouts/default.html` | 页面外壳：页首、页脚；日报页的三栏骨架（当月日报 / 正文 / 大纲）、标题区、上下期导航；`<head>` 里的标题与描述 |
| `docs/index.html` | 首页：最新一期、日历、近期日报 |
| `docs/_includes/weekday.liquid` | 日期 → 星期 |
| `docs/assets/site.css` | 全部样式 |
| `docs/assets/site.js` | 阅读工具栏与项目折叠、日报页大纲、已读标记、外链新窗口 |
| `docs/assets/index.js` | 首页日历 |
| `docs/read-state.js` | 已读状态（localStorage 单一来源，键 `auto-trend-read`） |

日报页的标题、日期、期号由模板从文件名（`YYYY-MM-DD.md`）得出，Markdown 里的 h1 不再输出。⭐ 在模板里统一换成 `★`，由样式上色。旧日报没有榜单表格、趋势观察在文末，页面按同一套样式照常显示；旧日报四个字段的「标签: 正文」行内写法在模板里拆成标签段 + 正文段，六个标签段统一加上 `field-label` 类，样式按类名定位。

- **阅读工具栏**：字号 15–21px（默认 16）、行距三档、全部展开/折叠、恢复默认；通过 `--reading-scale` / `--reading-leading` 两个变量作用到正文，记在 localStorage（键 `auto-trend-reading`）；无 JS 时工具栏隐藏
- **项目折叠**：每个项目连同内容收进 `<details>`，标题与星数行常显；默认折叠，记住「全部展开」的选择；点目录或链接带锚点时展开对应项目
- **大纲**：由正文 h2/h3 生成，滚动时高亮当前小节；宽屏常驻右栏，窄屏是正文顶部的折叠块
- **已读**：日报页按钮切换；左栏、首页日历与近期列表同步弱化已读日期；首页「全部标为已读」一次写全
- **降级**：无 JS 时日报正文、上下期导航、首页最新一期与近期列表仍由服务端渲染，项目内容原样展开；日历、大纲与工具栏不出现

## 数据流

```
github.com/trending (HTML)
  → _parse_trending_html()
  → list[dict] repos

raw.githubusercontent.com (README.md × N)
  → fetch_all_readmes() (asyncio.gather)
  → repos 增加 "readme" key

repos
  → Analyzer.analyze_repo() × N 次
  → _normalize_analysis() 规整字段类型
  → dict[str, dict] analyses

analyses
  → Analyzer.analyze_trends() × 1 次
  → str trend_summary

docs/daily/YYYY-MM-DD.md (目标日期前 7 天)
  → load_recent_repo_names()
  → set[str] recent_repo_names

render_daily_report(repos, analyses, trend_summary, recent_repo_names)
  → Markdown 日报 (docs/daily/YYYY-MM-DD.md)

render_rss_feed(daily_dir)
  → 扫描 docs/daily/*.md 生成 RSS XML (docs/feed.xml)

render_index_data(daily_dir)
  → 扫描 docs/daily/*.md 生成首页索引数据 (docs/_data/reports.json)

verify_report(report_path)
  → 结构校验通过 → git commit + push
  → 校验失败 → 重跑 pipeline（最多 3 次）
```

## 错误处理

| 场景 | 策略 |
|------|------|
| GitHub Trending 页面抓取失败 | httpx 抛异常，整体重跑 pipeline（最多 3 次），仍失败则退出不 commit |
| 单个 README 抓取失败 | 返回空字符串，不影响其他项目 |
| LLM 单次调用失败 | tenacity 指数退避重试 3 次 |
| LLM 重试仍失败 | 降级为 FALLBACK dict（summary 用 description 填，其余字段留空） |
| LLM 返回字段类型漂移 | `_normalize_analysis` 在边界规整为 schema 类型 |
| 趋势总结 LLM 失败 | 降级为 FALLBACK_TREND_SUMMARY（引导读者查看条目详情） |
| `verify_report` 校验失败 | 整个 pipeline 最多重跑 3 次，仍失败则保留残缺报告不 commit |
| `run_pipeline` 运行时异常 | 捕获并重跑 pipeline，最多 3 次，仍失败则退出不 commit |
| GitHub Actions 超时 | workflow 设 `timeout-minutes: 100`，正常 2-3 分钟完成 |

## 测试

50 个测试覆盖所有模块：

| 模块 | 测试数 | 策略 |
|------|--------|------|
| config | 5 | monkeypatch 环境变量（含 git 身份解析：显式环境变量与 GITHUB_ACTOR 回退） |
| fetcher | 5 | 1 个纯函数测试 + 4 个 mock httpx（README 抓取、总星数补全） |
| analyzer | 8 | mock OpenAI client + `_normalize_analysis` 类型规整测试 |
| renderer | 9 | 纯函数，验证 section、排序、语言分布、榜单表格与转义 |
| rss | 4 | 纯函数，验证 XML 结构、日期降序、跳过非日报文件、空目录 |
| index_data | 7 | 纯函数，验证新旧格式解析、摘要截断、JSON 输出 |
| verify_report | 9 | 纯函数，新旧两种日报结构与各类截断形态 |
| main | 3 | mock run_pipeline，验证异常重试、恢复与退避 |

```bash
LLM_API_KEY=sk-test pytest tests/ -v
```

## 本地运行

```bash
pip install -r requirements.txt
export LLM_API_KEY=sk-your-key
export LLM_BASE_URL=https://api.openai.com/v1   # 可选
export LLM_MODEL=gpt-4.1-mini                    # 可选
python scripts/main.py
```

本地运行会生成日报到 `docs/daily/` 和 RSS feed 到 `docs/feed.xml`，但**不会**执行 git commit/push（需 `CI=true`）。

## CI/CD

`.github/workflows/daily.yml`：
- **触发**：三个 cron 窗口——UTC 00:17（北京 08:17，主窗口）、04:43、11:23（兜底）；另有 workflow_dispatch（手动触发，可指定日期）。兜底窗口运行时若当天日报已存在则直接跳过
- **超时**：100 分钟
- **Secrets**：`LLM_API_KEY`（必填）、`LLM_BASE_URL`、`LLM_MODEL`、`DAILY_REPO_LIMIT`；`GITHUB_TOKEN` 使用 Actions 内置 token

## 成本

- GitHub Actions：每次 ~3 分钟，每月 ~90 分钟，免费额度内
- LLM API：按所选模型计费（通过 `LLM_BASE_URL` / `LLM_MODEL` 配置）

## 代码量

| 模块 | 行数 |
|------|------|
| config.py | 17 |
| fetcher.py | 114 |
| analyzer.py | 144 |
| history.py | 28 |
| renderer.py | 187 |
| rss.py | 82 |
| index_data.py | 119 |
| verify_report.py | 98 |
| main.py | 225 |
| **总计** | **1014** |

前端：`site.css` 1118 行、`site.js` 153 行、`index.js` 121 行、`default.html` 125 行、`index.html` 80 行。
