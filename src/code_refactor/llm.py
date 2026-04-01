from __future__ import annotations

from dataclasses import dataclass

from .models import LibCapabilityRecord, RequirementCaseMatrixRow, RequirementRecord, TestCaseRecord


@dataclass(slots=True)
class SemanticReview:
    alignment_status: str
    coverage_risk: str
    lib_design_risk: str
    optimization_flags: list[str]
    suggested_test_scope: list[str]
    evidence_snippets: list[str]


class HeuristicSemanticReviewer:
    """Offline semantic reviewer used as the default v1 implementation."""

    def review_requirement_case(
        self,
        requirement: RequirementRecord,
        case: TestCaseRecord | None,
        related_capabilities: list[LibCapabilityRecord],
        matrix_row: RequirementCaseMatrixRow | None = None,
    ) -> SemanticReview:
        if case is None:
            return SemanticReview(
                alignment_status="not_covered",
                coverage_risk="high",
                lib_design_risk="unknown",
                optimization_flags=["not_covered"],
                suggested_test_scope=["Create a testcase for this requirement and bind it to the mapped case_id."],
                evidence_snippets=[requirement.requirement_text[:240]],
            )

        text = f"{requirement.requirement_title}\n{requirement.requirement_text}".lower()
        source = case.source.lower()
        flags = list(case.review_flags)
        overlap = _token_overlap(text, source)

        if overlap < 0.08:
            flags.append("mapped_but_misaligned")
            alignment_status = "mapped_but_misaligned"
        elif any(flag in flags for flag in ("missing_negative_case", "missing_boundary_case", "missing_state_transition_check")):
            alignment_status = "partially_aligned"
        else:
            alignment_status = "aligned"

        lib_design_risk = "low"
        if any("fragile_capability" in cap.risk_flags for cap in related_capabilities):
            lib_design_risk = "high"
        elif any("mixed_responsibility" in cap.risk_flags for cap in related_capabilities):
            lib_design_risk = "medium"

        coverage_risk = "low"
        if alignment_status in {"not_covered", "mapped_but_misaligned"}:
            coverage_risk = "high"
        elif alignment_status == "partially_aligned" or "weak_assertion" in flags:
            coverage_risk = "medium"

        suggested = []
        if alignment_status == "mapped_but_misaligned":
            suggested.append("Re-check whether the mapped testcase really verifies this requirement intent.")
        if "weak_assertion" in flags:
            suggested.append("Add stronger assertions tied to the requirement outcome and side effects.")
        if "missing_negative_case" in flags:
            suggested.append("Add requirement-specific failure or rejection scenarios.")
        if "missing_boundary_case" in flags:
            suggested.append("Add requirement-specific boundary inputs and limit validation.")
        if "missing_state_transition_check" in flags:
            suggested.append("Validate state transition completion and post-state persistence.")
        if not suggested:
            suggested.append("No additional semantic review action suggested.")

        evidence = [requirement.requirement_text[:240], case.source[:240]]
        evidence.extend(cap.class_or_function for cap in related_capabilities[:2])

        return SemanticReview(
            alignment_status=alignment_status,
            coverage_risk=coverage_risk,
            lib_design_risk=lib_design_risk,
            optimization_flags=sorted(set(flags)),
            suggested_test_scope=suggested,
            evidence_snippets=evidence,
        )


def _token_overlap(left: str, right: str) -> float:
    left_tokens = {token for token in left.split() if len(token) > 3}
    right_tokens = {token for token in right.split() if len(token) > 3}
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens)
