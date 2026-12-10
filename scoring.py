"""Evidence-weighted qualification rules for BWC's target profile."""

import re
from datetime import date
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from data import Confidence, Opportunity, Qualification, ResearchResult, TriState, LandscapeStatus


def _overall_opportunity_score(greenfield_points: int, buying_points: int, engineering_points: int) -> int:
    """Normalize the 35-point opportunity subscore onto the documented 100-point scale."""
    raw_score = max(0, min(35, greenfield_points + buying_points + engineering_points))
    return round(raw_score * 100 / 35)


def _opportunity(score: int) -> Opportunity:
    if score >= 65:
        return Opportunity.HIGH
    if score >= 35:
        return Opportunity.MEDIUM
    if score > 0:
        return Opportunity.LOW
    return Opportunity.UNKNOWN


def _has_contact_ready_evidence(result: ResearchResult) -> bool:
    """Require a named target and broad, source-linked factual evidence for CALL NOW."""
    target_name = result.canonical_name or result.legal_name or result.overview.name
    if not target_name.strip() or target_name.strip().casefold() in {"unknown", "n/a", "none"}:
        return False

    identity_sources = set()
    for item in result.identity_evidence:
        statement = " ".join(item.statement.split())
        source_url = canonical_source_url(item.source_url)
        if (
            statement
            and source_url
            and item.confidence.upper() not in {"UNKNOWN", "LOW"}
            and item.fact_or_inference.upper() == "FACT"
        ):
            identity_sources.add(source_url)
    supported_claims: dict[str, Evidence] = {}
    for item in result.evidence:
        statement = " ".join(item.statement.split()).casefold()
        source_url = canonical_source_url(item.source_url)
        if (
            statement
            and source_url
            and item.confidence.upper() not in {"UNKNOWN", "LOW"}
            and item.fact_or_inference.upper() == "FACT"
        ):
            supported_claims.setdefault(statement, item)
    source_urls = {canonical_source_url(item.source_url) for item in supported_claims.values()}
    return bool(identity_sources) and len(supported_claims) >= 6 and len(source_urls) >= 3


def _complexity_points(level: Opportunity, weight: int) -> int:
    if level == Opportunity.HIGH:
        return weight
    if level == Opportunity.MEDIUM:
        return weight // 2
    return 0


def canonical_source_url(value: str) -> str:
    """Normalize a public source URL enough to collapse tracking-only duplicates."""
    try:
        parsed = urlsplit(str(value or "").strip())
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            return ""
        hostname = parsed.hostname.lower().rstrip(".")
        if ":" not in hostname:
            hostname = hostname.removeprefix("www.")
            host = hostname
        else:
            host = f"[{hostname}]"
        port = parsed.port
        if port and not ((parsed.scheme.lower() == "http" and port == 80) or (parsed.scheme.lower() == "https" and port == 443)):
            host = f"{host}:{port}"
        query = urlencode(sorted(
            (key, item) for key, item in parse_qsl(parsed.query, keep_blank_values=True)
            if not key.lower().startswith("utm_") and key.lower() not in {"gclid", "fbclid", "mc_cid", "mc_eid"}
        ))
        return urlunsplit((parsed.scheme.lower(), host, parsed.path.rstrip("/") or "/", query, ""))
    except ValueError:
        return ""


def _eligible_signal_count(signals: list, as_of: date, max_age_days: int, *, current_only: bool = False) -> int:
    """Count distinct, dated, confidently attributed signals within a documented freshness window."""
    eligible: set[tuple[str, str]] = set()
    for item in signals:
        raw_date = str(getattr(item, "date", "") or "").strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_date):
            continue
        try:
            signal_date = date.fromisoformat(raw_date)
        except ValueError:
            continue
        age = (as_of - signal_date).days
        if age < 0 or age > max_age_days:
            continue
        confidence = getattr(item, "confidence", "")
        confidence = str(getattr(confidence, "value", confidence)).upper()
        if confidence in {"", "LOW", "UNKNOWN"}:
            continue
        if current_only and str(getattr(item, "current_or_historical", "")).upper() != "CURRENT":
            continue
        source = canonical_source_url(getattr(item, "source_url", ""))
        signal = " ".join(str(getattr(item, "signal", "") or "").split()).casefold()
        if not source or not signal:
            continue
        eligible.add((source, signal))
    return len(eligible)


BUYING_SIGNAL_MAX_AGE_DAYS = 180
HIRING_SIGNAL_MAX_AGE_DAYS = 90


def _size_points(employee_range: str) -> int:
    """Score exact counts and ranges with standard grouped-number separators."""
    value = str(employee_range or "").strip()
    number = r"(?:\d{1,3}(?:[,\s\u00a0\u202f]\d{3})+|\d+)"
    range_match = re.fullmatch(rf"({number})\s*(?:-|–|—|to)\s*({number})", value, re.IGNORECASE)
    if range_match:
        lower_text, upper_text = range_match.groups()
        lower = int(re.sub(r"[,\s\u00a0\u202f]", "", lower_text))
        upper = int(re.sub(r"[,\s\u00a0\u202f]", "", upper_text))
        if lower > upper:
            return 0
        employees = lower
    else:
        exact_match = re.fullmatch(rf"({number})\s*\+?", value)
        if not exact_match:
            return 0
        employees = int(re.sub(r"[,\s\u00a0\u202f]", "", exact_match.group(1)))
    if employees < 0:
        return 0
    if employees >= 10000:
        return 5
    if employees >= 1000:
        return 4
    if employees >= 250:
        return 3
    if employees >= 50:
        return 1
    return 0


def _system_status(result: ResearchResult) -> list[LandscapeStatus]:
    return [item.status for item in result.plm_landscape]


def _greenfield(result: ResearchResult, need_score: int) -> tuple[Opportunity, int, str]:
    statuses = _system_status(result)
    if not statuses:
        return Opportunity.UNKNOWN, 0, "No PLM/PDM landscape evidence was collected."
    has_confirmed = any(status == LandscapeStatus.CONFIRMED for status in statuses)
    has_likely = any(status == LandscapeStatus.LIKELY for status in statuses)
    has_possible = any(status == LandscapeStatus.POSSIBLE for status in statuses)
    complexity = result.engineering_complexity
    strong_need = need_score >= 8 and any(
        level in {Opportunity.HIGH, Opportunity.MEDIUM}
        for level in (complexity.product_complexity, complexity.engineering_complexity, complexity.manufacturing_complexity)
    )
    if has_confirmed:
        return Opportunity.LOW, 2, "An enterprise PLM/PDM system is publicly identified; greenfield potential is reduced."
    if has_likely or has_possible:
        return Opportunity.MEDIUM if strong_need else Opportunity.LOW, 8 if strong_need else 4, "A PLM/PDM reference exists, so the opportunity requires platform-landscape discovery."
    if strong_need:
        return Opportunity.HIGH, 15, "Greenfield potential based on public evidence. No reliable public evidence of an enterprise PLM/PDM system was identified."
    if statuses and all(status == LandscapeStatus.NOT_FOUND for status in statuses):
        return Opportunity.LOW, 3, "No reliable public evidence of an enterprise PLM/PDM system was identified, but need evidence is limited."
    return Opportunity.UNKNOWN, 0, "The available PLM/PDM evidence is inconclusive."


def _services_opportunity(result: ResearchResult) -> Opportunity:
    statuses = _system_status(result)
    if any(status in {LandscapeStatus.CONFIRMED, LandscapeStatus.LIKELY} for status in statuses):
        return Opportunity.HIGH
    if any(status == LandscapeStatus.POSSIBLE for status in statuses):
        return Opportunity.MEDIUM
    if result.engineering_complexity.engineering_complexity in {Opportunity.HIGH, Opportunity.MEDIUM}:
        return Opportunity.MEDIUM
    return Opportunity.UNKNOWN


def _solution(result: ResearchResult, greenfield: Opportunity, services: Opportunity, msds: Opportunity, formulation: Opportunity) -> tuple[str, str]:
    chemical = msds in {Opportunity.HIGH, Opportunity.MEDIUM} and formulation in {Opportunity.HIGH, Opportunity.MEDIUM}
    if greenfield in {Opportunity.HIGH, Opportunity.MEDIUM} and chemical:
        return "PLM + MSDS", "Strong product and engineering need indicators combine with an evidence-backed chemical documentation opportunity."
    if greenfield == Opportunity.HIGH and formulation in {Opportunity.HIGH, Opportunity.MEDIUM}:
        return "PLM + Formulation", "Greenfield PLM potential and formulation relevance are both supported by public evidence."
    if greenfield in {Opportunity.HIGH, Opportunity.MEDIUM}:
        return "PLM/PDM", "Public evidence supports a PLM/PDM discovery conversation without a clear enterprise platform reference."
    if services in {Opportunity.HIGH, Opportunity.MEDIUM}:
        enovia_names = ("enovia", "3dexperience", "3d experience")
        has_confirmed_enovia = any(
            item.status in {LandscapeStatus.CONFIRMED, LandscapeStatus.LIKELY}
            and any(name in item.system.casefold() for name in enovia_names)
            for item in result.plm_landscape
        )
        if has_confirmed_enovia:
            return "ENOVIA / 3DEXPERIENCE", "Public evidence identifies an ENOVIA or 3DEXPERIENCE landscape; implementation, integration, migration, customization, or support discovery is relevant."
        return "PLM Integration / Migration", "A PLM/PDM landscape is identified, but public evidence does not establish ENOVIA or 3DEXPERIENCE; begin with vendor-neutral discovery."
    if msds in {Opportunity.HIGH, Opportunity.MEDIUM} and formulation in {Opportunity.HIGH, Opportunity.MEDIUM}:
        return "Multiple Solutions", "Public evidence supports both MSDS and formulation data-management conversations."
    if msds in {Opportunity.HIGH, Opportunity.MEDIUM}:
        return "MSDS Automation", "Public evidence supports a chemical-documentation and product-stewardship conversation."
    if formulation in {Opportunity.HIGH, Opportunity.MEDIUM}:
        return "Formulation Data Management", "Public evidence supports a formulation-heavy data-management conversation."
    return "Research Further", "The public evidence does not yet identify a specific BWC solution with confidence."


def qualify_company(result: ResearchResult, as_of: date | None = None) -> Qualification:
    breakdown: dict[str, int] = {}
    reasons: list[str] = []

    manufacturing_points = 10 if result.manufacturing == TriState.YES else 0
    engineering_points = 10 if result.engineering_rd == TriState.YES else 0
    breakdown["Manufacturing relevance"] = manufacturing_points
    breakdown["Engineering/R&D"] = engineering_points
    if manufacturing_points:
        reasons.append("Public evidence supports manufacturing relevance.")
    if engineering_points:
        reasons.append("Public evidence supports engineering or R&D activity.")

    complexity = result.engineering_complexity
    product_points = _complexity_points(complexity.product_complexity, 10)
    engineering_complexity_points = _complexity_points(complexity.engineering_complexity, 10)
    breakdown["Product complexity"] = product_points
    breakdown["Engineering complexity"] = engineering_complexity_points
    if product_points or engineering_complexity_points:
        reasons.append("Product and engineering complexity evidence increases lifecycle-management fit.")

    need_score = 0
    if result.domain_signals.get("PLM need indicators") in {Confidence.CONFIRMED, Confidence.LIKELY, Confidence.POSSIBLE}:
        need_score += 8
    need_score += min(7, len(result.pain_points) * 3 + (2 if complexity.change_management != Opportunity.UNKNOWN else 0))
    breakdown["PLM need indicators"] = need_score
    if need_score:
        reasons.append("Public evidence contains indicators of product-data or lifecycle-management need.")

    greenfield, greenfield_points, greenfield_reason = _greenfield(result, need_score)
    breakdown["Greenfield PLM potential"] = greenfield_points
    if greenfield_points:
        reasons.append(greenfield_reason)

    scoring_date = as_of or date.today()
    buying_count = _eligible_signal_count(result.buying_signals, scoring_date, BUYING_SIGNAL_MAX_AGE_DAYS)
    hiring_count = _eligible_signal_count(result.hiring_signals, scoring_date, HIRING_SIGNAL_MAX_AGE_DAYS, current_only=True)
    buying_points = min(10, buying_count * 5)
    hiring_points = min(10, hiring_count * 5)
    breakdown["Buying signals"] = buying_points
    breakdown["Hiring signals"] = hiring_points
    if buying_points:
        reasons.append("Recent public buying signals justify timely discovery.")
    if hiring_points:
        reasons.append("Public careers evidence indicates relevant capability expansion.")

    digital_points = 5 if result.domain_signals.get("Digital transformation") in {Confidence.CONFIRMED, Confidence.LIKELY, Confidence.POSSIBLE} else 0
    size_points = _size_points(result.overview.employee_range)
    breakdown["Digital transformation"] = digital_points
    breakdown["Company size / ability to buy"] = size_points
    if digital_points:
        reasons.append("Public material references digital transformation or modernization.")

    total_score = max(0, min(100, sum(breakdown.values())))
    services = _services_opportunity(result)
    msds = Opportunity.HIGH if result.domain_signals.get("MSDS / SDS") in {Confidence.CONFIRMED, Confidence.LIKELY, Confidence.POSSIBLE} else Opportunity.UNKNOWN
    formulation = Opportunity.HIGH if result.domain_signals.get("Formulation") in {Confidence.CONFIRMED, Confidence.LIKELY, Confidence.POSSIBLE} else Opportunity.UNKNOWN
    solution, solution_explanation = _solution(result, greenfield, services, msds, formulation)

    if total_score >= 80 and _has_contact_ready_evidence(result):
        action = "CALL NOW"
    elif total_score >= 80:
        action = "RESEARCH FURTHER"
    elif total_score >= 65:
        action = "HIGH PRIORITY"
    elif total_score >= 40:
        action = "RESEARCH FURTHER"
    elif total_score >= 20:
        action = "NURTURE"
    else:
        action = "DO NOT PRIORITIZE"
    action_explanation = (
        f"{action} because the evidence-weighted qualification score is {total_score}/100. "
        f"Greenfield PLM is {greenfield.value.lower()} and PLM services is {services.value.lower()}."
    )
    if total_score >= 80 and action == "RESEARCH FURTHER":
        action_explanation += (
            " CALL NOW is held until the target has identity evidence and at least six factual, "
            "source-linked claims across three sources."
        )

    overall = _opportunity(_overall_opportunity_score(greenfield_points, buying_points, engineering_complexity_points))
    contacts = ["Head of Engineering", "VP Engineering", "Head of R&D", "Digital Transformation Head", "CIO / CTO", "Engineering IT", "Product Development Head"]
    return Qualification(
        plm_opportunity=greenfield,
        msds_opportunity=msds,
        formulation_opportunity=formulation,
        overall_opportunity=overall,
        sales_score=total_score,
        recommendation=action,
        explanation=action_explanation,
        score_reasons=reasons,
        greenfield_opportunity=greenfield,
        plm_services_opportunity=services,
        solution_recommendation=solution,
        solution_explanation=solution_explanation,
        sales_action=action,
        sales_action_explanation=action_explanation,
        score_breakdown=breakdown,
        best_contacts=contacts,
    )

