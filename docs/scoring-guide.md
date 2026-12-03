# Interpreting opportunity scores

The opportunity score is a normalized heuristic for research prioritization. It is not a probability, proof of a purchase, or a substitute for checking the linked evidence.

## Overall opportunity band

The opportunity component combines greenfield, buying-signal, and engineering-need points. The raw subtotal is bounded at 35 points and then scaled to 0–100. The band is **High** at 65 or above, **Medium** from 35 through 64, **Low** above 0 and below 35, and **Unknown** at 0.

Other qualification dimensions, such as service fit and company size, should be read separately from this opportunity component. A high overall fit does not establish that a prospect is actively buying.

## Employee counts

For a range such as `51-200`, the current size heuristic uses the lower bound (51), rather than concatenating digits or assuming the upper bound. Comma, ordinary-space, non-breaking-space, and narrow non-breaking-space thousands grouping are accepted (for example `1,001–5,000` or `1 001–5 000`). Exact counts and lower bounds score as follows:

| Employees | Size points |
| --- | ---: |
| Under 50 | 0 |
| 50–249 | 1 |
| 250–999 | 3 |
| 1,000–9,999 | 4 |
| 10,000 or more | 5 |

Unknown, malformed, or reversed ranges receive zero size points. The original reported value should still be reviewed as source evidence; this heuristic does not verify employee counts.

## Evidence checks before outreach

Review source identity, date, and context for each signal. Buying-signal points require a valid date within 180 days, an HTTP(S) source, non-empty signal text and confidence above LOW/UNKNOWN; duplicate signal/source pairs (ignoring common tracking parameters) count once. Hiring-signal points use the same checks but require a current posting within 90 days. Future, undated, historical, unlinked and low-confidence rows receive no timely-signal points. These initial windows are scoring heuristics, not verification of live intent. Public absence of a PLM/PDM reference is not confirmation that the company has no system or is seeking a replacement. Use the report's source links and coverage gaps to decide what needs manual verification before acting.

## Research confidence

Research confidence counts distinct, source-linked factual claims with a confidence other than LOW or UNKNOWN. Repeated statements, unsupported claims, and inferences do not increase the claim count. This is a coverage heuristic; it does not replace date, employer-identity, or context review.

## CALL NOW readiness gate

A high numeric qualification score is not enough to recommend immediate outreach. `CALL NOW` requires a named target, source-linked identity evidence, and at least six distinct factual evidence claims across three distinct source URLs. Otherwise the recommendation is `RESEARCH FURTHER`, even when the numeric fit score is high. Inferred claims and claims without source links do not satisfy this gate. This is a minimum coverage check; it does not independently establish that a buying signal is current, unique, or proof of purchase intent.
