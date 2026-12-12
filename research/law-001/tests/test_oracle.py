"""Unit tests for the independent oracle (research/law-001/differential/oracle.py)."""
import sys, unittest
from datetime import date
from fractions import Fraction as F
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "differential"))
import oracle as O  # noqa: E402


class Calendar(unittest.TestCase):
    def test_add_months_clamps(self):
        self.assertEqual(O.add_months(date(2023, 10, 31), 4), date(2024, 2, 29))
        self.assertEqual(O.add_months(date(2023, 1, 31), 1), date(2023, 2, 28))
        self.assertEqual(O.add_months(date(2022, 11, 15), 4), date(2023, 3, 15))

    def test_echr_transition(self):
        self.assertTrue(O.echr_in_time(date(2022, 1, 31), date(2022, 7, 31)))    # six months still
        self.assertFalse(O.echr_in_time(date(2022, 2, 1), date(2022, 6, 2)))     # four months
        self.assertTrue(O.echr_in_time(date(2022, 2, 1), date(2022, 6, 1)))

    def test_holidays_real_calendar(self):
        self.assertTrue(O.non_working(date(2026, 10, 29)))
        self.assertFalse(O.non_working(date(2026, 10, 28)))                       # half day, working
        self.assertEqual(O.first_business_day(date(2026, 1, 1)), date(2026, 1, 2))  # Thursday holiday -> Friday
        self.assertEqual(O.first_business_day(date(2026, 5, 1)), date(2026, 5, 4))  # Friday holiday -> Monday
        self.assertEqual(O.doy_to_date(2024, 303), date(2024, 10, 29))            # leap year shift


class Statutes(unittest.TestCase):
    def test_ihbar_readings_only_differ_at_bounds(self):
        diff = [m for m in range(200) if O.ihbar_A(m) != O.ihbar_B(m)]
        self.assertEqual(diff, [18, 36])

    def test_izin(self):
        self.assertEqual(O.izin(5, 30, False), 14)
        self.assertEqual(O.izin(6, 30, False), 20)
        self.assertEqual(O.izin(15, 30, True), 30)
        self.assertEqual(O.izin(2, 50, False), 20)
        self.assertEqual(O.izin(0, 50, True), 0)

    def test_kira_cap_window_inclusive(self):
        f = lambda d: O.kira_exact(10000, F(60, 100), F(65, 100), d, True)
        self.assertEqual(f(date(2022, 6, 10)), 16000)
        self.assertEqual(f(date(2022, 6, 11)), 12500)
        self.assertEqual(f(date(2024, 7, 1)), 12500)
        self.assertEqual(f(date(2024, 7, 2)), 16000)
        self.assertEqual(O.kira_exact(10000, F(60, 100), F(65, 100), date(2023, 1, 1), False), 16000)

    def test_kdv_change(self):
        self.assertEqual(O.kdv_rate("general", date(2023, 7, 9)), F(18, 100))
        self.assertEqual(O.kdv_rate("general", date(2023, 7, 10)), F(20, 100))
        self.assertEqual(O.kdv_rate("reduced", date(2023, 7, 9)), F(8, 100))

    def test_disposable_portions(self):
        self.assertEqual([O.disposable(c) for c in ("birinci", "ikinci", "ucuncu", "yalniz")],
                         [F(3, 8), F(3, 8), F(7, 16), F(1, 4)])

    def test_withdrawal(self):
        self.assertTrue(O.withdrawal_ok(True, 14)); self.assertFalse(O.withdrawal_ok(True, 15))
        self.assertTrue(O.withdrawal_ok(False, 379)); self.assertFalse(O.withdrawal_ok(False, 380))

    def test_tck31(self):
        self.assertEqual([O.tck31(a) for a in (11, 12, 14, 15, 17, 18)],
                         ["ceza_sorumlulugu_yok", "yas_12_15_indirim", "yas_12_15_indirim",
                          "yas_15_18_indirim", "yas_15_18_indirim", "tam_ceza_ehliyeti"])


if __name__ == "__main__":
    unittest.main()
