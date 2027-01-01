"""Checks for the reference job. They do not call the network.

The real data/ folder is left alone: each check uses a temporary folder. The
API is replaced by a list of scripted answers, and waits are recorded instead
of slept, so everything finishes at once.

Run from the repo root:

    python tests/check_reference_job.py
"""

import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingest"))

import ingest_reference as job  # noqa: E402
from requests import Response  # noqa: E402
from requests.exceptions import ConnectionError, Timeout  # noqa: E402


def body(rows: int) -> bytes:
    # The odd spacing shows that the bytes are saved untouched.
    return json.dumps({"items": [{"n": i} for i in range(rows)]}, indent=3).encode()


def answer(status: int, content: bytes = b"") -> Response:
    response = Response()
    response.status_code = status
    response._content = content
    return response


def page(rows: int) -> Response:
    return answer(200, body(rows))


class ReferenceJobChecks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.answers = {"stations": [], "measures": []}
        self.calls = []
        self.sleeps = []
        for patch in (
            mock.patch.object(job, "DATA_ROOT", self.root),
            mock.patch.object(job, "PAGE_SIZE", 3),
            mock.patch.object(job.time, "sleep", self.sleeps.append),
            mock.patch.object(job.requests, "get", self.fake_get),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def fake_get(self, url, params, headers, timeout):
        name = url.rsplit("/", 1)[1]
        self.assertIn("ea-river-pipeline/0.1", headers["User-Agent"])
        self.assertTrue(timeout)
        self.calls.append((name, params["_offset"]))
        result = self.answers[name].pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def final_files(self, name):
        return sorted((self.root / "raw" / name).glob("fetched_date=*/*"))

    def log(self, name):
        lines = job.log_path().read_text(encoding="utf-8").splitlines()
        return [r for r in map(json.loads, lines) if r["list"] == name]

    def assert_nothing_left(self, name):
        self.assertEqual(list((self.root / "raw").glob(f"{name}/*")), [])
        self.assertFalse(job.temp_folder(name).exists())

    def retry_waits(self):
        return [s for s in self.sleeps if s in job.RETRY_WAITS_SECONDS]

    def test_clean_start_saves_raw_pages_until_a_short_page(self):
        self.answers = {"stations": [page(3), page(3), page(1)], "measures": [page(2)]}
        self.assertEqual(job.main(), 0)
        files = self.final_files("stations")
        self.assertEqual(
            [f.name for f in files],
            ["page-0000.json.gz", "page-0001.json.gz", "page-0002.json.gz"],
        )
        self.assertEqual([c[1] for c in self.calls if c[0] == "stations"], [0, 3, 6])
        self.assertEqual(gzip.decompress(files[2].read_bytes()), body(1))
        self.assertEqual(len(self.final_files("measures")), 1)
        self.assertEqual(self.log("stations")[0]["rows"], 7)
        self.assertFalse(job.temp_folder("stations").exists())

    def test_an_empty_page_is_also_the_last_page(self):
        self.answers = {"stations": [page(3), page(0)], "measures": [page(1)]}
        self.assertEqual(job.main(), 0)
        self.assertEqual(len(self.final_files("stations")), 2)

    def test_second_run_the_same_day_does_nothing(self):
        self.answers = {"stations": [page(1)], "measures": [page(1)]}
        self.assertEqual(job.main(), 0)
        before = [(f, f.stat().st_mtime_ns) for f in self.root.glob("raw/**/*.gz")]
        self.calls.clear()
        self.assertEqual(job.main(), 0)
        self.assertEqual(self.calls, [])
        after = [(f, f.stat().st_mtime_ns) for f in self.root.glob("raw/**/*.gz")]
        self.assertEqual(before, after)
        self.assertEqual(
            [r["action"] for r in self.log("stations")], ["saved", "already_saved"]
        )

    def check_middle_page_gives_up(self, make_error, expected_text):
        self.answers = {
            "stations": [page(3)] + [make_error() for _ in range(4)],
            "measures": [page(1)],
        }
        self.assertEqual(job.main(), 1)
        self.assertEqual(self.retry_waits(), [10, 30, 90])
        self.assert_nothing_left("stations")
        record = self.log("stations")[0]
        self.assertFalse(record["success"])
        self.assertIn("page 1", record["error"])
        self.assertIn(expected_text, record["error"])
        # The other list keeps its copy.
        self.assertEqual(len(self.final_files("measures")), 1)

    def test_timeout_on_a_middle_page(self):
        self.check_middle_page_gives_up(lambda: Timeout("timed out"), "timed out")

    def test_5xx_on_a_middle_page(self):
        self.check_middle_page_gives_up(lambda: answer(503), "503")

    def test_4xx_on_a_middle_page_is_not_retried(self):
        self.answers = {"stations": [page(3), answer(400)], "measures": [page(1)]}
        self.assertEqual(job.main(), 1)
        self.assertEqual(self.retry_waits(), [])
        self.assertEqual([c[1] for c in self.calls if c[0] == "stations"], [0, 3])
        self.assert_nothing_left("stations")
        self.assertIn("400", self.log("stations")[0]["error"])
        self.assertEqual(len(self.final_files("measures")), 1)

    def test_retry_asks_only_for_the_failed_page(self):
        self.answers = {
            "stations": [page(3), Timeout(), ConnectionError(), answer(500), page(1)],
            "measures": [page(1)],
        }
        self.assertEqual(job.main(), 0)
        self.assertEqual(
            [c[1] for c in self.calls if c[0] == "stations"], [0, 3, 3, 3, 3]
        )
        self.assertEqual(len(self.final_files("stations")), 2)

    def test_measures_failing_keeps_stations(self):
        self.answers = {"stations": [page(1)], "measures": [answer(404)]}
        self.assertEqual(job.main(), 1)
        self.assertEqual(len(self.final_files("stations")), 1)
        self.assert_nothing_left("measures")

    def test_unusable_bodies_are_never_saved(self):
        for bad in (answer(200, b"<html>busy</html>"), page(0)):
            with self.subTest(body=bad.content):
                self.answers = {"stations": [bad] * 4, "measures": [page(1)]}
                self.assertEqual(job.main(), 1)
                self.assert_nothing_left("stations")

    def test_pages_left_by_a_crash_are_dropped(self):
        old = job.temp_folder("stations")
        old.mkdir(parents=True)
        (old / "page-0007.json.gz").write_bytes(b"half a page")
        self.answers = {"stations": [page(1)], "measures": [page(1)]}
        self.assertEqual(job.main(), 0)
        self.assertEqual(
            [f.name for f in self.final_files("stations")], ["page-0000.json.gz"]
        )

    def test_alert_on_the_third_failure_in_a_row_for_that_list_only(self):
        # fail, fail, good, fail, fail, fail: the good run resets the count.
        day = job.utc_now().date()
        for good in (False, False, True, False, False, False):
            self.answers["stations"] = [page(1) if good else answer(400)]
            self.answers["measures"] = [page(1)]
            job.run_list("stations", day)
            job.run_list("measures", day)
            if good:
                # Stand in for the next day: today's folder is not there yet.
                job.shutil.rmtree(job.final_folder("stations", day))
        self.assertEqual(
            [r["alert"] for r in self.log("stations")],
            [False, False, False, False, False, True],
        )
        self.assertFalse(any(r["alert"] for r in self.log("measures")))


if __name__ == "__main__":
    unittest.main()
