from __future__ import annotations

import re
from collections import defaultdict

from .ingest import summarize_assertions
from .models import LibCapabilityRecord, RequirementRecord, TestCaseRecord

TOKEN_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def build_indexes(
    requirements: list[RequirementRecord],
    test_cases: list[TestCaseRecord],
    lib_capabilities: list[LibCapabilityRecord],
) -> tuple[dict[str, list[RequirementRecord]], dict[str, TestCaseRecord], dict[str, LibCapabilityRecord]]:
    requirement_index: dict[str, list[RequirementRecord]] = defaultdict(list)
    case_index = {case.case_id: case for case in test_cases}
    lib_index = {cap.capability_id: cap for cap in lib_capabilities}

    capability_names = {cap.class_or_function: cap.capability_id for cap in lib_capabilities}
    module_names = {cap.lib_module.split(".")[-1]: cap.lib_module for cap in lib_capabilities}

    for requirement in requirements:
        requirement_index[requirement.case_id].append(requirement)

    for case in test_cases:
        case.assertion_summary = summarize_assertions(case.source)
        names = set(TOKEN_PATTERN.findall(case.source))
        case.called_lib_capabilities = sorted({capability_id for name, capability_id in capability_names.items() if name in names})
        case.linked_modules = sorted({module for alias, module in module_names.items() if alias in names})
        case.linked_requirements = [req.requirement_id for req in requirement_index.get(case.case_id, [])]
        for capability_id in case.called_lib_capabilities:
            lib_index[capability_id].used_by_case_ids.append(case.case_id)

    for capability in lib_capabilities:
        capability.used_by_case_ids = sorted(set(capability.used_by_case_ids))

    return dict(requirement_index), case_index, lib_index
