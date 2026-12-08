#!/usr/bin/env python3
"""Check whether watched repositories appear on GitHub Trending or Trendshift.

Uses only the Python standard library so it runs without extra dependencies in
GitHub Actions or on a local server.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOS_FILE = ROOT / "repos.json"
DEFAULT_OWNER = "raushan2015"
PINNED_REPOS = [
    "raushan2015/servix",
    "raushan2015/Pocket-Diary",
]
CORE_LANGUAGES = ["typescript", "python", "javascript"]
USER_AGENT = "Mozilla/5.0 (compatible; raushan2015-trending-checker/1.0)"
API_ROOT = "https://api.github.com"


@dataclass(frozen=True)
class TrendingHit:
    repo: str
    source: str
    rank: int
    url: str


def http_get(url: str, headers: dict[str, str] | None = None, timeout: int = 25) -> str:
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def github_api(
    path: str,
    token: str = "",
    method: str = "GET",
    payload: dict | None = None,
) -> dict | list:
    url = f"{API_ROOT}{path}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=25) as resp:
        body = resp.read().decode("utf-8")
        return json.loads(body) if body else {}


def fetch_public_repos_and_languages(owner: str, token: str) -> tuple[list[str], set[str]]:
    repos: list[str] = []
    languages: set[str] = set()
    try:
        items = github_api(f"/users/{urllib.parse.quote(owner)}/repos?type=public&per_page=100", token)
        if isinstance(items, list):
            for item in items:
                full_name = item.get("full_name")
                if full_name and not item.get("archived"):
                    repos.append(full_name)
                lang = item.get("language")
                if lang:
                    languages.add(normalize_trending_language(lang))
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError) as exc:
        print(f"Warning: could not list public repos for {owner}: {exc}", file=sys.stderr)
    return repos, languages


def normalize_trending_language(lang: str) -> str:
    cleaned = lang.strip().lower().replace(" ", "-")
    return urllib.parse.quote(cleaned, safe="-")


def resolve_watchlist(token: str) -> tuple[list[str], list[str]]:
    override = os.environ.get("WATCH_REPOS", "").strip()
    public_repos, discovered_langs = fetch_public_repos_and_languages(DEFAULT_OWNER, token)

    if override:
        raw_list = [item.strip() for item in re.split(r"[\s,]+", override) if item.strip()]
    else:
        raw_list = list(PINNED_REPOS)
        if REPOS_FILE.exists():
            try:
                configured = json.loads(REPOS_FILE.read_text(encoding="utf-8"))
                if isinstance(configured, list):
                    raw_list.extend(str(item).strip() for item in configured if str(item).strip())
            except (OSError, json.JSONDecodeError) as exc:
                print(f"Warning: failed to read {REPOS_FILE}: {exc}", file=sys.stderr)
        raw_list.extend(public_repos)

    seen: set[str] = set()
    repos: list[str] = []
    for repo in raw_list:
        key = repo.lower()
        if "/" in repo and key not in seen:
            seen.add(key)
            repos.append(repo)

    lang_set = set(CORE_LANGUAGES) | discovered_langs
    languages = [""] + sorted(l for l in lang_set if l)
    return repos, languages


def parse_github_trending(html: str) -> list[str]:
    rows = re.findall(r'<article[^>]*class="[^"]*Box-row[^"]*"[^>]*>(.*?)</article>', html, re.S)
    repos: list[str] = []
    for row in rows:
        match = re.search(r'<h2[^>]*>.*?<a[^>]*href="/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)"', row, re.S)
        if match:
            repos.append(match.group(1))
    return repos


def parse_trendshift_root(html: str) -> list[str]:
    repos: list[str] = []
    seen: set[str] = set()
    for match in re.finditer(r"https?://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", html):
        slug = match.group(1).rstrip("/\\")
        key = slug.lower()
        if key not in seen:
            seen.add(key)
            repos.append(slug)
    return repos


def check_all_feeds(repos: list[str], languages: list[str]) -> tuple[list[TrendingHit], list[str]]:
    targets = {repo.lower(): repo for repo in repos}
    hits: list[TrendingHit] = []
    warnings: list[str] = []
    success_count = 0

    for period in ("daily", "weekly"):
        for lang in languages:
            path = f"/{lang}" if lang else ""
            url = f"https://github.com/trending{path}?since={period}"
            label = f"GitHub Trending ({lang or 'All languages'}, {period})"
            try:
                ranked = parse_github_trending(http_get(url))
                success_count += 1
            except (urllib.error.URLError, urllib.error.HTTPError) as exc:
                warnings.append(f"{label}: {exc}")
                continue
            for idx, slug in enumerate(ranked, 1):
                matched = targets.get(slug.lower())
                if matched:
                    hits.append(TrendingHit(repo=matched, source=label, rank=idx, url=url))

    trendshift_url = "https://trendshift.io/"
    try:
        ranked = parse_trendshift_root(http_get(trendshift_url))
        success_count += 1
        for idx, slug in enumerate(ranked, 1):
            matched = targets.get(slug.lower())
            if matched:
                hits.append(TrendingHit(repo=matched, source="Trendshift (featured)", rank=idx, url=trendshift_url))
    except (urllib.error.URLError, urllib.error.HTTPError) as exc:
        warnings.append(f"Trendshift: {exc}")

    if success_count == 0:
        raise RuntimeError(f"All trending feeds failed: {'; '.join(warnings)}")

    return hits, warnings


def ensure_issue_alert(repo: str, repo_hits: list[TrendingHit], today: str, gh_repo: str, token: str) -> str | None:
    marker = f"<!-- trending-alert:{repo.lower()}:{today} -->"
    try:
        existing = github_api(f"/repos/{gh_repo}/issues?state=all&per_page=50", token)
        if isinstance(existing, list):
            for issue in existing:
                if marker in (issue.get("body") or ""):
                    return None
    except (urllib.error.URLError, urllib.error.HTTPError) as exc:
        print(f"Warning: could not check existing issues: {exc}", file=sys.stderr)

    best = min(repo_hits, key=lambda item: item.rank)
    title = f"Trending alert: {repo} (#{best.rank} on {best.source})"
    lines = [
        f"`{repo}` appeared on trending feeds on **{today} (UTC)**:",
        "",
        "| Source | Rank | Link |",
        "|---|---|---|",
    ]
    for hit in sorted(repo_hits, key=lambda item: (item.rank, item.source)):
        lines.append(f"| {hit.source} | #{hit.rank} | {hit.url} |")
    lines.extend([
        "",
        f"- Repository: https://github.com/{repo}",
        f"- Star History: https://star-history.com/#{repo}&Date",
        f"- Traffic insights: https://github.com/{repo}/graphs/traffic",
        "",
        marker,
    ])
    created = github_api(
        f"/repos/{gh_repo}/issues",
        token,
        method="POST",
        payload={"title": title, "body": "\n".join(lines)},
    )
    return created.get("html_url") if isinstance(created, dict) else None


def send_telegram_alert(hits: list[TrendingHit], today: str) -> bool:
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not (bot_token and chat_id):
        return False
    lines = [f"GitHub Trending Alert ({today} UTC):"]
    for hit in sorted(hits, key=lambda item: (item.repo.lower(), item.rank)):
        lines.append(f"- {hit.repo}: #{hit.rank} on {hit.source} ({hit.url})")
    payload = urllib.parse.urlencode({"chat_id": chat_id, "text": "\n".join(lines)}).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        data=payload,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20):
        return True


def build_summary(repos: list[str], languages: list[str], hits: list[TrendingHit], warnings: list[str], today: str) -> str:
    lang_display = ", ".join(lang or "all" for lang in languages)
    lines = [
        f"## Trending Check ({today} UTC)",
        "",
        f"- Checked **{len(repos)}** repositories across GitHub Trending (`{lang_display}`, daily & weekly) and Trendshift.",
        f"- Watched repositories: {', '.join(f'`{r}`' for r in repos)}",
        "",
    ]
    if hits:
        lines.extend([
            "### Matches found",
            "",
            "| Repository | Source | Rank | Link |",
            "|---|---|---|---|",
        ])
        for hit in sorted(hits, key=lambda item: (item.repo.lower(), item.rank, item.source)):
            lines.append(f"| `{hit.repo}` | {hit.source} | #{hit.rank} | {hit.url} |")
        lines.append("")
    else:
        lines.append("No watched repositories appeared in GitHub Trending or Trendshift today.")
        lines.append("")

    if warnings:
        lines.append("### Warnings")
        lines.extend(f"- {w}" for w in warnings)
        lines.append("")

    return "\n".join(lines)


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    gh_repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    dry_run = os.environ.get("DRY_RUN", "").strip() == "1"
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    repos, languages = resolve_watchlist(token)
    hits, warnings = check_all_feeds(repos, languages)
    summary = build_summary(repos, languages, hits, warnings, today)
    print(summary)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write(summary + "\n")

    if hits and not dry_run:
        by_repo: dict[str, list[TrendingHit]] = {}
        for hit in hits:
            by_repo.setdefault(hit.repo, []).append(hit)
        if token and gh_repo:
            for repo_name, repo_hits in by_repo.items():
                issue_url = ensure_issue_alert(repo_name, repo_hits, today, gh_repo, token)
                if issue_url:
                    print(f"Created issue alert: {issue_url}")
        try:
            if send_telegram_alert(hits, today):
                print("Sent Telegram trending alert.")
        except (urllib.error.URLError, urllib.error.HTTPError) as exc:
            print(f"Warning: Telegram alert failed: {exc}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
