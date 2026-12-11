import sys
import tempfile
import time
import unittest
from pathlib import Path

from github_command_center.services import JobService


class JobServiceExtendedTests(unittest.TestCase):
    def wait(self, job):
        end = time.time() + 5
        while job.status in ("Queued", "Running") and time.time() < end:
            time.sleep(0.02)

    def test_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            service = JobService()
            job = service.submit([sys.executable, "-c", "raise SystemExit(7)"], Path(directory))
            self.wait(job)
            self.assertEqual(job.status, "Failed")
            self.assertEqual(job.returncode, 7)
            self.assertIsNone(job.process)

    def test_failed_status_implies_process_cleared(self):
        with tempfile.TemporaryDirectory() as directory:
            service = JobService()
            for _ in range(10):
                job = service.submit(
                    [sys.executable, "-c", "raise SystemExit(7)"], Path(directory)
                )
                self.wait(job)
                self.assertEqual(job.status, "Failed")
                self.assertIsNone(job.process)

    def test_cancel(self):
        with tempfile.TemporaryDirectory() as directory:
            service = JobService()
            job = service.submit(
                [sys.executable, "-c", "import time;time.sleep(10)"], Path(directory)
            )
            time.sleep(0.15)
            self.assertTrue(service.cancel(job.job_id))
            self.wait(job)
            self.assertEqual(job.status, "Cancelled")

    def test_events(self):
        with tempfile.TemporaryDirectory() as directory:
            service = JobService()
            job = service.submit([sys.executable, "-c", "print('event')"], Path(directory))
            self.wait(job)
            seen = []
            service.drain_events(lambda *event: seen.append(event))
            self.assertTrue(any(event[1] == "output" for event in seen))
