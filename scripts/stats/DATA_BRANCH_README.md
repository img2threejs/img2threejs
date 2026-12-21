# img2threejs download stats

Written once a day by `.github/workflows/download-stats.yml` on `main`. Do not edit by hand.

| File | What it holds |
| --- | --- |
| `daily.csv` | One row per UTC day: npm downloads, git clones (and unique cloners), page views (and unique visitors), plus a snapshot of release asset downloads, stars and forks on the day the run happened. |
| `summary.json` | All-time totals of each daily column and the first day each one was recorded. |
| `badge-npm.json`, `badge-clones.json` | [shields.io endpoint](https://shields.io/badges/endpoint-badge) badges. |

How to read the numbers:

- **npm downloads** are complete from the package's first publish, because npm keeps daily history.
- **Clones and views** start on the first day this workflow ran: GitHub keeps only the last 14 days,
  so earlier days are gone for good. The installer (`npx img2threejs install`) fetches the release
  with git, so one install probably shows up in both columns. They are never added together.
- **Unique cloners** are unique per day. Summing them over many days counts a returning person
  again, so treat that total as an upper bound.
- **Release asset downloads** count only files attached to a GitHub release. GitHub does not count
  the automatic "Source code" archives.
