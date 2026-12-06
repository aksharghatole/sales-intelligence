import unittest
from datetime import date

from data import (
    BuyingSignal,
    CompanyOverview,
    Confidence,
    EngineeringComplexity,
    Evidence,
    HiringSignal,
    LandscapeStatus,
    PainPointIndicator,
    PLMLandscapeItem,
    Opportunity,
    ResearchResult,
    TriState,
)
from scoring import qualify_company
from sales_action import build_sales_action


def high_fit_result(**overrides):
    result = ResearchResult(
        overview=CompanyOverview(name="Acme Manufacturing", employee_range="10,000"),
        manufacturing=TriState.YES,
        engineering_rd=TriState.YES,
        domain_signals={
            "PLM need indicators": Confidence.CONFIRMED,
            "Digital transformation": Confidence.CONFIRMED,
        },
        engineering_complexity=EngineeringComplexity(
            product_complexity=Opportunity.HIGH,
            engineering_complexity=Opportunity.HIGH,
            change_management=Opportunity.HIGH,
        ),
        pain_points=[PainPointIndicator("Product data is spread across teams.")],
        buying_signals=[
            BuyingSignal(
                "Evaluating an engineering platform",
                date=date.today().isoformat(),
                source_url="https://news.example/engineering-platform",
                confidence=Confidence.CONFIRMED,
            )
        ],
        hiring_signals=[
            HiringSignal(
                "PLM administrator",
                date=date.today().isoformat(),
                source_url="https://jobs.example/plm-administrator",
                confidence=Confidence.CONFIRMED,
                current_or_historical="CURRENT",
            )
        ],
        plm_landscape=[
            PLMLandscapeItem("PLM", LandscapeStatus.NOT_FOUND),
        ],
    )
    for key, value in overrides.items():
        setattr(result, key, value)
    return result


def supported_evidence():
    return [
        Evidence(
            statement=f"Public fact {index}.",
            source_name=f"Source {index % 3}",
            source_url=f"https://source{index % 3}.example/article",
            confidence="MEDIUM",
            fact_or_inference="FACT",
        )
        for index in range(6)
    ]


class CallNowEvidenceGateTests(unittest.TestCase):
    def test_outreach_copy_ignores_low_confidence_and_inferred_claims(self):
        result = high_fit_result(
            evidence=[
                Evidence(
                    statement="Low-confidence hiring rumor.",
                    source_name="Unverified forum",
                    source_url="https://forum.example/thread",
                    confidence="LOW",
                    fact_or_inference="FACT",
                ),
                Evidence(
                    statement="Inferred product launch.",
                    source_name="Company page",
                    source_url="https://company.example/news",
                    confidence="CONFIRMED",
                    fact_or_inference="INFERENCE",
                ),
            ]
        )
        action = build_sales_action(result, qualify_company(result))

        self.assertEqual(action.talking_points, ["No public evidence found; treat the sales hypothesis as unverified."])
        self.assertIn("Research first", action.call_opener)
        self.assertNotIn("hiring rumor", action.call_opener)
        self.assertNotIn("product launch", action.call_opener)

    def test_high_numeric_score_without_identity_and_sources_requires_research(self):
        qualification = qualify_company(high_fit_result())

        self.assertGreaterEqual(qualification.sales_score, 80)
        self.assertEqual(qualification.sales_action, "RESEARCH FURTHER")
        self.assertIn("identity evidence", qualification.sales_action_explanation)

    def test_call_now_requires_identity_and_six_factual_claims_across_three_sources(self):
        evidence = supported_evidence()
        identity = [
            Evidence(
                statement="Acme Manufacturing company identity.",
                source_name="Official website",
                source_url="https://acme.example/about",
                confidence="HIGH",
            )
        ]
        result = high_fit_result(
            canonical_name="Acme Manufacturing",
            evidence=evidence,
            identity_evidence=identity,
        )

        self.assertEqual(qualify_company(result).sales_action, "CALL NOW")

    def test_tracking_variants_of_one_article_do_not_satisfy_call_now_gate(self):
        evidence = [
            Evidence(
                statement=f"Distinct public fact {index}.",
                source_name="Same source",
                source_url=f"https://source.example/article?utm_campaign={index}",
                confidence="MEDIUM",
                fact_or_inference="FACT",
            )
            for index in range(6)
        ]
        identity = [
            Evidence(
                statement="Acme Manufacturing company identity.",
                source_name="Official website",
                source_url="https://acme.example/about",
            )
        ]
        result = high_fit_result(
            canonical_name="Acme Manufacturing",
            evidence=evidence,
            identity_evidence=identity,
        )

        self.assertEqual(qualify_company(result).sales_action, "RESEARCH FURTHER")

    def test_priority_matrix_does_not_call_now_without_contact_ready_evidence(self):
        result = high_fit_result()
        qualification = qualify_company(result)
        action = build_sales_action(result, qualification)

        self.assertEqual(qualification.sales_action, "RESEARCH FURTHER")
        self.assertNotIn("CALL NOW", action.priority_matrix)
        self.assertEqual(action.sales_readiness, "INSUFFICIENT EVIDENCE")

    def test_priority_matrix_allows_call_now_only_after_evidence_gate(self):
        identity = [Evidence(
            statement="Acme Manufacturing company identity.",
            source_name="Official website",
            source_url="https://acme.example/about",
            confidence="HIGH",
        )]
        result = high_fit_result(canonical_name="Acme Manufacturing",
                                 evidence=supported_evidence(),
                                 identity_evidence=identity)
        qualification = qualify_company(result)
        action = build_sales_action(result, qualification)

        self.assertEqual(qualification.sales_action, "CALL NOW")
        self.assertEqual(action.priority_matrix, "HIGH NEED / HIGH SIGNAL - CALL NOW")
        self.assertEqual(action.sales_readiness, "READY TO CONTACT")

    def test_inferred_claims_do_not_count_toward_call_now_gate(self):
        evidence = supported_evidence()
        evidence[0] = Evidence(
            statement="Inferred claim.",
            source_name="Source 0",
            source_url="https://source0.example/article",
            confidence="HIGH",
            fact_or_inference="INFERENCE",
        )
        identity = [
            Evidence(
                statement="Acme Manufacturing company identity.",
                source_name="Official website",
                source_url="https://acme.example/about",
            )
        ]
        result = high_fit_result(
            canonical_name="Acme Manufacturing",
            evidence=evidence,
            identity_evidence=identity,
        )

        self.assertEqual(qualify_company(result).sales_action, "RESEARCH FURTHER")


    def test_repeated_claims_across_sources_do_not_satisfy_the_gate(self):
        evidence = [
            Evidence(
                statement="The same repeated fact.",
                source_name=f"Source {index % 3}",
                source_url=f"https://source{index % 3}.example/article",
                confidence="MEDIUM",
                fact_or_inference="FACT",
            )
            for index in range(6)
        ]
        identity = [
            Evidence(
                statement="Acme Manufacturing company identity.",
                source_name="Official website",
                source_url="https://acme.example/about",
            )
        ]
        result = high_fit_result(
            canonical_name="Acme Manufacturing",
            evidence=evidence,
            identity_evidence=identity,
        )

        self.assertEqual(qualify_company(result).sales_action, "RESEARCH FURTHER")


if __name__ == "__main__":
    unittest.main()
