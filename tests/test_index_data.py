"""日报索引数据测试。

验证从 Markdown 解析出的首页数据：篇数、语言分布、摘要回退与 JSON 输出。
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

NEW_REPORT = """# GitHub Trending 日报 · 2026-12-06

## 概览

今日共收录 **3** 个 GitHub Trending 项目。
主要语言分布：TypeScript(5)、Python(4)、Jupyter Notebook(2)、C++(1)、Rust(1)、Go(1)。

## 趋势观察

今天这份榜单基本能概括成一句话：大家都在给 AI 编码 Agent 修路。第一条线是本地跑模型。第二条线是 MCP。第三条线是省钱和自托管。

## 今日榜单

| # | 项目 | 语言 | 今日新增 | 总星数 |
|---:|:---|:---|---:|---:|
| 1 | [alice/one](https://github.com/alice/one) | TypeScript | +1,600 | 135,167 |

## 项目详情

### [alice/one](https://github.com/alice/one)

 `TypeScript` ⭐ +1,600 今日新增 · 135,167 总星数

> 摘要

---

### [bob/two](https://github.com/bob/two)

> 摘要

---

### [carol/three](https://github.com/carol/three)

> 摘要

---
"""

OLD_REPORT = """# GitHub Trending 日报 · 2026-05-21

## 概览

今日共收录 **2** 个 Trending 项目。主要语言分布：Python(5)、Shell(2)。

旧格式没有独立的趋势观察小节，观察段落写在概览里。

## 项目详情

### [obra/superpowers](https://github.com/obra/superpowers)

> 摘要

---

### [multica-ai/skills](https://github.com/multica-ai/skills)

> 摘要

---
"""

PLACEHOLDER_REPORT = """# GitHub Trending 日报 · 2026-12-03

## 概览

当日因 GitHub Actions 单定时触发丢失未能采集，故以占位记录保持归档连续。
"""


def _write(daily_dir: Path, name: str, text: str) -> None:
    (daily_dir / name).write_text(text, encoding="utf-8")


def _daily_dir(tmp_path: Path) -> Path:
    daily_dir = tmp_path / "daily"
    daily_dir.mkdir()
    return daily_dir


def test_build_report_index_parses_new_format(tmp_path):
    """新格式：篇数取项目小节数，语言取概览一行（最多 5 种），摘要取趋势观察。"""
    from scripts.index_data import build_report_index

    daily_dir = _daily_dir(tmp_path)
    _write(daily_dir, "2026-12-06.md", NEW_REPORT)

    (report,) = build_report_index(daily_dir)

    assert report["date"] == "2026-12-06"
    assert report["count"] == 3
    assert report["languages"] == [
        {"name": "TypeScript", "count": 5},
        {"name": "Python", "count": 4},
        {"name": "Jupyter Notebook", "count": 2},
        {"name": "C++", "count": 1},
        {"name": "Rust", "count": 1},
    ]
    assert report["excerpt"].startswith("今天这份榜单基本能概括成一句话")
    assert report["excerpt"].endswith("。")
    assert len(report["excerpt"]) <= 110


def test_build_report_index_falls_back_to_overview(tmp_path):
    """旧格式没有趋势观察小节：摘要回退到概览里的观察段落，统计行被跳过。"""
    from scripts.index_data import build_report_index

    daily_dir = _daily_dir(tmp_path)
    _write(daily_dir, "2026-05-21.md", OLD_REPORT)

    (report,) = build_report_index(daily_dir)

    assert report["count"] == 2
    assert report["languages"] == [
        {"name": "Python", "count": 5},
        {"name": "Shell", "count": 2},
    ]
    assert report["excerpt"] == "旧格式没有独立的趋势观察小节，观察段落写在概览里。"


def test_build_report_index_handles_placeholder_and_sorts_desc(tmp_path):
    """占位日报篇数为 0、摘要取概览段落；结果按日期降序，非日期文件被跳过。"""
    from scripts.index_data import build_report_index

    daily_dir = _daily_dir(tmp_path)
    _write(daily_dir, "2026-05-21.md", OLD_REPORT)
    _write(daily_dir, "2026-12-03.md", PLACEHOLDER_REPORT)
    _write(daily_dir, "2026-12-06.md", NEW_REPORT)
    _write(daily_dir, "README.md", "not a report")

    reports = build_report_index(daily_dir)

    assert [report["date"] for report in reports] == [
        "2026-12-06",
        "2026-12-03",
        "2026-05-21",
    ]
    assert reports[1]["count"] == 0
    assert reports[1]["languages"] == []
    assert reports[1]["excerpt"].startswith("当日因 GitHub Actions")


def test_shorten_prefers_sentence_end():
    """超长摘要优先在句末标点处收尾；句末标点太靠前或没有时硬截，且不切断英文单词。"""
    from scripts.index_data import _shorten

    text = "甲" * 60 + "。" + "乙" * 60
    assert _shorten(text) == "甲" * 60 + "。"

    long_sentence = _shorten("好。" + "没有标点的长句子" * 30)
    assert long_sentence.endswith("…")
    assert len(long_sentence) <= 110

    ascii_tail = _shorten("中文" + "abcdefghij" * 20)
    assert ascii_tail.endswith("…")
    assert ascii_tail[-2] not in "abcdefghij"

    assert _shorten("短句。") == "短句。"


def test_excerpt_unescapes_html_entities(tmp_path):
    """Markdown 里的 &lt; 还原成字符，首页转义后显示为「<」。"""
    from scripts.index_data import build_report_index

    daily_dir = _daily_dir(tmp_path)
    _write(daily_dir, "2026-12-06.md", NEW_REPORT.replace("修路。", "修路。版本号 &lt;1.0 的项目居多。"))

    (report,) = build_report_index(daily_dir)

    assert "<1.0" in report["excerpt"]
    assert "&lt;" not in report["excerpt"]


def test_render_index_data_is_valid_and_stable(tmp_path):
    """输出是合法 JSON，每期一行，重复生成结果一致。"""
    from scripts.index_data import render_index_data

    daily_dir = _daily_dir(tmp_path)
    _write(daily_dir, "2026-12-06.md", NEW_REPORT)
    _write(daily_dir, "2026-05-21.md", OLD_REPORT)

    text = render_index_data(daily_dir)
    data = json.loads(text)

    assert len(data) == 2
    assert text.count("\n") == 4  # "[" + 两行数据 + "]" + 末尾换行
    assert render_index_data(daily_dir) == text


def test_render_index_data_empty_dir(tmp_path):
    """没有日报时输出空数组。"""
    from scripts.index_data import render_index_data

    daily_dir = _daily_dir(tmp_path)

    assert render_index_data(daily_dir) == "[]\n"
