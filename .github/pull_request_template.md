## Summary

<简洁说明改动范围与原因；若涉及 `scripts/rss.py` 或 `docs/feed.xml`，请确认兼容 `rss-reader` / `rss-feed` 消费契约>

Closes #

## Evidence

- **Before:** <修复前现象 / 失败输出>
- **After:** <修复后输出>

自动验证：
- [ ] `LLM_API_KEY=sk-test pytest tests/ -v`

（注：CI 不运行 Playwright / 浏览器截图；如涉及站点 UI 改动，可按需注明本地 `npx playwright test` 结果。）

## Merge Danger

**Door:** <two-way | one-way>

**Blast Radius:** <影响范围简述，如：是否影响 `docs/feed.xml` 或 `daily.yml`>

## Code Review（PR 前必审）

- [ ] Standards 轴（对照 [CODING_STANDARDS.md](../CODING_STANDARDS.md)）
- [ ] Spec 轴（对照关联 Issue / 需求）
- 审查结论（禁自审，由独立审查子代理回写）：
