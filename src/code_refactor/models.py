from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class RequirementRecord:
    requirement_id: str
    requirement_title: str
    requirement_text: str
    case_id: str
    feature: str
    module: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class TestCaseRecord:
    case_id: str
    test_file: str
    test_symbol: str
    source: str
    linked_modules: list[str] = field(default_factory=list)
    called_lib_capabilities: list[str] = field(default_factory=list)
    assertion_summary: dict[str, Any] = field(default_factory=dict)
    review_flags: list[str] = field(default_factory=list)
    linked_requirements: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class LibCapabilityRecord:
    lib_module: str
    class_or_function: str
    capability_type: str
    source: str
    risk_flags: list[str] = field(default_factory=list)
    used_by_case_ids: list[str] = field(default_factory=list)
    refactor_suggestions: list[str] = field(default_factory=list)
    library_test_scope_suggestions: list[str] = field(default_factory=list)

    @property
    def capability_id(self) -> str:
        return f"{self.lib_module}:{self.class_or_function}"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["lib_capability"] = self.capability_id
        return data


@dataclass(slots=True)
class RequirementCaseMatrixRow:
    requirement_id: str
    mapped_case_id: str
    case_found: bool
    alignment_status: str
    coverage_status: str
    risk_reason: str
    suggested_additions: list[str]
    evidence_snippets: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
