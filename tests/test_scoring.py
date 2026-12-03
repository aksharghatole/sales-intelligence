import unittest

from scoring import _opportunity, _overall_opportunity_score, _size_points, _solution
from data import CompanyOverview, LandscapeStatus, Opportunity, PLMLandscapeItem, ResearchResult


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
            "1 001": 4,
            "1\u00a0001": 4,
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
            "1 001 – 5 000": 4,
            "1\u202f001–5\u202f000": 4,
            "10,000-20,000": 5,
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(_size_points(value), expected)

    def test_malformed_or_reversed_ranges_receive_no_points(self):
        for value in ("", "approx. 100", "200-51", "51 to unknown", "-25", "10 00", "1,00"):
            with self.subTest(value=value):
                self.assertEqual(_size_points(value), 0)


if __name__ == "__main__":
    unittest.main()


class OverallOpportunityTests(unittest.TestCase):
    def test_component_score_is_normalized_and_every_band_is_reachable(self):
        cases = {
            0: (0, Opportunity.UNKNOWN),
            1: (3, Opportunity.LOW),
            12: (34, Opportunity.LOW),
            13: (37, Opportunity.MEDIUM),
            22: (63, Opportunity.MEDIUM),
            23: (66, Opportunity.HIGH),
            35: (100, Opportunity.HIGH),
        }
        for raw, (normalized, expected) in cases.items():
            with self.subTest(raw=raw):
                actual = _overall_opportunity_score(raw, 0, 0)
                self.assertEqual(actual, normalized)
                self.assertEqual(_opportunity(actual), expected)

    def test_component_score_is_bounded(self):
        self.assertEqual(_overall_opportunity_score(-4, 0, 0), 0)
        self.assertEqual(_overall_opportunity_score(20, 20, 20), 100)


class VendorNeutralRecommendationTests(unittest.TestCase):
    def test_competitor_platform_gets_vendor_neutral_services_recommendation(self):
        result = ResearchResult(
            overview=CompanyOverview(name="Acme"),
            plm_landscape=[PLMLandscapeItem(system="Teamcenter", status=LandscapeStatus.CONFIRMED)],
        )
        recommendation, explanation = _solution(
            result, Opportunity.LOW, Opportunity.HIGH, Opportunity.UNKNOWN, Opportunity.UNKNOWN
        )
        self.assertEqual(recommendation, "PLM Integration / Migration")
        self.assertIn("vendor-neutral", explanation)

    def test_confirmed_enovia_supports_platform_specific_recommendation(self):
        result = ResearchResult(
            overview=CompanyOverview(name="Acme"),
            plm_landscape=[PLMLandscapeItem(system="ENOVIA", status=LandscapeStatus.CONFIRMED)],
        )
        recommendation, _ = _solution(
            result, Opportunity.LOW, Opportunity.HIGH, Opportunity.UNKNOWN, Opportunity.UNKNOWN
        )
        self.assertEqual(recommendation, "ENOVIA / 3DEXPERIENCE")

