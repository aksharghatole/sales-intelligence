import unittest

from data import CompanyOverview, Evidence, Opportunity, Qualification, ResearchResult
from sales_action import _confidence


def qualification(score=60):
    return Qualification(
        plm_opportunity=Opportunity.HIGH,
        msds_opportunity=Opportunity.UNKNOWN,
        formulation_opportunity=Opportunity.UNKNOWN,
        overall_opportunity=Opportunity.HIGH,
        sales_score=score,
        recommendation="HIGH PRIORITY",
        explanation="Synthetic test fixture.",
    )


def evidence(statement, index, confidence="MEDIUM", fact_or_inference="FACT"):
    source = index % 3
    return Evidence(
        statement=statement,
        source_name=f"Source {source}",
        source_url=f"https://source{source}.example/article",
        confidence=confidence,
        fact_or_inference=fact_or_inference,
    )


class EvidenceConfidenceTests(unittest.TestCase):
    def test_high_confidence_requires_distinct_supported_claims_across_sources(self):
        result = ResearchResult(
            overview=CompanyOverview(name="Acme"),
            evidence=[evidence(f"Distinct public fact {i}.", i) for i in range(6)],
        )
        self.assertEqual(_confidence(result, qualification())[0], "HIGH")

    def test_duplicate_claims_do_not_inflate_confidence(self):
        result = ResearchResult(
            overview=CompanyOverview(name="Acme"),
            evidence=[evidence("The same public fact.", i) for i in range(6)],
        )
        self.assertEqual(_confidence(result, qualification())[0], "LOW")

    def test_tracking_variants_of_one_source_do_not_create_high_confidence(self):
        result = ResearchResult(
            overview=CompanyOverview(name="Acme"),
            evidence=[
                Evidence(
                    statement=f"Distinct public fact {i}.",
                    source_name="Same source",
                    source_url=f"https://source.example/article?utm_source={i}",
                    confidence="MEDIUM",
                    fact_or_inference="FACT",
                )
                for i in range(6)
            ],
        )
        self.assertEqual(_confidence(result, qualification())[0], "MEDIUM")

    def test_low_confidence_and_inferred_claims_do_not_count(self):
        result = ResearchResult(
            overview=CompanyOverview(name="Acme"),
            evidence=[
                evidence(f"Low-confidence fact {i}.", i, confidence="LOW")
                if i < 3 else evidence(f"Inferred claim {i}.", i, fact_or_inference="INFERENCE")
                for i in range(6)
            ],
        )
        self.assertEqual(_confidence(result, qualification())[0], "LOW")


if __name__ == "__main__":
    unittest.main()
