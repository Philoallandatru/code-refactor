from __future__ import annotations

import re
from collections import Counter, defaultdict

from .models import LibCapabilityRecord, RequirementCaseMatrixRow, RequirementRecord, TestCaseRecord

SLEEP_PATTERN = re.compile(r"\b(?:time\.)?sleep\(")
HARDCODE_PATTERN = re.compile(r"[\"'](?:https?://|/api/|xpath=|//div|\#)[^\"']+[\"']")
STATE_PATTERN = re.compile(r"\b(status|state|transition|toggle|enable|disable)\b", re.IGNORECASE)
NEGATIVE_PATTERN = re.compile(r"\b(error|invalid|fail|exception|denied|forbidden|negative)\b", re.IGNORECASE)


def analyze_cases(cases: dict[str, TestCaseRecord]) -> dict[str, TestCaseRecord]:
    body_map: dict[str, list[str]] = defaultdict(list)
    for case in cases.values():
        flags: list[str] = []
        lines = int(case.assertion_summary.get("line_count", 0))
        assertions = int(case.assertion_summary.get("assertion_count", 0))
        source = case.source

        if lines > 40:
            flags.append("mixed_responsibility")
        if assertions == 0 or (assertions == 1 and len(case.called_lib_capabilities) > 2):
            flags.append("weak_assertion")
        if case.assertion_summary.get("uses_sleep"):
            flags.append("fragile_capability_dependency")
        if not NEGATIVE_PATTERN.search(source):
            flags.append("missing_negative_case")
        if not any(term in source.lower() for term in ("boundary", "limit", "max", "min", "empty")):
            flags.append("missing_boundary_case")
        if STATE_PATTERN.search(source) and assertions < 2:
            flags.append("missing_state_transition_check")

        normalized = re.sub(r"\s+", " ", source.strip())
        body_map[normalized].append(case.case_id)
        case.review_flags = sorted(set(flags))

    for case_ids in body_map.values():
        if len(case_ids) > 1:
            for case_id in case_ids:
                cases[case_id].review_flags = sorted(set(cases[case_id].review_flags + ["duplicate_or_overlap"]))
    return cases


def analyze_lib_capabilities(lib_index: dict[str, LibCapabilityRecord]) -> dict[str, LibCapabilityRecord]:
    duplicates = Counter((cap.class_or_function.lower(), cap.capability_type) for cap in lib_index.values())
    for capability in lib_index.values():
        flags = list(capability.risk_flags)
        suggestions = list(capability.refactor_suggestions)
        tests = list(capability.library_test_scope_suggestions)
        source = capability.source

        if not capability.used_by_case_ids:
            flags.append("unused_capability")
            suggestions.append("Confirm whether this capability should be removed or wired into testcases.")
        if SLEEP_PATTERN.search(source):
            flags.append("fragile_capability")
            suggestions.append("Replace hard sleeps with explicit waits or retryable polling.")
        if HARDCODE_PATTERN.search(source):
            flags.append("fragile_capability")
            suggestions.append("Move hardcoded selectors/endpoints into config or stable helper layers.")
        if "assert" in source.lower() and any(word in source.lower() for word in ("click", "open", "send", "request")):
            flags.append("mixed_responsibility")
            suggestions.append("Split actions from assertions to keep library responsibilities narrow.")
        if duplicates[(capability.class_or_function.lower(), capability.capability_type)] > 1:
            flags.append("duplicate_abstraction")
            suggestions.append("Review similar helpers and merge duplicated abstractions.")
        if capability.capability_type in {"api_client_operation", "business_flow_helper", "page_object"}:
            flags.append("library_test_recommended")
            tests.append("Add focused contract tests for public behaviors, retries, and failure handling.")

        capability.risk_flags = sorted(set(flags))
        capability.refactor_suggestions = sorted(set(suggestions))
        capability.library_test_scope_suggestions = sorted(set(tests))
    return lib_index


def build_requirement_matrix(
    requirements: list[RequirementRecord],
    cases: dict[str, TestCaseRecord],
) -> list[RequirementCaseMatrixRow]:
    rows: list[RequirementCaseMatrixRow] = []
    for requirement in requirements:
        case = cases.get(requirement.case_id)
        if case is None:
            rows.append(
                RequirementCaseMatrixRow(
                    requirement_id=requirement.requirement_id,
                    mapped_case_id=requirement.case_id,
                    case_found=False,
                    alignment_status="not_covered",
                    coverage_status="not_covered",
                    risk_reason="Mapped case_id was not found in test code.",
                    suggested_additions=["Create or restore an automated testcase for this requirement."],
                )
            )
            continue
        flags = set(case.review_flags)
        coverage_status = "covered"
        if {"missing_negative_case", "missing_boundary_case", "missing_state_transition_check"} & flags:
            coverage_status = "partial"
        rows.append(
            RequirementCaseMatrixRow(
                requirement_id=requirement.requirement_id,
                mapped_case_id=requirement.case_id,
                case_found=True,
                alignment_status="aligned",
                coverage_status=coverage_status,
                risk_reason=_risk_reason_from_flags(flags),
                suggested_additions=_suggested_additions_from_flags(flags),
            )
        )
    return rows


def _risk_reason_from_flags(flags: set[str]) -> str:
    if not flags:
        return "No immediate rule-based risk detected."
    if "duplicate_or_overlap" in flags:
        return "Test overlaps with another case and may hide ownership boundaries."
    if "weak_assertion" in flags:
        return "Assertions are too weak for requirement-level confidence."
    if "mixed_responsibility" in flags:
        return "Test combines too many actions or business goals."
    if "missing_state_transition_check" in flags:
        return "State-changing logic is not followed by stable verification."
    return "Coverage appears incomplete for edge or failure scenarios."


def _suggested_additions_from_flags(flags: set[str]) -> list[str]:
    suggestions: list[str] = []
    if "missing_negative_case" in flags:
        suggestions.append("Add explicit negative-path validation for invalid input, failure states, or denied operations.")
    if "missing_boundary_case" in flags:
        suggestions.append("Add boundary checks around min/max values, empty states, and limit conditions.")
    if "missing_state_transition_check" in flags:
        suggestions.append("Validate persisted state after the transition, not just the immediate action result.")
    if "weak_assertion" in flags:
        suggestions.append("Strengthen assertions with state, side-effect, or downstream verification.")
    return suggestions or ["No additional rule-based test scope suggested."]
