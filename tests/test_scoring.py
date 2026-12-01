import unittest

from scoring import _size_points


class EmployeeRangeScoringTests(unittest.TestCase):
    def test_exact_counts_use_size_thresholds(self):
        cases = {
            "Unknown": 0,
            "49": 0,
            "50": 1,
            "249": 1,
            "250": 3,
            "1,000": 4,
            "1,000+": 4,
            "10,000": 5,
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(_size_points(value), expected)

    def test_ranges_score_from_the_lower_bound(self):
        cases = {
            "51-200": 1,
            "51–200": 1,
            "1,001–5,000": 4,
            "10,000-20,000": 5,
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(_size_points(value), expected)

    def test_malformed_or_reversed_ranges_receive_no_points(self):
        for value in ("", "approx. 100", "200-51", "51 to unknown", "-25"):
            with self.subTest(value=value):
                self.assertEqual(_size_points(value), 0)


if __name__ == "__main__":
    unittest.main()
