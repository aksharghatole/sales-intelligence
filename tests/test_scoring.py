import unittest
from datetime import date

from scoring import _opportunity, _overall_opportunity_score, _size_points, _solution, canonical_source_url, qualify_company
from data import BuyingSignal, CompanyOverview, Confidence, EngineeringComplexity, Evidence, HiringSignal, LandscapeStatus, Opportunity, PLMLandscapeItem, ResearchResult, TriState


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



class EvidenceGatedSignalScoringTests(unittest.TestCase):
    AS_OF = date(2026, 12, 3)

    def test_only_recent_sourced_confident_unique_buying_signals_score(self):
        result = ResearchResult(
            overview=CompanyOverview(name="Acme"),
            buying_signals=[
                BuyingSignal(signal="ERP modernization", date="2026-11-20", source_url="https://news.example/story?utm_source=one", evidence="Company announced a program", confidence="HIGH"),
                BuyingSignal(signal="ERP modernization", date="2026-11-20", source_url="https://news.example/story?utm_medium=mail", evidence="Company announced a program", confidence="HIGH"),
                BuyingSignal(signal="Undated", source_url="https://news.example/2", evidence="Recent announcement", confidence="HIGH"),
                BuyingSignal(signal="Unlinked", date="2026-11-20", evidence="Recent announcement", confidence="HIGH"),
                BuyingSignal(signal="Weak", date="2026-11-20", source_url="https://news.example/3", evidence="Recent announcement", confidence="LOW"),
                BuyingSignal(signal="Old", date="2026-05-01", source_url="https://news.example/4", evidence="Old announcement", confidence="HIGH"),
                BuyingSignal(signal="Future", date="2026-12-04", source_url="https://news.example/5", evidence="Future announcement", confidence="HIGH"),
            ],
        )
        qualification = qualify_company(result, as_of=self.AS_OF)
        self.assertEqual(qualification.score_breakdown["Buying signals"], 5)

    def test_hiring_points_require_current_postings_within_ninety_days(self):
        result = ResearchResult(
            overview=CompanyOverview(name="Acme"),
            hiring_signals=[
                HiringSignal(signal="Firmware Engineer", date="2026-11-15", source_url="https://jobs.example/1", confidence="HIGH", current_or_historical="CURRENT"),
                HiringSignal(signal="Firmware Engineer", date="2026-11-15", source_url="https://jobs.example/1?utm_campaign=mail", confidence="HIGH", current_or_historical="CURRENT"),
                HiringSignal(signal="Old role", date="2026-07-01", source_url="https://jobs.example/2", confidence="HIGH", current_or_historical="CURRENT"),
                HiringSignal(signal="Historical role", date="2026-11-15", source_url="https://jobs.example/3", confidence="HIGH", current_or_historical="HISTORICAL"),
                HiringSignal(signal="Unknown role", date="Unknown", source_url="https://jobs.example/4", confidence="HIGH", current_or_historical="UNKNOWN"),
            ],
        )
        qualification = qualify_company(result, as_of=self.AS_OF)
        self.assertEqual(qualification.score_breakdown["Hiring signals"], 5)

class CanonicalSourceUrlTests(unittest.TestCase):
    def test_collapses_common_host_aliases_default_ports_and_fragments(self):
        canonical = canonical_source_url
        self.assertEqual(
            canonical("HTTPS://WWW.Example.COM.:443/article/?utm_source=news#facts"),
            canonical("https://example.com/article?utm_campaign=mail"),
        )
        self.assertEqual(canonical("http://www.example.com:80/story"), "http://example.com/story")
        self.assertEqual(canonical("https://[2001:db8::1]:443/story"), "https://[2001:db8::1]/story")
        self.assertEqual(canonical("https://example.com:8443/story"), "https://example.com:8443/story")


class VerifiedIdentityReadinessTests(unittest.TestCase):
    def test_high_fit_with_unverified_identity_requires_more_research(self):
        result = ResearchResult(
            overview=CompanyOverview(name="Acme", employee_range="1,000"),
            manufacturing=TriState.YES,
            engineering_rd=TriState.YES,
            domain_signals={"PLM need indicators": Confidence.LIKELY},
            engineering_complexity=EngineeringComplexity(
                product_complexity=Opportunity.HIGH,
                engineering_complexity=Opportunity.HIGH,
            ),
            plm_landscape=[
                PLMLandscapeItem(system="PLM search", status=LandscapeStatus.NOT_FOUND),
            ],
            evidence=[
                Evidence(
                    statement=f"Distinct supported company fact {index}",
                    source_name=f"Source {index // 2}",
                    source_url=f"https://source{index // 2}.example/article",
                    confidence="HIGH",
                    fact_or_inference="FACT",
                )
                for index in range(6)
            ],
            identity_evidence=[
                Evidence(
                    statement="Possible identity match",
                    source_name="Unverified directory",
                    source_url="https://identity.example/company",
                    confidence="LOW",
                    fact_or_inference="INFERENCE",
                )
            ],
            buying_signals=[
                BuyingSignal(signal="ERP modernization", date="2026-11-20", source_url="https://news.example/program", confidence="HIGH"),
                BuyingSignal(signal="Capital investment", date="2026-11-21", source_url="https://news.example/plant", confidence="HIGH"),
            ],
            hiring_signals=[
                HiringSignal(signal="Engineering expansion", date="2026-11-15", source_url="https://jobs.example/1", confidence="HIGH", current_or_historical="CURRENT"),
                HiringSignal(signal="PLM hiring", date="2026-11-16", source_url="https://jobs.example/2", confidence="HIGH", current_or_historical="CURRENT"),
            ],
        )

        qualification = qualify_company(result, as_of=date(2026, 12, 3))

        self.assertGreaterEqual(qualification.sales_score, 80)
        self.assertEqual(qualification.sales_action, "RESEARCH FURTHER")
