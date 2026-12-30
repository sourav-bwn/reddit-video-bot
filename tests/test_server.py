"""Offline tests for the Flask API in server.py.

The job thread is replaced with a no-op, so a request that passes validation
returns a job id without fetching from Reddit or rendering anything.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import server

GOOD = {
    "url": "https://www.reddit.com/r/AskReddit/comments/abc123/a_post/",
    "num_comments": 5,
    "voice": "default",
    "speed": 1.0,
}


class ServerTestBase(unittest.TestCase):
    def setUp(self):
        self.client = server.app.test_client()
        server.jobs.clear()
        patcher = mock.patch.object(server.threading, "Thread")
        self.thread = patcher.start()
        self.addCleanup(patcher.stop)

    def post(self, payload):
        return self.client.post("/api/generate", json=payload)

    def assert_rejected(self, payload, fragment):
        response = self.post(payload)
        self.assertEqual(response.status_code, 400, payload)
        self.assertIn(fragment, response.get_json()["error"])
        self.assertEqual(server.jobs, {}, "a rejected payload must not start a job")


class AcceptsGoodPayloadTests(ServerTestBase):
    def test_a_valid_payload_starts_a_job(self):
        response = self.post(GOOD)
        self.assertEqual(response.status_code, 200)
        job_id = response.get_json()["job_id"]
        self.assertIn(job_id, server.jobs)
        self.assertEqual(server.jobs[job_id]["status"], "processing")
        self.thread.return_value.start.assert_called_once()

    def test_random_mode_only_needs_a_subreddit(self):
        response = self.post({"use_random": True, "subreddit": "AskReddit"})
        self.assertEqual(response.status_code, 200)

    def test_the_defaults_are_valid(self):
        response = self.post({"url": GOOD["url"]})
        self.assertEqual(response.status_code, 200)


class RejectsBadPayloadTests(ServerTestBase):
    def test_a_non_object_body_is_rejected(self):
        response = self.client.post("/api/generate", data="not json", content_type="application/json")
        self.assertEqual(response.status_code, 400)

    def test_missing_url_without_random_mode(self):
        self.assert_rejected({"url": ""}, "post URL is required")

    def test_random_mode_needs_a_subreddit(self):
        self.assert_rejected({"use_random": True, "subreddit": "   "}, "subreddit is required")

    def test_num_comments_must_be_a_whole_number(self):
        self.assert_rejected({**GOOD, "num_comments": "5"}, "whole number")
        self.assert_rejected({**GOOD, "num_comments": 2.5}, "whole number")
        self.assert_rejected({**GOOD, "num_comments": True}, "whole number")

    def test_num_comments_must_be_in_range(self):
        self.assert_rejected({**GOOD, "num_comments": 0}, "between 1 and 50")
        self.assert_rejected({**GOOD, "num_comments": 51}, "between 1 and 50")

    def test_speed_must_be_a_number(self):
        self.assert_rejected({**GOOD, "speed": "fast"}, "speed must be a number")

    def test_speed_must_be_in_range(self):
        self.assert_rejected({**GOOD, "speed": 0.1}, "speed must be between")
        self.assert_rejected({**GOOD, "speed": 5}, "speed must be between")

    def test_an_unknown_voice_is_rejected(self):
        self.assert_rejected({**GOOD, "voice": "martian"}, "Unknown voice")

    def test_every_known_voice_is_accepted(self):
        for voice in server.TTSGenerator.VOICES:
            server.jobs.clear()
            response = self.post({**GOOD, "voice": voice})
            self.assertEqual(response.status_code, 200, voice)


class StatusTests(ServerTestBase):
    def test_an_unknown_job_is_a_404(self):
        response = self.client.get("/api/status/nope")
        self.assertEqual(response.status_code, 404)
        self.assertIn("Job not found", response.get_json()["error"])

    def test_a_known_job_is_returned(self):
        job_id = self.post(GOOD).get_json()["job_id"]
        response = self.client.get(f"/api/status/{job_id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "processing")


if __name__ == "__main__":
    unittest.main()
