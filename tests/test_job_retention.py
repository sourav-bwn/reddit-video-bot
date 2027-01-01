"""Offline tests for the job table in server.py.

Every request used to add an entry to `jobs` that was never removed, so a
long-running server grew without bound. Finished jobs are now capped; a running
one is never dropped.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import server

GOOD = {"url": "https://www.reddit.com/r/AskReddit/comments/abc123/a_post/"}


class RetentionTests(unittest.TestCase):
    def setUp(self):
        self.client = server.app.test_client()
        server.jobs.clear()
        self.addCleanup(server.jobs.clear)
        patcher = mock.patch.object(server.threading, "Thread")
        patcher.start()
        self.addCleanup(patcher.stop)

    def seed(self, count, status="complete"):
        for i in range(count):
            server.jobs[f"old-{i:03d}"] = {"status": status, "progress": 1.0}

    def test_finished_jobs_are_capped(self):
        self.seed(server.MAX_RETAINED_JOBS + 10)
        self.client.post("/api/generate", json=GOOD)
        finished = [j for j in server.jobs.values() if j["status"] != "processing"]
        self.assertEqual(len(finished), server.MAX_RETAINED_JOBS)

    def test_the_oldest_finished_jobs_go_first(self):
        self.seed(server.MAX_RETAINED_JOBS + 5)
        self.client.post("/api/generate", json=GOOD)
        self.assertNotIn("old-000", server.jobs)
        self.assertNotIn("old-004", server.jobs)
        self.assertIn("old-005", server.jobs)

    def test_a_running_job_is_never_dropped(self):
        server.jobs["running"] = {"status": "processing", "progress": 0.5}
        self.seed(server.MAX_RETAINED_JOBS + 10)
        self.client.post("/api/generate", json=GOOD)
        self.assertIn("running", server.jobs)

    def test_a_short_table_is_left_alone(self):
        self.seed(3)
        self.client.post("/api/generate", json=GOOD)
        self.assertEqual(len(server.jobs), 4)

    def test_the_new_job_survives_pruning(self):
        self.seed(server.MAX_RETAINED_JOBS + 10)
        job_id = self.client.post("/api/generate", json=GOOD).get_json()["job_id"]
        self.assertIn(job_id, server.jobs)
        self.assertEqual(server.jobs[job_id]["status"], "processing")

    def test_a_finished_job_can_still_be_read(self):
        self.seed(1)
        response = self.client.get("/api/status/old-000")
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
