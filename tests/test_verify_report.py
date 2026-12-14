"""报告结构校验测试。

覆盖新旧两种日报结构（趋势观察在项目详情之前 / 之后），以及各类截断形态。
"""
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

TREND = (
    "今天这份榜单基本能概括成一句话：大家都在给 AI 编码 Agent 修路。"
    "第一条线是本地跑模型，把模型从云端拉回自己电脑。"
)


def _report_md(trend: str = TREND, trend_at_end: bool = False) -> str:
    """用渲染器生成一份结构完整的日报，便于在其上构造各类残缺形态。"""
    from scripts.renderer import render_daily_report

    repos = [
        {
            "full_name": f"alice/tool{index}",
            "language": "Python",
            "stars_today": 100 + index,
            "total_stars": 1000 + index,
            "url": f"https://github.com/alice/tool{index}",
        }
        for index in range(5)
    ]
    analyses = {repo["full_name"]: {"summary": "一句话摘要"} for repo in repos}
    report = render_daily_report(
        report_date=date(2026, 12, 14),
        repos=repos,
        analyses=analyses,
        trend_summary=trend,
    )
    if trend_at_end:
        head, _, tail = report.partition("## 趋势观察")
        essay, _, rest = tail.partition("## 今日榜单")
        return head + "## 今日榜单" + rest + "## 趋势观察" + essay
    return report


def _verify(tmp_path: Path, text: str) -> list[str]:
    from scripts.verify_report import verify_report

    path = tmp_path / "2026-12-14.md"
    path.write_text(text, encoding="utf-8")
    return verify_report(path)


def test_valid_report_passes(tmp_path):
    """完整报告无失败项。"""
    assert _verify(tmp_path, _report_md()) == []


def test_legacy_report_with_trend_at_end_passes(tmp_path):
    """旧结构（趋势观察在文末）同样通过。"""
    assert _verify(tmp_path, _report_md(trend_at_end=True)) == []


def test_missing_trend_section_fails(tmp_path):
    failures = _verify(tmp_path, _report_md().replace("## 趋势观察", "## 观察"))
    assert any("缺少 '## 趋势观察' 小节" in failure for failure in failures)


def test_empty_trend_section_fails_even_with_later_sections(tmp_path):
    """趋势观察被截成只剩标题：后面还有榜单与详情，也必须判失败。"""
    report = _report_md().replace(TREND, "")
    failures = _verify(tmp_path, report)
    assert any("内容过短" in failure for failure in failures)


def test_unfinished_trend_fails(tmp_path):
    """趋势观察停在半句话：按该小节结尾判断，而不是按文件结尾。"""
    failures = _verify(tmp_path, _report_md(trend=TREND[:-1]))
    assert any("结尾未收束" in failure for failure in failures)


def test_missing_summaries_fail(tmp_path):
    """超过 20% 的项目小节缺摘要时判失败。"""
    report = _report_md().replace("> 一句话摘要", "", 2)
    failures = _verify(tmp_path, report)
    assert any("缺 summary" in failure for failure in failures)


def test_no_repo_sections_fails(tmp_path):
    report = _report_md().replace("### [", "#### [")
    failures = _verify(tmp_path, report)
    assert any("未找到任何项目小节" in failure for failure in failures)


def test_unclosed_fence_fails(tmp_path):
    failures = _verify(tmp_path, _report_md() + "\n```mermaid\ngraph TD;\n")
    assert any("代码块未闭合" in failure for failure in failures)


def test_missing_or_empty_file_fails(tmp_path):
    from scripts.verify_report import verify_report

    assert any("不存在" in failure for failure in verify_report(tmp_path / "missing.md"))
    assert any("为空" in failure for failure in _verify(tmp_path, "   \n"))
