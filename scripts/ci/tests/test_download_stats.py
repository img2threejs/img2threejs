import csv
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "stats"))
import download_stats as ds  # noqa: E402


def fake_api(npm_days, clones, views):
    def get_json(url, token=None):
        if "/downloads/range/" in url:
            start, end = url.split("/downloads/range/")[1].split("/")[0].split(":")
            days = [d for d in npm_days if start <= d["day"] <= end]
            return {"downloads": days}
        if url.endswith("/traffic/clones?per=day"):
            return {"clones": clones}
        if url.endswith("/traffic/views?per=day"):
            return {"views": views}
        if "/releases" in url:
            return [{"assets": [{"download_count": 3}, {"download_count": 4}]}]
        return {"stargazers_count": 100, "forks_count": 7}

    return get_json


class DownloadStatsTest(unittest.TestCase):
    def run_main(self, out, today, api):
        class FixedDate(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return cls.combine(today, dt.time(1, 0), tzinfo=dt.timezone.utc)

        env = {"STATS_TOKEN": "t", "GITHUB_REPOSITORY": "o/r"}
        with mock.patch.object(ds, "get_json", api), mock.patch.object(ds.dt, "datetime", FixedDate), \
                mock.patch.dict(ds.os.environ, env, clear=False):
            return ds.main(["--out", str(out), "--npm-since", "2026-12-01"])

    def test_upsert_is_idempotent_and_totals_sum_days(self):
        npm = [{"day": "2026-12-01", "downloads": 10}, {"day": "2026-12-02", "downloads": 5}]
        clones = [{"timestamp": "2026-12-02T00:00:00Z", "count": 20, "uniques": 4}]
        views = [{"timestamp": "2026-12-02T00:00:00Z", "count": 50, "uniques": 9}]
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            for _ in range(2):  # a second run on the same day must not double anything
                self.assertEqual(self.run_main(out, dt.date(2026, 12, 3), fake_api(npm, clones, views)), 0)
            summary = json.loads((out / "summary.json").read_text())
            self.assertEqual(summary["totals"]["npm_downloads"], 15)
            self.assertEqual(summary["totals"]["clones"], 20)
            self.assertEqual(summary["latest"]["release_asset_downloads"], 7)
            self.assertEqual(summary["latest"]["stars"], 100)
            with (out / "daily.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([r["date"] for r in rows], ["2026-12-01", "2026-12-02", "2026-12-03"])
            badge = json.loads((out / "badge-clones.json").read_text())
            self.assertEqual(badge["message"], "20")

    def test_old_traffic_days_survive_after_github_drops_them(self):
        npm = []
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            first = [{"timestamp": "2026-12-01T00:00:00Z", "count": 8, "uniques": 2}]
            self.run_main(out, dt.date(2026, 12, 2), fake_api(npm, first, []))
            later = [{"timestamp": "2026-12-20T00:00:00Z", "count": 3, "uniques": 1}]
            self.run_main(out, dt.date(2026, 12, 21), fake_api(npm, later, []))
            summary = json.loads((out / "summary.json").read_text())
            self.assertEqual(summary["totals"]["clones"], 11)
            self.assertEqual(summary["tracked_since"]["clones"], "2026-12-01")

    def test_one_failing_source_keeps_the_others(self):
        def api(url, token=None):
            if "/downloads/range/" in url:
                raise OSError("npm down")
            return fake_api([], [{"timestamp": "2026-12-02T00:00:00Z", "count": 5, "uniques": 1}], [])(url, token)

        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            self.assertEqual(self.run_main(out, dt.date(2026, 12, 3), api), 0)
            summary = json.loads((out / "summary.json").read_text())
            self.assertEqual(summary["totals"]["clones"], 5)
            self.assertEqual(summary["totals"]["npm_downloads"], 0)

    def test_compact(self):
        self.assertEqual(ds.compact(999), "999")
        self.assertEqual(ds.compact(14128), "14.1k")
        self.assertEqual(ds.compact(2_000_000), "2M")


if __name__ == "__main__":
    unittest.main()
