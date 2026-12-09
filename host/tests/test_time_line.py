"""python3 -m unittest discover -s host/tests"""
import importlib.util
import os
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("cyd_eq", os.path.join(HERE, "..", "cyd-eq.py"))
cyd_eq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cyd_eq)


class TimeLine(unittest.TestCase):
    def test_sends_local_wall_clock_seconds(self):
        os.environ["TZ"] = "America/Los_Angeles"
        time.tzset()
        # 2026-12-09 22:30:15 UTC = 14:30:15 PST (UTC-8)
        line = cyd_eq.time_line(1796855415)
        self.assertEqual(line, b"TIME 1796826615\n")
        self.assertEqual((1796826615 % 86400) // 3600, 14)

    def test_follows_dst(self):
        os.environ["TZ"] = "America/Los_Angeles"
        time.tzset()
        # 2026-07-01 19:00:00 UTC = 12:00 PDT (UTC-7)
        line = cyd_eq.time_line(1782932400)
        secs = int(line.split()[1])
        self.assertEqual((secs % 86400) // 3600, 12)


if __name__ == "__main__":
    unittest.main()
