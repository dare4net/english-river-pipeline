"""Checks for the daily archive collector. They do not call the network.

The real archive under data/ is left alone. Each check points the collector
at a temporary folder. The default folder is stored on the function when
this file is imported, so the check replaces that default as well.

Run from the repo root:

    python tests/check_archive_collector.py
"""

import gzip
import json
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingest"))

import ingest_readings as collector  # noqa: E402
from requests import Response  # noqa: E402
from requests.exceptions import ChunkedEncodingError, HTTPError  # noqa: E402


def _csv_for(day: date) -> bytes:
    return f"dateTime,value\n{day.isoformat()}T00:00:00Z,1\n".encode("utf-8")


class CollectorChecks(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        root = Path(self._folder.name)
        self._saved = {
            "DATA_ROOT": collector.DATA_ROOT,
            "FINAL_ROOT": collector.FINAL_ROOT,
            "TEMP_ROOT": collector.TEMP_ROOT,
            "STATE_ROOT": collector.STATE_ROOT,
            "CHECKPOINT_PATH": collector.CHECKPOINT_PATH,
            "LOG_PATH": collector.LOG_PATH,
            "load_defaults": collector.load_checkpoint.__defaults__,
            "save_defaults": collector.save_checkpoint.__defaults__,
            "log_defaults": collector.log_attempt.__defaults__,
            "sleep": collector.time.sleep,
            "stream_once": collector._stream_once,
        }
        collector.DATA_ROOT = root
        collector.FINAL_ROOT = root / "raw" / "archive"
        collector.TEMP_ROOT = root / "tmp" / "archive"
        collector.STATE_ROOT = root / "state"
        collector.CHECKPOINT_PATH = collector.STATE_ROOT / "archive_checkpoint.json"
        collector.LOG_PATH = collector.STATE_ROOT / "archive_download_log.jsonl"
        collector.load_checkpoint.__defaults__ = (collector.CHECKPOINT_PATH,)
        collector.save_checkpoint.__defaults__ = (collector.CHECKPOINT_PATH,)
        collector.log_attempt.__defaults__ = (collector.LOG_PATH,)
        # Record the wait instead of pausing, so the 10s, 30s and 90s retries finish at once.
        self.sleeps = []
        collector.time.sleep = self.sleeps.append
        self.stream_calls = []

    def tearDown(self):
        collector.DATA_ROOT = self._saved["DATA_ROOT"]
        collector.FINAL_ROOT = self._saved["FINAL_ROOT"]
        collector.TEMP_ROOT = self._saved["TEMP_ROOT"]
        collector.STATE_ROOT = self._saved["STATE_ROOT"]
        collector.CHECKPOINT_PATH = self._saved["CHECKPOINT_PATH"]
        collector.LOG_PATH = self._saved["LOG_PATH"]
        collector.load_checkpoint.__defaults__ = self._saved["load_defaults"]
        collector.save_checkpoint.__defaults__ = self._saved["save_defaults"]
        collector.log_attempt.__defaults__ = self._saved["log_defaults"]
        collector.time.sleep = self._saved["sleep"]
        collector._stream_once = self._saved["stream_once"]
        self._folder.cleanup()

    def _read_log(self):
        if not collector.LOG_PATH.exists():
            return []
        lines = collector.LOG_PATH.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def _install_stream(self, behaviour):
        """behaviour(day, destination) writes a file or raises."""

        def fake_stream(day, destination):
            self.stream_calls.append(day)
            return behaviour(day, destination)

        collector._stream_once = fake_stream

    def test_checkpoint_round_trip(self):
        collector.save_checkpoint(date(2026, 10, 23))
        self.assertEqual(collector.load_checkpoint(), date(2026, 10, 23))
        saved = json.loads(collector.CHECKPOINT_PATH.read_text(encoding="utf-8"))
        self.assertEqual(saved, {"last_day": "2026-10-23"})

    def test_missing_days_stop_at_yesterday(self):
        today = date(2026, 10, 26)
        from_clean_start = list(collector.iter_missing_days(None, today))
        self.assertEqual(
            from_clean_start,
            [date(2026, 10, 23), date(2026, 10, 24), date(2026, 10, 25)],
        )
        after_checkpoint = list(collector.iter_missing_days(date(2026, 10, 23), today))
        self.assertEqual(after_checkpoint, [date(2026, 10, 24), date(2026, 10, 25)])
        self.assertNotIn(today, from_clean_start)

    def test_alert_waits_until_three_calendar_days(self):
        today = date(2026, 11, 22)
        yesterday = today - timedelta(days=1)
        two_days_ago = today - timedelta(days=2)
        three_days_ago = today - timedelta(days=3)
        self.assertFalse(collector.should_alert_for_missing_day(yesterday, today))
        self.assertFalse(collector.should_alert_for_missing_day(two_days_ago, today))
        self.assertTrue(collector.should_alert_for_missing_day(three_days_ago, today))

    def test_publish_moves_a_complete_gzip_and_clears_temp(self):
        day = date(2026, 10, 23)
        csv_path = collector.temp_csv_path(day)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.write_bytes(_csv_for(day))

        final = collector.publish_from_temp(day)

        self.assertEqual(final, collector.final_path(day))
        self.assertGreater(final.stat().st_size, 0)
        with gzip.open(final, "rt", encoding="utf-8") as handle:
            self.assertTrue(handle.readline().startswith("dateTime"))
        self.assertFalse(collector.temp_csv_path(day).exists())
        self.assertFalse(collector.temp_gz_path(day).exists())
        # Bytes 4-7 of a gzip are the mtime. Zero keeps a repeat gzip identical.
        self.assertEqual(final.read_bytes()[4:8], b"\x00\x00\x00\x00")

    def test_clean_start_then_second_run_saves_nothing_new(self):
        today = date(2026, 10, 25)

        def succeed(day, destination):
            payload = _csv_for(day)
            destination.write_bytes(payload)
            return len(payload)

        self._install_stream(succeed)
        first = collector.run(today)
        calls_after_first = list(self.stream_calls)
        second = collector.run(today)

        self.assertEqual(first, 0)
        self.assertEqual(second, 0)
        self.assertEqual(collector.load_checkpoint(), date(2026, 10, 24))
        self.assertEqual(self.stream_calls, calls_after_first)
        self.assertEqual(
            calls_after_first,
            [date(2026, 10, 23), date(2026, 10, 24)],
        )
        for day in calls_after_first:
            self.assertTrue(collector.final_path(day).is_file())
        log = self._read_log()
        self.assertEqual([row["action"] for row in log], ["saved", "saved"])
        self.assertTrue(all(row["success"] for row in log))
        self.assertTrue(all(row["error"] is None for row in log))
        for row in log:
            self.assertIn("started_at", row)
            self.assertIn("finished_at", row)
            self.assertTrue(row["started_at"].endswith("Z"))

    def test_newest_day_404_does_not_fail_and_second_run_adds_no_file(self):
        today = date(2026, 11, 22)
        collector.save_checkpoint(date(2026, 11, 20))

        def unpublished(day, destination):
            raise collector.NotPublished(day)

        self._install_stream(unpublished)
        first = collector.run(today)
        files_after_first = list(collector.FINAL_ROOT.rglob("*.gz"))
        second = collector.run(today)

        self.assertEqual(first, 0)
        self.assertEqual(second, 0)
        self.assertEqual(collector.load_checkpoint(), date(2026, 11, 20))
        self.assertEqual(list(collector.FINAL_ROOT.rglob("*.gz")), files_after_first)
        self.assertEqual(self.stream_calls, [date(2026, 11, 21), date(2026, 11, 21)])
        log = self._read_log()
        self.assertEqual(len(log), 2)
        for row in log:
            self.assertEqual(row["action"], "not_published")
            self.assertEqual(row["error"], "not published yet")
            self.assertFalse(row["success"])
            self.assertFalse(row["alert"])

    def test_older_404_fires_the_three_day_alert_and_stops(self):
        today = date(2026, 11, 22)
        # 19 Nov is three calendar days before 22 Nov, so the alert must fire.
        collector.save_checkpoint(date(2026, 11, 18))

        def unpublished(day, destination):
            raise collector.NotPublished(day)

        self._install_stream(unpublished)
        result = collector.run(today)

        self.assertEqual(result, 1)
        self.assertEqual(collector.load_checkpoint(), date(2026, 11, 18))
        self.assertEqual(self.stream_calls, [date(2026, 11, 19)])
        self.assertFalse(collector.final_path(date(2026, 11, 19)).exists())
        log = self._read_log()
        self.assertEqual(len(log), 1)
        self.assertEqual(log[0]["action"], "missing")
        self.assertTrue(log[0]["alert"])
        self.assertFalse(log[0]["success"])

    def test_dropped_connection_leaves_no_final_file_and_the_next_run_recovers(self):
        today = date(2026, 10, 25)
        dropped = {"day": date(2026, 10, 23)}

        def flaky(day, destination):
            if day == dropped["day"]:
                destination.write_bytes(b"HALF-FILE")
                raise ChunkedEncodingError("connection dropped")
            payload = _csv_for(day)
            destination.write_bytes(payload)
            return len(payload)

        self._install_stream(flaky)
        failed = collector.run(today)

        self.assertEqual(failed, 1)
        self.assertIsNone(collector.load_checkpoint())
        self.assertFalse(collector.final_path(date(2026, 10, 23)).exists())
        self.assertFalse(collector.temp_csv_path(date(2026, 10, 23)).exists())
        self.assertFalse(collector.temp_gz_path(date(2026, 10, 23)).exists())
        self.assertEqual(self.sleeps, [10, 30, 90])
        self.assertEqual(self.stream_calls, [date(2026, 10, 23)] * 4)
        log = self._read_log()
        self.assertEqual(log[0]["action"], "failed")
        self.assertIn("connection dropped", log[0]["error"])

        # The same day now completes. The next run must fill the gap.
        dropped["day"] = None
        self.sleeps.clear()
        recovered = collector.run(today)

        self.assertEqual(recovered, 0)
        self.assertEqual(collector.load_checkpoint(), date(2026, 10, 24))
        for day in (date(2026, 10, 23), date(2026, 10, 24)):
            with gzip.open(collector.final_path(day), "rt", encoding="utf-8") as handle:
                self.assertIn(day.isoformat(), handle.read())
        self.assertEqual(list(collector.TEMP_ROOT.glob("*")), [])

    def test_crash_after_the_move_and_before_the_checkpoint_resumes(self):
        # The final file is already in place, and the checkpoint was never written.
        day = date(2026, 10, 23)
        csv_path = collector.temp_csv_path(day)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.write_bytes(_csv_for(day))
        collector.publish_from_temp(day)
        self.assertIsNone(collector.load_checkpoint())

        def succeed(day, destination):
            payload = _csv_for(day)
            destination.write_bytes(payload)
            return len(payload)

        self._install_stream(succeed)
        result = collector.run(date(2026, 10, 25))

        self.assertEqual(result, 0)
        self.assertEqual(self.stream_calls, [date(2026, 10, 24)])
        self.assertEqual(collector.load_checkpoint(), date(2026, 10, 24))
        actions = [row["action"] for row in self._read_log()]
        self.assertEqual(actions, ["already_saved", "saved"])

    def test_server_error_retries_and_other_client_error_does_not(self):
        day = date(2026, 10, 23)

        def server_error(day, destination):
            response = Response()
            response.status_code = 500
            raise HTTPError(response=response)

        self._install_stream(server_error)
        with self.assertRaises(HTTPError):
            collector.download_to_temp(day)
        self.assertEqual(len(self.stream_calls), 4)
        self.assertEqual(self.sleeps, [10, 30, 90])
        self.assertFalse(collector.temp_csv_path(day).exists())

        self.stream_calls.clear()
        self.sleeps.clear()

        def client_error(day, destination):
            response = Response()
            response.status_code = 400
            raise HTTPError(response=response)

        self._install_stream(client_error)
        with self.assertRaises(HTTPError):
            collector.download_to_temp(day)
        self.assertEqual(len(self.stream_calls), 1)
        self.assertEqual(self.sleeps, [])


if __name__ == "__main__":
    unittest.main()
