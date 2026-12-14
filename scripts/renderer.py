from datetime import date
from urllib.parse import quote, urlsplit


def _plain_markdown_text(value: object) -> str:
    """Keep external and model-generated fields as text inside generated Markdown."""
    if value is None:
        return ""
    text = " ".join(str(value).split())
    return (
        text.replace("\\", "\\\\")
        .replace("[", r"\[")
        .replace("]", r"\]")
        .replace("(", r"\(")
        .replace(")", r"\)")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _safe_markdown_url(value: object) -> str:
    """Only link to absolute HTTP(S) pages from the GitHub API."""
    url = str(value or "").strip()
    try:
        parsed = urlsplit(url)
    except ValueError:
        return ""
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return ""
    return quote(url, safe=":/?#[]@!$&'*,;=%+~")


def _fmt_stars(n) -> str:
    """Format star count with thousands separator."""
    try:
        n = int(n)
    except (ValueError, TypeError):
        return str(n)
    return f"{n:,}"


def _render_analysis_fields(analysis: dict) -> list[str]:
    """渲染 7 字段公共部分。"""
    lines = []

    summary = analysis.get("summary", "")
    if summary:
        lines.append(f"> {_plain_markdown_text(summary)}")
        lines.append("")

    highlights = analysis.get("highlights", [])
    if highlights:
        lines.append("**亮点**")
        lines.append("")
        for h in highlights:
            lines.append(f"- {_plain_markdown_text(h)}")
        lines.append("")

    core_features = analysis.get("core_features", [])
    if core_features:
        lines.append("**核心功能**")
        lines.append("")
        for f in core_features:
            lines.append(f"- {_plain_markdown_text(f)}")
        lines.append("")

    use_cases = analysis.get("use_cases", "")
    if use_cases:
        lines.append(f"**适用场景**: {_plain_markdown_text(use_cases)}")
        lines.append("")

    competitive_comparison = analysis.get("competitive_comparison", "")
    if competitive_comparison:
        lines.append(f"**竞品对比**: {_plain_markdown_text(competitive_comparison)}")
        lines.append("")

    maturity = analysis.get("maturity", "")
    if maturity:
        lines.append(f"**成熟度**: {_plain_markdown_text(maturity)}")
        lines.append("")

    trend_signal = analysis.get("trend_signal", "")
    if trend_signal:
        lines.append(f"**趋势信号**: {_plain_markdown_text(trend_signal)}")
        lines.append("")

    return lines


def _table_cell(value: object) -> str:
    """表格单元格文本：沿用纯文本转义，并额外转义会截断表格结构的竖线。"""
    return _plain_markdown_text(value).replace("|", r"\|")


def _render_ranking_table(repos: list[dict]) -> list[str]:
    """渲染「今日榜单」表格，顺序与项目详情一致。"""
    lines = [
        "| # | 项目 | 语言 | 今日新增 | 总星数 |",
        "|---:|:---|:---|---:|---:|",
    ]
    for rank, repo in enumerate(repos, start=1):
        name = _table_cell(repo["full_name"])
        url = _safe_markdown_url(repo.get("url"))
        title = f"[{name}]({url})" if url else name
        language = _table_cell(repo.get("language", "") or "") or "—"
        today = _fmt_stars(repo.get("stars_today", 0))
        total = _fmt_stars(repo.get("total_stars", 0))
        lines.append(f"| {rank} | {title} | {language} | +{today} | {total} |")
    return lines


def _render_item(repo: dict, analysis: dict, meta_line: str) -> list[str]:
    """渲染单个项目条目，meta_line 展示语言与星数。"""
    name = _plain_markdown_text(repo["full_name"])
    url = _safe_markdown_url(repo.get("url"))
    title = f"[{name}]({url})" if url else name
    lines = [f"### {title}", ""]
    if meta_line:
        lines.append(meta_line)
        lines.append("")
    lines.extend(_render_analysis_fields(analysis))
    lines.append("---")
    lines.append("")
    return lines


def render_daily_report(
    report_date: date,
    repos: list[dict],
    analyses: dict[str, dict],
    trend_summary: str,
    recent_repo_names: set[str] | None = None,
) -> str:
    # 新项目置顶，近期重复项目置底；各自按当日新增 Star 降序。
    recent_repo_names = {name.casefold() for name in (recent_repo_names or set())}
    repos = sorted(
        repos,
        key=lambda repo: (
            str(repo.get("full_name", "")).casefold() in recent_repo_names,
            -repo.get("stars_today", 0),
        ),
    )

    lines = [f"# GitHub Trending 日报 · {report_date.isoformat()}", ""]

    # 概览只放统计；趋势观察单独成节，同一段文字不出现两次。
    lines.append("## 概览")
    lines.append("")
    lang_counts: dict[str, int] = {}
    for r in repos:
        lang = r.get("language", "Unknown") or "Unknown"
        lang_counts[lang] = lang_counts.get(lang, 0) + 1
    top_langs = sorted(lang_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    lang_summary = "、".join(
        f"{_plain_markdown_text(lang)}({count})" for lang, count in top_langs
    )
    lines.append(f"今日共收录 **{len(repos)}** 个 GitHub Trending 项目。")
    lines.append("")
    if lang_summary:
        # 空行隔开：两行各自成段，页面上可以分别排版
        lines.append(f"主要语言分布：{lang_summary}。")
        lines.append("")

    # 趋势观察放在榜单之前：先给判断，再给数据。
    lines.append("## 趋势观察")
    lines.append("")
    lines.append(_plain_markdown_text(trend_summary))
    lines.append("")

    lines.append("## 今日榜单")
    lines.append("")
    lines.extend(_render_ranking_table(repos))
    lines.append("")

    # 项目详情按新旧分组，并在组内按当日新增 Star 降序排列。
    lines.append("## 项目详情")
    lines.append("")
    for repo in repos:
        analysis = analyses.get(repo["full_name"], {})
        lang = repo.get("language", "") or ""
        today = _fmt_stars(repo.get("stars_today", 0))
        total_stars = _fmt_stars(repo.get("total_stars", 0))
        lang_tag = f" `{_plain_markdown_text(lang)}`" if lang else ""
        meta_line = f"{lang_tag} ⭐ +{today} 今日新增 · {total_stars} 总星数"
        lines.extend(_render_item(repo, analysis, meta_line))

    return "\n".join(lines)
