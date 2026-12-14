"""日报索引数据：扫描 docs/daily/*.md，生成 docs/_data/reports.json。

首页在 GitHub Pages 构建期读取这份数据，渲染「最新一期」与近期摘要。
内容全部从已提交的日报 Markdown 解析，不另存状态文件；输出是确定性的，
日报不变则文件不变，不会给仓库带来多余改动。
"""

import json
import re
from datetime import date
from html import unescape
from pathlib import Path

EXCERPT_LIMIT = 110
# 句末标点落点早于这个位置时摘要太短，改用硬截
MIN_SENTENCE_END = 24
LANGUAGE_LIMIT = 5

_REPO_HEADING_RE = re.compile(r"^### \[", re.MULTILINE)
# 语言名允许含单个空格（如 "Jupyter Notebook"），但不跨过顿号、句号等分隔符
_LANGUAGE_RE = re.compile(r"([^\s、。，：]+(?:\s[^\s、。，：]+)*)\((\d+)\)")
_COUNT_LINE_RE = re.compile(r"今日共收录|主要语言分布")
_SECTION_RE = {
    "overview": re.compile(r"^## 概览\s*$\n(.*?)(?=^##\s|\Z)", re.MULTILINE | re.DOTALL),
    "trend": re.compile(r"^## 趋势观察\s*$\n(.*?)(?=^##\s|\Z)", re.MULTILINE | re.DOTALL),
}


def _section(md_text: str, key: str) -> str:
    match = _SECTION_RE[key].search(md_text)
    return match.group(1) if match else ""


def _languages(overview: str) -> list[dict]:
    """解析「主要语言分布：Python(5)、TypeScript(4)」一行。"""
    for line in overview.splitlines():
        if "主要语言分布" not in line:
            continue
        tail = line.split("主要语言分布", 1)[1]
        return [
            {"name": name, "count": int(count)}
            for name, count in _LANGUAGE_RE.findall(tail)
        ][:LANGUAGE_LIMIT]
    return []


def _in_ascii_word(text: str, index: int) -> bool:
    """index 落在英文单词或数字中间（前后都是 ASCII 字母数字）时返回 True。"""
    return (
        0 < index < len(text)
        and text[index - 1].isascii() and text[index - 1].isalnum()
        and text[index].isascii() and text[index].isalnum()
    )


def _shorten(text: str, limit: int = EXCERPT_LIMIT) -> str:
    """截到 limit 字以内（含省略号）：优先在句末标点处收尾；
    句末标点太靠前或没有时硬截，且不在英文单词或数字中间断开。"""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    head = text[: limit - 1]
    cut = max(head.rfind(mark) for mark in "。！？；")
    if cut >= MIN_SENTENCE_END:
        return head[: cut + 1]
    while _in_ascii_word(text, len(head)):
        head = head[:-1]
    return head.rstrip("，、；： ") + "…"


def _excerpt(md_text: str) -> str:
    """摘要优先取「趋势观察」首段；旧日报没有该节时回退到概览里的观察段落。

    Markdown 里的 &lt; 这类实体先还原成字符，首页按纯文本转义后再输出。
    """
    for line in _section(md_text, "trend").splitlines():
        if line.strip():
            return _shorten(unescape(line))
    for line in _section(md_text, "overview").splitlines():
        stripped = line.strip()
        if stripped and not _COUNT_LINE_RE.search(stripped):
            return _shorten(unescape(stripped))
    return ""


def _parse_report(md_path: Path) -> dict | None:
    """解析单份日报；文件名不是日期的文件返回 None。"""
    try:
        report_date = date.fromisoformat(md_path.stem)
    except ValueError:
        return None

    md_text = md_path.read_text(encoding="utf-8")
    return {
        "date": report_date.isoformat(),
        "count": len(_REPO_HEADING_RE.findall(md_text)),
        "languages": _languages(_section(md_text, "overview")),
        "excerpt": _excerpt(md_text),
    }


def build_report_index(daily_dir: Path) -> list[dict]:
    """返回按日期降序排列的日报索引（最新在前）。"""
    reports = [
        report
        for report in (_parse_report(path) for path in daily_dir.glob("*.md"))
        if report is not None
    ]
    reports.sort(key=lambda report: report["date"], reverse=True)
    return reports


def render_index_data(daily_dir: Path) -> str:
    """渲染 reports.json 文本：每期一行，便于 diff。"""
    reports = build_report_index(daily_dir)
    if not reports:
        return "[]\n"
    rows = ",\n".join("  " + json.dumps(report, ensure_ascii=False) for report in reports)
    return f"[\n{rows}\n]\n"
