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
traffic section in the profile [README.md](../README.md), plus both existing terminal-style SVG cards. The card shows 14-day views/clones for repositories updated in the latest run, tracked cumulative view/clone events, coverage and the UTC sample date. The daily server run also fetches the repository, star, commit and follower counts from GitHub and publishes them in both cards. The optional manual Actions run refreshes traffic and keeps the most recent server-published profile counts. Visibility is checked before querying any traffic endpoint; historical data previously published in Git history cannot be made private retroactively.

## Daily run on the server

The server's `raushan2015-traffic.timer` starts collection at 13:20 Japan
time (04:20 UTC) each day. It catches up after downtime. The service uses
the server's GitHub CLI login to read traffic, refresh the README and both
cards in a temporary checkout, and push the generated files to `main`.
GitHub-blocked repositories (HTTP 451) are skipped during visibility checks.

Run `systemctl start raushan2015-traffic.service` for an immediate refresh.
Use `journalctl -u raushan2015-traffic.service` for logs and
`systemctl list-timers raushan2015-traffic.timer` for the next run.
The service uses copies of the collector and card scripts installed in
`/usr/local/lib/raushan2015-traffic/`. Refresh those copies after editing the scripts.

## Optional manual run on GitHub Actions

Create a fine-grained personal access token owned by `raushan2015`:

1. Open https://github.com/settings/personal-access-tokens/new.
2. Choose the `raushan2015` resource owner.
3. Select only the public repositories listed in `repos.json`.
4. Grant **Repository permissions → Administration → Read-only**.
5. Create the token.
6. In this profile repository, open **Settings → Secrets and variables → Actions**.
7. Add a repository secret named `TRAFFIC_TOKEN` containing the token value.

The token is used only by the collector to read traffic endpoints. It is not
written to the repository or exposed to the public. The workflow's built-in
`GITHUB_TOKEN` has `contents: write` permission to commit the generated
history and updated README.

After setting the secret:

1. Open the repository's **Actions** tab.
2. Select **Collect GitHub Traffic**.
3. Choose **Run workflow**.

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
