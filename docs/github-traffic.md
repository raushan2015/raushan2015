# GitHub traffic collector

This repository periodically collects GitHub's official traffic metrics for the
public repositories listed in [repos.json](../repos.json).

## What it collects

- Daily repository views and Git clones.
- GitHub's unique-viewer and unique-cloner figures for each day.
- Rolling 14-day totals returned by GitHub at collection time.
- Top referring sites and popular repository paths.

The collector stores daily observations in
[data/github-traffic.json](../data/github-traffic.json) and updates the
traffic section in the profile [README.md](../README.md), plus both existing terminal-style SVG cards. The card shows 14-day views/clones for repositories updated in the latest run, tracked cumulative view/clone events, coverage and the UTC sample date. The daily server run also fetches the repository, star, commit and follower counts from GitHub and publishes them in both cards. Visibility is checked before querying any traffic endpoint; historical data previously published in Git history cannot be made private retroactively.

## Daily run on the server

The server's `raushan2015-traffic.timer` starts collection at 13:20 Japan
time (04:20 UTC) each day. It catches up after downtime. The service uses
the server's GitHub CLI login to read traffic, refresh the README and both
cards in a temporary checkout, and push the generated files to `main`.
Repositories that GitHub blocks (HTTP 451) or cannot find or access (HTTP 404)
are skipped during visibility checks. Their traffic is not queried or included
in the newly published report until they can be verified as public again. Other
visibility-check errors, including authentication and network errors, fail the
run so that they remain visible in the service logs.

Run `systemctl start raushan2015-traffic.service` for an immediate refresh.
Use `journalctl -u raushan2015-traffic.service` for logs and
`systemctl list-timers raushan2015-traffic.timer` for the next run.
The service uses copies of the collector and card scripts installed in
`/usr/local/lib/raushan2015-traffic/`. Refresh those copies after editing the scripts.

## Manual refresh from GitHub

Open **Actions → Collect GitHub Traffic → Run workflow** and select `main`.
The server checks for in-progress dispatches every two minutes, runs the same
full refresh as the daily timer, and links the published commit to the run ID
and attempt. The workflow checks for that commit and links it in the run summary.
Both triggers use the GitHub login on the server.

The server runs the installed copy of [the refresh script](../server/run).
Its [systemd units](../server/) manage the daily schedule and manual requests.

## Important limitations

- GitHub's traffic endpoints return only the most recent 14 days. The collector
  must run daily to preserve each day's figures before they roll out of the API.
- The first successful run can backfill only the days still available from
  GitHub. It cannot recover older traffic.
- "Tracked views" and "tracked clones" are sums of saved daily event counts
  since collection began, not GitHub lifetime totals before monitoring.
- Unique visitor/cloner values are not identities and cannot be deduplicated
  across separate days or repositories.
- Referrers and popular paths are snapshots of GitHub's rolling 14-day reports,
  not cumulative lifetime totals.
- Only public repositories are listed, so private project names and activity
  are not included in the public profile report.
