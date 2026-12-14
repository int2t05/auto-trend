import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import date


def test_render_daily_report_contains_sections():
    from scripts.renderer import render_daily_report

    repos = [
        {
            "full_name": "alice/cooltool",
            "owner": "alice",
            "name": "cooltool",
            "description": "A cool tool",
            "language": "Python",
            "stars_today": 1500,
            "total_stars": 15000,
            "url": "https://github.com/alice/cooltool",
        },
        {
            "full_name": "bob/othertool",
            "owner": "bob",
            "name": "othertool",
            "description": "Another tool",
            "language": "Rust",
            "stars_today": 800,
            "total_stars": 8000,
            "url": "https://github.com/bob/othertool",
        },
    ]

    analyses = {
        "alice/cooltool": {
            "summary": "一个轻量级 LLM 编排框架",
            "core_features": ["异步架构", "插件系统"],
            "use_cases": "构建多步骤 LLM 流水线的团队",
            "trend_signal": "AI agent 编排需求激增",
        },
        "bob/othertool": {
            "summary": "高性能序列化库",
            "core_features": ["零拷贝设计"],
            "use_cases": "需要高性能数据交换的系统",
            "trend_signal": "性能优化工具持续受关注",
        },
    }

    trend_summary = "今日趋势集中在 AI 基础设施和开发者工具两个方向。"

    report = render_daily_report(
        report_date=date(2026, 5, 21),
        repos=repos,
        analyses=analyses,
        trend_summary=trend_summary,
    )

    assert "# GitHub Trending 日报 · 2026-05-21" in report
    assert "## 概览" in report
    assert "## 项目详情" in report
    assert "## 趋势观察" in report
    assert "[alice/cooltool](https://github.com/alice/cooltool)" in report
    assert "[bob/othertool](https://github.com/bob/othertool)" in report
    assert "一个轻量级 LLM 编排框架" in report
    assert "高性能序列化库" in report
    assert "核心功能" in report
    assert "适用场景" in report
    assert "趋势信号" in report
    assert "⭐ +1,500 今日新增 · 15,000 总星数" in report
    assert "⭐ +800 今日新增 · 8,000 总星数" in report
    assert "今日共收录 **2** 个 GitHub Trending 项目。" in report


def test_render_sorts_by_daily_stars_descending():
    from scripts.renderer import render_daily_report

    repos = [
        {
            "full_name": "alice/lowstars",
            "owner": "alice",
            "name": "lowstars",
            "description": "",
            "language": "Go",
            "stars_today": 100,
            "total_stars": 1000,
            "url": "https://github.com/alice/lowstars",
        },
        {
            "full_name": "bob/highstars",
            "owner": "bob",
            "name": "highstars",
            "description": "",
            "language": "Rust",
            "stars_today": 5000,
            "total_stars": 50000,
            "url": "https://github.com/bob/highstars",
        },
    ]

    analyses = {
        "alice/lowstars": {"summary": "low", "core_features": [], "use_cases": "", "trend_signal": ""},
        "bob/highstars": {"summary": "high", "core_features": [], "use_cases": "", "trend_signal": ""},
    }

    report = render_daily_report(
        report_date=date(2026, 5, 21),
        repos=repos,
        analyses=analyses,
        trend_summary="test",
    )

    high_pos = report.find("bob/highstars")
    low_pos = report.find("alice/lowstars")
    assert high_pos < low_pos


def test_render_overview_language_distribution():
    """概览包含语言分布统计。"""
    from scripts.renderer import render_daily_report

    repos = [
        {"full_name": "a/py1", "description": "", "language": "Python",
         "stars_today": 10, "total_stars": 100, "url": "https://github.com/a/py1"},
        {"full_name": "b/py2", "description": "", "language": "Python",
         "stars_today": 20, "total_stars": 200, "url": "https://github.com/b/py2"},
        {"full_name": "c/rs1", "description": "", "language": "Rust",
         "stars_today": 5, "total_stars": 50, "url": "https://github.com/c/rs1"},
    ]
    analyses = {r["full_name"]: {"summary": "s"} for r in repos}

    report = render_daily_report(
        report_date=date(2026, 9, 24),
        repos=repos,
        analyses=analyses,
        trend_summary="test",
    )

    assert "主要语言分布：Python(2)、Rust(1)。" in report


def test_generated_content_cannot_create_html_or_markdown_links():
    """模型文本按纯文本输出；只有 GitHub 地址生成链接。"""
    from scripts.renderer import render_daily_report

    repo = {
        "full_name": "alice/cooltool",
        "language": "Python",
        "stars_today": 1,
        "total_stars": 10,
        "url": "https://github.com/alice/cooltool",
    }
    report = render_daily_report(
        report_date=date(2026, 10, 15),
        repos=[repo],
        analyses={"alice/cooltool": {"summary": '<script>alert(1)</script> [click](javascript:alert(1))'}},
        trend_summary="<img src=x onerror=alert(1)>",
    )

    assert "&lt;script&gt;" in report
    assert "&lt;img" in report
    assert "[click]" not in report
    assert "](javascript:" not in report.lower()
    assert "[alice/cooltool](https://github.com/alice/cooltool)" in report


def test_non_http_repository_url_is_plain_text():
    """External identifiers cannot supply an executable Markdown link scheme."""
    from scripts.renderer import render_daily_report

    report = render_daily_report(
        report_date=date(2026, 10, 15),
        repos=[{"full_name": "alice/cooltool", "url": "javascript:alert(1)"}],
        analyses={},
        trend_summary="safe",
    )

    assert "### alice/cooltool" in report
    assert "](javascript:" not in report.lower()


def _repo(full_name, language="Python", stars_today=100, total_stars=1000):
    return {
        "full_name": full_name,
        "language": language,
        "stars_today": stars_today,
        "total_stars": total_stars,
        "url": f"https://github.com/{full_name}",
    }


def test_analysis_fields_share_one_format():
    """七个字段写法统一：标签独占一行，正文另起一段，不出现「标签: 正文」的行内写法。"""
    from scripts.renderer import render_daily_report

    analysis = {
        "summary": "一句话摘要",
        "highlights": ["亮点一"],
        "core_features": ["功能一"],
        "use_cases": "适用场景正文",
        "competitive_comparison": "竞品对比正文",
        "maturity": "成熟度正文",
        "trend_signal": "趋势信号正文",
    }
    report = render_daily_report(
        report_date=date(2026, 12, 14),
        repos=[_repo("alice/cooltool")],
        analyses={"alice/cooltool": analysis},
        trend_summary="test",
    )

    for label in ("亮点", "核心功能", "适用场景", "竞品对比", "成熟度", "趋势信号"):
        assert f"**{label}**\n\n" in report
        assert f"**{label}**:" not in report
    for key in ("use_cases", "competitive_comparison", "maturity", "trend_signal"):
        assert f"\n\n{analysis[key]}\n" in report


def test_trend_summary_appears_once_before_ranking():
    """趋势观察只出现一次，且排在榜单与项目详情之前。"""
    from scripts.renderer import render_daily_report

    trend_summary = "今日趋势集中在 AI 基础设施和开发者工具两个方向。"
    report = render_daily_report(
        report_date=date(2026, 12, 14),
        repos=[_repo("alice/cooltool")],
        analyses={"alice/cooltool": {"summary": "摘要"}},
        trend_summary=trend_summary,
    )

    assert report.count(trend_summary) == 1
    positions = [
        report.find("## 概览"),
        report.find("## 趋势观察"),
        report.find("## 今日榜单"),
        report.find("## 项目详情"),
    ]
    assert -1 not in positions
    assert positions == sorted(positions)


def test_ranking_table_matches_detail_order():
    """榜单表格与项目详情同序，数值与条目一致。"""
    from scripts.renderer import render_daily_report

    repos = [
        _repo("alice/highstars", "Python", 5000, 50000),
        _repo("bob/lowstars", "Rust", 100, 1000),
    ]
    analyses = {repo["full_name"]: {"summary": repo["full_name"]} for repo in repos}

    report = render_daily_report(
        report_date=date(2026, 12, 14),
        repos=repos,
        analyses=analyses,
        trend_summary="test",
    )

    assert "| # | 项目 | 语言 | 今日新增 | 总星数 |" in report
    assert "|---:|:---|:---|---:|---:|" in report
    assert "| 1 | [alice/highstars](https://github.com/alice/highstars) | Python | +5,000 | 50,000 |" in report
    assert "| 2 | [bob/lowstars](https://github.com/bob/lowstars) | Rust | +100 | 1,000 |" in report

    table = report[report.find("## 今日榜单"):report.find("## 项目详情")]
    assert table.find("alice/highstars") < table.find("bob/lowstars")


def test_ranking_table_handles_missing_language_and_bad_url():
    """缺语言显示破折号；非 HTTP 地址只出名字，不生成链接。"""
    from scripts.renderer import render_daily_report

    repos = [
        {**_repo("alice/nolang"), "language": ""},
        {**_repo("bob/badurl"), "url": "javascript:alert(1)"},
    ]
    analyses = {repo["full_name"]: {"summary": "摘要"} for repo in repos}

    report = render_daily_report(
        report_date=date(2026, 12, 14),
        repos=repos,
        analyses=analyses,
        trend_summary="test",
    )

    assert "| 1 | [alice/nolang](https://github.com/alice/nolang) | — | +100 | 1,000 |" in report
    assert "| 2 | bob/badurl | Python | +100 | 1,000 |" in report
    assert "](javascript:" not in report.lower()


def test_ranking_table_escapes_pipe_in_cell():
    """单元格里的竖线被转义，不会把一行截成多列。"""
    from scripts.renderer import render_daily_report

    report = render_daily_report(
        report_date=date(2026, 12, 14),
        repos=[_repo("alice/cooltool", "Weird|Lang")],
        analyses={"alice/cooltool": {"summary": "摘要"}},
        trend_summary="test",
    )

    table = report[report.find("## 今日榜单"):report.find("## 项目详情")]
    row = next(line for line in table.splitlines() if line.startswith("| 1 |"))
    assert r"Weird\|Lang" in row
    assert row.count("|") - row.count(r"\|") == 6
