import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from parking import ParkingSystem
from pricing import calculate_fee


class ParkingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sys = ParkingSystem(Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.sys.close()
        self.tmp.cleanup()

    def test_first_free_spot_and_normalization(self):
        self.assertEqual(self.sys.enter("abc1234"), "001")
        self.assertEqual(self.sys.enter("DEF-5678"), "002")
        self.assertEqual(self.sys.occupied()["001"], "ABC-1234")

    def test_duplicate_and_full(self):
        self.sys.enter("ABC1234")
        with self.assertRaises(ValueError):
            self.sys.enter("ABC-1234")
        for i in range(2, 11):
            self.sys.enter(f"XYZ{i:04d}")
        with self.assertRaises(ValueError):
            self.sys.enter("QQQ9999")

    def test_exit_history_and_revenue(self):
        self.sys.enter("ABC1234")
        self.sys.complete_exit("ABC1234", 50)
        self.assertEqual(len(self.sys.occupied()), 0)
        self.assertEqual(self.sys.history()[0][0], "ABC-1234")
        self.assertEqual(self.sys.history()[0][4], 50)
        self.assertEqual(self.sys.today_revenue(), 50)

    def test_admin_password(self):
        self.assertFalse(self.sys.admin_configured())
        with self.assertRaises(ValueError):
            self.sys.set_admin_password("short", "short")
        self.sys.set_admin_password("parking123", "parking123")
        self.assertTrue(self.sys.admin_configured())
        self.assertTrue(self.sys.verify_admin("parking123"))
        self.assertFalse(self.sys.verify_admin("wrongpass"))

    def test_pricing_settings(self):
        self.sys.set_pricing(60, 360)
        self.assertEqual(self.sys.get_pricing(), (60, 360))
        with self.assertRaises(ValueError):
            self.sys.set_pricing(0, 300)

    def test_clear_history_keeps_active(self):
        self.sys.enter("ABC1234")
        self.sys.complete_exit("ABC1234", 50)
        self.sys.enter("DEF5678")
        self.assertEqual(self.sys.clear_completed_history(), 1)
        self.assertEqual(self.sys.occupied(), {"001": "DEF-5678"})

    def test_fee(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(calculate_fee(start, start + timedelta(minutes=20)), (50, 1))
        self.assertEqual(calculate_fee(start, start + timedelta(hours=8)), (300, 8))

    def test_daily_cap_applies_each_calendar_day(self):
        start = datetime(2026, 1, 1, 20, 0, tzinfo=timezone.utc)
        end = datetime(2026, 1, 2, 8, 0, tzinfo=timezone.utc)
        # 4 billed hours on day 1 and 8 on day 2; day 2 reaches the 300 cap.
        self.assertEqual(calculate_fee(start, end), (500, 12))


if __name__ == "__main__":
    unittest.main()
