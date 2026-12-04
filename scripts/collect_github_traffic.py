#!/usr/bin/env python3
"""Collect public GitHub repository traffic and update the profile README.

Uses only the Python standard library. TRAFFIC_TOKEN must be a fine-grained
token with Administration: read access to each repository in repos.json.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from html import escape

ROOT = Path(__file__).resolve().parents[1]
REPOS_FILE = ROOT / "repos.json"
DATA_FILE = ROOT / "data" / "github-traffic.json"
README_FILE = ROOT / "README.md"
README_START = "<!-- GITHUB_TRAFFIC_START -->"
README_END = "<!-- GITHUB_TRAFFIC_END -->"
API_ROOT = "https://api.github.com"
API_VERSION = "2026-03-10"
TOKEN = os.environ.get("TRAFFIC_TOKEN", "").strip()


class GitHubApiError(RuntimeError):
    pass


def api_get(repository: str, endpoint: str) -> dict | list:
    encoded_repo = urllib.parse.quote(repository, safe="/")
    url = f"{API_ROOT}/repos/{encoded_repo}/traffic/{endpoint}"
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "raushan2015-github-traffic-collector",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise GitHubApiError(
            f"{repository} / {endpoint}: HTTP {error.code}: {detail[:500]}"
        ) from error
    except urllib.error.URLError as error:
        raise GitHubApiError(
            f"{repository} / {endpoint}: network error: {error.reason}"
        ) from error
    except json.JSONDecodeError as error:
        raise GitHubApiError(
            f"{repository} / {endpoint}: GitHub returned invalid JSON"
        ) from error


def load_database() -> dict:
    if not DATA_FILE.exists():
        return {
            "schema_version": 1,
            "source": "GitHub REST API repository traffic endpoints",
            "repositories": {},
        }

    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Invalid JSON in {DATA_FILE}: {error}") from error

    if not isinstance(data.get("repositories"), dict):
        raise RuntimeError("Traffic history has an unexpected format")
    return data


def update_repository(database: dict, repository: str, collected_at: datetime) -> None:
    request = urllib.request.Request(
        f"{API_ROOT}/repos/{urllib.parse.quote(repository, safe='/')}",
        headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": API_VERSION, "User-Agent": "raushan2015-traffic-collector"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        metadata = json.load(response)
    if metadata.get("private") is not False or metadata.get("visibility") != "public":
        raise GitHubApiError(f"Not a public repository: {repository}")
    views = api_get(repository, "views")
    clones = api_get(repository, "clones")
    referrers = api_get(repository, "popular/referrers")
    popular_paths = api_get(repository, "popular/paths")

    record = database["repositories"].setdefault(
        repository,
        {"daily": {}, "snapshots": {}},
    )

    # Refresh the overlapping 14-day window to capture late updates without
    # double-counting previously stored daily observations.
    for item in views.get("views", []):
        day = item["timestamp"][:10]
        daily = record["daily"].setdefault(day, {})
        daily["views"] = {
            "count": int(item.get("count", 0)),
            "uniques": int(item.get("uniques", 0)),
        }

    for item in clones.get("clones", []):
        day = item["timestamp"][:10]
        daily = record["daily"].setdefault(day, {})
        daily["clones"] = {
            "count": int(item.get("count", 0)),
            "uniques": int(item.get("uniques", 0)),
        }

    snapshot_date = collected_at.date().isoformat()
    record["snapshots"][snapshot_date] = {
        "collected_at": collected_at.isoformat(),
        "window": "GitHub's latest 14 days at collection time",
        "views": {
            "count": int(views.get("count", 0)),
            "uniques": int(views.get("uniques", 0)),
        },
        "clones": {
            "count": int(clones.get("count", 0)),
            "uniques": int(clones.get("uniques", 0)),
        },
        "referrers": referrers if isinstance(referrers, list) else [],
        "popular_paths": popular_paths if isinstance(popular_paths, list) else [],
    }


def number(value: int) -> str:
    return f"{value:,}"


def tracked_totals(record: dict) -> tuple[int, int, str]:
    daily = record.get("daily", {})
    views = sum(
        int(day.get("views", {}).get("count", 0))
        for day in daily.values()
    )
    clones = sum(
        int(day.get("clones", {}).get("count", 0))
        for day in daily.values()
    )
    dates = sorted(daily)
    return views, clones, dates[0] if dates else "pending"


def latest_snapshot(record: dict) -> tuple[str, dict | None]:
    snapshots = record.get("snapshots", {})
    if not snapshots:
        return "pending", None
    day = max(snapshots)
    return day, snapshots[day]


def render_readme_section(repositories: list[str], database: dict, collected_at: datetime) -> str:
    rows = []
    total_tracked_views = 0
    total_tracked_clones = 0
    total_14d_views = 0
    total_14d_clones = 0
    earliest_dates = []

    for repository in repositories:
        record = database["repositories"].get(repository, {})
        tracked_views, tracked_clones, tracked_since = tracked_totals(record)
        snapshot_date, snapshot = latest_snapshot(record)

        total_tracked_views += tracked_views
        total_tracked_clones += tracked_clones
        if tracked_since != "pending":
            earliest_dates.append(tracked_since)

        if snapshot:
            view_count = int(snapshot["views"]["count"])
            view_uniques = int(snapshot["views"]["uniques"])
            clone_count = int(snapshot["clones"]["count"])
            clone_uniques = int(snapshot["clones"]["uniques"])
            total_14d_views += view_count
            total_14d_clones += clone_count
            views_cell = f"{number(view_count)} ({number(view_uniques)})"
            clones_cell = f"{number(clone_count)} ({number(clone_uniques)})"
            sample_cell = snapshot_date
        else:
            views_cell = "Pending"
            clones_cell = "Pending"
            sample_cell = "—"

        short_name = repository.split("/", 1)[-1]
        rows.append(
            f"| [{short_name}](https://github.com/{repository}) "
            f"| {number(tracked_views)} | {number(tracked_clones)} "
            f"| {views_cell} | {clones_cell} | {sample_cell} |"
        )

    tracked_since = min(earliest_dates) if earliest_dates else "not collected yet"
    table = "\n".join(rows)

    body = f"""## Public GitHub repository traffic

Aggregated traffic for my public repositories, collected automatically from GitHub's official Traffic API.

![Daily public repository traffic analytics](assets/traffic-dashboard.svg)

| Monitoring summary | Value |
|---|---:|
| Public repositories configured | {len(repositories)} |
| Tracked view events | **{number(total_tracked_views)}** |
| Tracked clone events | **{number(total_tracked_clones)}** |
| Latest 14-day view events across repositories | {number(total_14d_views)} |
| Latest 14-day clone events across repositories | {number(total_14d_clones)} |
| Tracking began | {tracked_since} |
| Last successful collection run | {collected_at.strftime("%Y-%m-%d %H:%M UTC")} |

| Public repository | Tracked views | Tracked clones | Latest 14-day views (unique) | Latest 14-day clones (unique) | Sampled (UTC) |
|---|---:|---:|---:|---:|---:|
{table}

*Tracked totals are sums of saved daily events since monitoring began; they are not GitHub lifetime totals. The latest 14-day columns show GitHub's rolling window at the most recent successful collection for each repository. Unique counts are repository/window-level figures and must not be added across days or repositories to infer distinct people.*

**Data and implementation:** [Historical traffic JSON](data/github-traffic.json) · [Collector source](scripts/collect_github_traffic.py) · [Setup instructions](docs/github-traffic.md)
"""
    return body.strip()



def render_dashboard(repositories: list[str], database: dict, collected_at: datetime) -> str:
    """Render a dependency-free, terminal-style SVG using saved public data."""
    records = database["repositories"]
    days = [(collected_at.date() - timedelta(days=i)).isoformat() for i in range(30, 0, -1)]
    def daily(day, metric):
        samples = [records.get(repo, {}).get("daily", {}).get(day, {}).get(metric)
                   for repo in repositories]
        known = [s for s in samples if s is not None]
        return sum(int(s["count"]) for s in known) if known else None
    views = [daily(d, "views") for d in days]
    clones = [daily(d, "clones") for d in days]
    scale = max([1] + [v for v in views + clones if v is not None])
    totals = [tracked_totals(records.get(repo, {})) for repo in repositories]
    height = 370 + 26 * len(repositories)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="985" height="{height}" viewBox="0 0 985 {height}">',
           '<rect width="985" height="100%" rx="15" fill="#161b22"/>',
           '<g font-family="Consolas, Menlo, monospace" fill="#c9d1d9">']
    def text(x, y, value, size=14, color="#c9d1d9"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}">{escape(str(value))}</text>')
    text(28, 34, "raushan@github:~$ traffic --last 30d", 20, "#ffa657")
    text(28, 62, f"Tracked views: {sum(t[0] for t in totals):,}   |   Tracked clones: {sum(t[1] for t in totals):,}", 17, "#a5d6ff")
    text(28, 87, f"Public repositories: {len(repositories)}   |   Updated {collected_at:%Y-%m-%d %H:%M} UTC")
    text(28, 114, "Daily events (UTC, last 30 completed days)", 15)
    text(690, 114, "Views", 14, "#a5d6ff")
    text(780, 114, "Clones", 14, "#ffa657")
    for k in range(5):
        y = 250 - k * 28
        out.append(f'<path d="M 70 {y} H 950" stroke="#30363d"/>')
        text(12, y + 4, f"{scale*k/4:.0f}", 11)
    for i, (v, c) in enumerate(zip(views, clones)):
        x = 76 + i * 29
        for offset, value, color in [(0, v, "#a5d6ff"), (12, c, "#ffa657")]:
            if value is None:
                out.append(f'<path d="M {x+offset} 250 h 9" stroke="#616e7f" stroke-dasharray="2 2"/>')
            else:
                h = 112 * value / scale
                out.append(f'<rect x="{x+offset}" y="{250-h:.2f}" width="10" height="{h:.2f}" rx="2" fill="{color}"><title>{days[i]}: {value}</title></rect>')
        if i % 5 == 0 or i == 29:
            text(x, 270, days[i][5:], 10)
    text(28, 292, "Dashed marks = missing samples; daily totals may have partial repository coverage.", 12, "#8b949e")
    text(28, 322, "REPOSITORY", 14, "#ffa657")
    text(475, 322, "TRACKED VIEWS", 14, "#ffa657")
    text(690, 322, "TRACKED CLONES", 14, "#ffa657")
    for i, (repo, total) in enumerate(sorted(zip(repositories, totals), key=lambda pair: pair[1][0], reverse=True)):
        y = 348 + 26*i
        text(28, y, repo.split("/", 1)[-1])
        text(475, y, f"{total[0]:,}" if total[2] != "pending" else "Pending", 14, "#a5d6ff")
        text(690, y, f"{total[1]:,}" if total[2] != "pending" else "Pending", 14, "#ffa657")
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


def update_readme(section: str) -> None:
    if not README_FILE.exists():
        raise RuntimeError("README.md is missing")

    readme = README_FILE.read_text(encoding="utf-8")
    start = readme.find(README_START)
    end = readme.find(README_END)

    if start < 0 or end < 0 or end < start:
        raise RuntimeError("README traffic markers are missing. Refusing to rewrite README.")

    replacement = README_START + "\n\n" + section + "\n\n" + README_END
    updated = readme[:start] + replacement + readme[end + len(README_END):]
    if updated != readme:
        README_FILE.write_text(updated, encoding="utf-8")


def atomic_write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as temporary:
        json.dump(data, temporary, ensure_ascii=False, indent=2)
        temporary.write("\n")
        temp_name = temporary.name
    Path(temp_name).replace(path)


def main() -> int:
    if not TOKEN:
        print("ERROR: TRAFFIC_TOKEN is missing. Add it as an Actions secret.", file=sys.stderr)
        return 1
    if not REPOS_FILE.exists():
        print(f"ERROR: Missing repository list: {REPOS_FILE}", file=sys.stderr)
        return 1

    repositories = json.loads(REPOS_FILE.read_text(encoding="utf-8"))
    if not isinstance(repositories, list) or not repositories:
        print("ERROR: repos.json must contain a non-empty JSON array.", file=sys.stderr)
        return 1

    collected_at = datetime.now(timezone.utc)
    database = load_database()
    successful = 0
    failures = []

    for repository in repositories:
        if not isinstance(repository, str) or "/" not in repository:
            failures.append(f"Invalid repository entry: {repository!r}")
            continue

        print(f"Collecting {repository} ...")
        try:
            update_repository(database, repository, collected_at)
            successful += 1
            snapshot = database["repositories"][repository]["snapshots"][
                collected_at.date().isoformat()
            ]
            print(f"  views={snapshot['views']['count']} clones={snapshot['clones']['count']}")
        except Exception as error:
            failures.append(str(error))
            print(f"  WARNING: {error}", file=sys.stderr)

    if failures or successful == 0:
        print("ERROR: Collection incomplete; no files were updated. Check repository visibility and token access.", file=sys.stderr)
        return 1

    database["last_collected_at"] = collected_at.isoformat()
    database["repositories_configured"] = repositories
    atomic_write_json(DATA_FILE, database)
    (ROOT / "assets" / "traffic-dashboard.svg").write_text(render_dashboard(repositories, database, collected_at), encoding="utf-8")
    update_readme(render_readme_section(repositories, database, collected_at))

    print(f"\nCollected {successful}/{len(repositories)} repositories.")
    if failures:
        print(f"WARNING: {len(failures)} repositories could not be collected:")
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
