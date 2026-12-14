"""Daily GitHub Trending analysis pipeline.

Usage:
    python scripts/main.py              # Run for today
    python scripts/main.py 2026-05-20   # Run for a specific date
"""

import asyncio
import os
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

from scripts.config import DAILY_REPO_LIMIT, GIT_USER_EMAIL, GIT_USER_NAME
from scripts.fetcher import fetch_trending_repos, fetch_all_readmes
from scripts.analyzer import Analyzer, audit_analysis
from scripts.history import load_recent_repo_names
from scripts.index_data import render_index_data
from scripts.renderer import render_daily_report
from scripts.rss import render_rss_feed
from scripts.verify_report import verify_report

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
DAILY_DIR = DOCS_DIR / "daily"
# 首页在 Pages 构建期读取的日报索引（Jekyll 的 _data 目录不会发布到站点）
INDEX_PATH = DOCS_DIR / "_data" / "reports.json"

MAX_ANALYSIS_ATTEMPTS = 3
MAX_PIPELINE_ATTEMPTS = 3  # 生成失败后整体重跑次数（含首次）
PIPELINE_RETRY_BACKOFF = 30  # 重试基础间隔（秒），按尝试次数指数退避，等待上游瞬断（如 GitHub 504）恢复

# LLM 趋势总结失败时的兜底文本，必须 > 50 字符以通过 verify_report 校验
FALLBACK_TREND_SUMMARY = (
    "本期趋势总结未能自动生成，请直接查看下方项目详情，"
    "了解今日技术社区的核心亮点、技术方向和动态。"
    "每个条目都包含一句话摘要、核心功能、竞品对比和趋势信号。"
)


def get_report_date() -> date:
    if len(sys.argv) > 1:
        return date.fromisoformat(sys.argv[1])
    now = datetime.now(timezone.utc)
    return now.date()


def git_commit_and_push(report_date: date) -> None:
    report_path = DAILY_DIR / f"{report_date.isoformat()}.md"
    feed_path = DOCS_DIR / "feed.xml"

    # 身份来自配置层（CI 回退 GITHUB_ACTOR），未设置则沿用 runner 本地 git 身份
    if GIT_USER_NAME and GIT_USER_EMAIL:
        subprocess.run(
            ["git", "config", "user.name", GIT_USER_NAME],
            check=True, cwd=REPO_ROOT,
        )
        subprocess.run(
            ["git", "config", "user.email", GIT_USER_EMAIL],
            check=True, cwd=REPO_ROOT,
        )
    subprocess.run(
        ["git", "add", str(report_path), str(feed_path), str(INDEX_PATH)],
        check=True, cwd=REPO_ROOT,
    )
    result = subprocess.run(
        ["git", "diff", "--cached", "--quiet"],
        cwd=REPO_ROOT,
    )
    if result.returncode == 0:
        print("[auto-trend] No changes to commit, skipping.")
        return
    subprocess.run(
        ["git", "commit", "-m",
         f"report: daily trending analysis for {report_date.isoformat()}"],
        check=True, cwd=REPO_ROOT,
    )
    subprocess.run(
        ["git", "pull", "--rebase"],
        check=True, cwd=REPO_ROOT,
    )
    subprocess.run(["git", "push"], check=True, cwd=REPO_ROOT)


async def run_pipeline(report_date: date) -> None:
    print(f"[auto-trend] Starting pipeline for {report_date.isoformat()}")

    # 从已提交的日报恢复最近七天的仓库记录，无需额外状态文件。
    recent_repo_names = load_recent_repo_names(DAILY_DIR, report_date)
    print(f"[auto-trend] Loaded {len(recent_repo_names)} repos from recent reports")

    print("[auto-trend] Fetching trending repos...")
    repos = await fetch_trending_repos(limit=DAILY_REPO_LIMIT)
    print(f"[auto-trend] Fetched {len(repos)} repos")

    if not repos:
        print("[auto-trend] No repos found, aborting.")
        return

    print("[auto-trend] Fetching READMEs...")
    repos = await fetch_all_readmes(repos)

    print(f"[auto-trend] Analyzing {len(repos)} repos with LLM...")
    analyzer = Analyzer()
    analyses: dict[str, dict] = {}

    FALLBACK = {
        "summary": "",
        "highlights": [],
        "core_features": [],
        "use_cases": "",
        "competitive_comparison": "",
        "maturity": "",
        "trend_signal": "",
    }

    for item in repos:
        analysis = None
        for attempt in range(1, MAX_ANALYSIS_ATTEMPTS + 1):
            try:
                analysis = analyzer.analyze_repo(item)
                missing = audit_analysis(analysis)
                if not missing:
                    break
                print(
                    f"  [auto-trend] ⚠ {item['full_name']} "
                    f"attempt {attempt}: missing {missing}"
                )
            except Exception as e:
                print(
                    f"  [auto-trend] FAIL: {item['full_name']} "
                    f"attempt {attempt}: {e}"
                )

        if analysis is None:
            print(f"  [auto-trend] FAIL: {item['full_name']}: all attempts failed")
            analysis = {**FALLBACK, "summary": item.get("description", "")}
            analyses[item["full_name"]] = analysis
        else:
            analyses[item["full_name"]] = analysis
            print(f"  [auto-trend] OK: {item['full_name']}")

    print("[auto-trend] Generating trend summary...")
    try:
        trend_summary = analyzer.analyze_trends(list(analyses.values()))
        if not trend_summary or not trend_summary.strip():
            print("[auto-trend] Trend summary empty, using fallback")
            trend_summary = FALLBACK_TREND_SUMMARY
    except Exception as e:
        print(f"[auto-trend] Trend summary failed: {e}")
        trend_summary = FALLBACK_TREND_SUMMARY

    print("[auto-trend] Rendering report...")
    report_md = render_daily_report(
        report_date,
        repos,
        analyses,
        trend_summary,
        recent_repo_names=recent_repo_names,
    )
    report_path = DAILY_DIR / f"{report_date.isoformat()}.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_md, encoding="utf-8")
    print(f"[auto-trend] Report written to {report_path}")

    print("[auto-trend] Rendering RSS feed...")
    feed_xml = render_rss_feed(DAILY_DIR)
    feed_path = DOCS_DIR / "feed.xml"
    feed_path.write_text(feed_xml, encoding="utf-8")
    print(f"[auto-trend] RSS feed written to {feed_path}")

    print("[auto-trend] Rendering index data...")
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(render_index_data(DAILY_DIR), encoding="utf-8")
    print(f"[auto-trend] Index data written to {INDEX_PATH}")


def main():
    report_date = get_report_date()
    report_path = DAILY_DIR / f"{report_date.isoformat()}.md"

    for attempt in range(1, MAX_PIPELINE_ATTEMPTS + 1):
        print(f"\n[auto-trend] === Pipeline attempt {attempt}/{MAX_PIPELINE_ATTEMPTS} ===")
        try:
            asyncio.run(run_pipeline(report_date))
        except Exception as e:
            print(f"[auto-trend] FAIL: pipeline 运行时异常 (attempt {attempt}): {e}")
            if attempt < MAX_PIPELINE_ATTEMPTS:
                wait = PIPELINE_RETRY_BACKOFF * attempt
                print(f"[auto-trend] {wait}s 后重试（等待上游瞬断恢复）...")
                time.sleep(wait)
                continue
            print("[auto-trend] 已达最大重试次数，pipeline 持续崩溃")
            if os.environ.get("CI"):
                print("[auto-trend] pipeline 崩溃，跳过 commit/push")
            sys.exit(1)

        # 生成后验证：结构完整性校验，拦截 LLM 截断
        failures = verify_report(report_path)
        if not failures:
            print("[auto-trend] OK: 报告校验通过")
            if os.environ.get("CI"):
                print("[auto-trend] Committing and pushing...")
                git_commit_and_push(report_date)
            else:
                print("[auto-trend] Not in CI, skipping git commit/push.")
            return

        print(f"[auto-trend] FAIL: 报告校验失败 (attempt {attempt}):")
        for f in failures:
            print(f"  - {f}")

        if attempt < MAX_PIPELINE_ATTEMPTS:
            print("[auto-trend] 重跑生成流程...")
        else:
            print("[auto-trend] 已达最大重试次数，保留残缺报告（不 commit）")
            if os.environ.get("CI"):
                print("[auto-trend] 残缺报告未通过校验，跳过 commit/push")
            sys.exit(1)


if __name__ == "__main__":
    main()
