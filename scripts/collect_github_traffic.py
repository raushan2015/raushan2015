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
from datetime import datetime, timezone
from pathlib import Path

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


class RepositoryBlockedError(GitHubApiError):
    pass


class RepositoryUnavailableError(GitHubApiError):
    pass


def api_get(repository: str, endpoint: str = "") -> dict | list:
    encoded_repo = urllib.parse.quote(repository, safe="/")
    url = f"{API_ROOT}/repos/{encoded_repo}"
    if endpoint:
        url += f"/traffic/{endpoint}"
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
        if error.code == 451:
            raise RepositoryBlockedError(f"GitHub blocked access to {repository} (HTTP 451)") from error
        if error.code == 404 and not endpoint:
            raise RepositoryUnavailableError(f"GitHub cannot find or access {repository} (HTTP 404)") from error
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
    fresh_count = 0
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
            if snapshot.get("collected_at") == collected_at.isoformat():
                total_14d_views += view_count
                total_14d_clones += clone_count
                fresh_count += 1
            views_cell = f"{number(view_count)} ({number(view_uniques)})"
            clones_cell = f"{number(clone_count)} ({number(clone_uniques)})"
            sample_cell = snapshot_date
        else:
            views_cell = "Pending"
            clones_cell = "Pending"
            sample_cell = "—"

        short_name = repository.split("/", 1)[-1]
        tracked_views_cell = number(tracked_views) if tracked_since != "pending" else "Pending"
        tracked_clones_cell = number(tracked_clones) if tracked_since != "pending" else "Pending"
        rows.append(
            f"| [{short_name}](https://github.com/{repository}) "
            f"| {tracked_views_cell} | {tracked_clones_cell} "
            f"| {views_cell} | {clones_cell} | {sample_cell} |"
        )

    tracked_since = min(earliest_dates) if earliest_dates else "not collected yet"
    table = "\n".join(rows)

    body = f"""## Public GitHub repository traffic

Aggregated traffic for my public repositories, collected automatically from GitHub's official Traffic API.

| Monitoring summary | Value |
|---|---:|
| Public repositories verified | {len(repositories)} |
| Repositories updated this run | {fresh_count}/{len(repositories)} |
| Tracked view events | **{number(total_tracked_views)}** |
| Tracked clone events | **{number(total_tracked_clones)}** |
| 14-day view events (updated repositories) | {number(total_14d_views)} |
| 14-day clone events (updated repositories) | {number(total_14d_clones)} |
| Tracking began | {tracked_since} |
| Last successful collection run | {collected_at.strftime("%Y-%m-%d %H:%M UTC")} |

| Public repository | Tracked views | Tracked clones | Latest 14-day views (unique) | Latest 14-day clones (unique) | Sampled (UTC) |
|---|---:|---:|---:|---:|---:|
{table}

*Tracked totals are sums of saved daily events since monitoring began; they are not GitHub lifetime totals. The latest 14-day columns show GitHub's rolling window at the most recent successful collection for each repository. Summary 14-day totals and card totals include only repositories refreshed in this run; stale rows retain their previous sample dates. Unique counts are repository/window-level figures and must not be added across days or repositories to infer distinct people.*

**Data and implementation:** [Historical traffic JSON](data/github-traffic.json) · [Collector source](scripts/collect_github_traffic.py) · [Setup instructions](docs/github-traffic.md)
"""
    return body.strip()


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

    if len(set(repositories)) != len(repositories) or any(
        not isinstance(repo, str) or not repo.startswith("raushan2015/")
        for repo in repositories
    ):
        raise RuntimeError("Expected unique raushan2015 repository names")

    # Fail closed if visibility cannot be verified; never fetch private traffic.
    public_repositories = []
    for repository in repositories:
        try:
            metadata = api_get(repository)
        except (RepositoryBlockedError, RepositoryUnavailableError) as error:
            print(f"Skipping repository: {error}", file=sys.stderr)
            continue
        if metadata.get("private") is False and metadata.get("visibility") == "public":
            public_repositories.append(repository)
        else:
            print(f"Skipping non-public repository: {repository}", file=sys.stderr)
    repositories = public_repositories

    collected_at = datetime.now(timezone.utc)
    database = load_database()
    database["repositories"] = {
        name: record for name, record in database["repositories"].items()
        if name in repositories
    }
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

    if successful == 0:
        print("ERROR: No repository traffic was collected; no files were updated.", file=sys.stderr)
        return 1

    database["last_collected_at"] = collected_at.isoformat()
    database["repositories_configured"] = repositories
    atomic_write_json(DATA_FILE, database)
    update_readme(render_readme_section(repositories, database, collected_at))

    print(f"\nCollected {successful}/{len(repositories)} repositories.")
    if failures:
        print(f"WARNING: {len(failures)} repositories could not be collected:")
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
