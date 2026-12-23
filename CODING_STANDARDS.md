# CODING_STANDARDS.md

供 `code-review` 的 Standards 轴读取。聚焦需人工/审查代理判断的设计与契约规则。

## 1. 管线与下游契约

- **`docs/feed.xml` 兼容性**：`docs/feed.xml` 由 `rss-reader` 与 `rss-feed` 消费；须保持标准 RSS 2.0 结构、UTF-8 编码、RFC 2822 `pubDate` 与绝对 `link`/`guid`，避免破坏下游解析。
- **配置集中**：环境变量统一由 `scripts/config.py` 读取，业务模块避免散落裸 `os.environ` 读取。
- **幂等与容错**：`scripts/verify_report.py` 的结构校验不可绕过；CI 备份调度须保留「当日日报已存在则跳过」逻辑。

## 2. 安全与密钥边界

- 严禁硬编码或提交 API Key、Token、`.env`、`cookies`。
- 工作流使用最小权限（只读 CI 为 `contents: read`；审计建单为 `contents: read` + `issues: write`）。

## 3. 测试原则

- 单元测试优先覆盖窄接口（seam）与输入输出契约，不耦合私有 helper 实现细节。
- CI 默认跑 `LLM_API_KEY=sk-test pytest tests/ -v`，不依赖真实网络、真实 LLM 或 Playwright 浏览器。

## 4. 注释底线

- 默认使用简洁中文注释（模块头、关键函数、非显而易见的意图/约束），避免复述代码本身。
