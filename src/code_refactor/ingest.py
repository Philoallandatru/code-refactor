from __future__ import annotations

import ast
import csv
import json
import re
from pathlib import Path

from .models import LibCapabilityRecord, RequirementRecord, TestCaseRecord

CASE_ID_PATTERNS = [
    re.compile(r"case_id\s*[:=]\s*[\"']?([A-Za-z0-9._-]+)", re.IGNORECASE),
    re.compile(r"pytest\.mark\.case_id\(\s*[\"']([^\"']+)[\"']\s*\)"),
    re.compile(r"\btest_[A-Za-z0-9_]*?([A-Z]+[-_]?\d+)\b"),
]
ASSERT_PATTERNS = [
    re.compile(r"^\s*assert\b", re.MULTILINE),
    re.compile(r"\.assert_[A-Za-z_]+\("),
    re.compile(r"\bself\.assert[A-Za-z_]+\("),
]
SLEEP_PATTERN = re.compile(r"\b(?:time\.)?sleep\(")


def read_requirements(path: Path) -> list[RequirementRecord]:
    if path.suffix.lower() == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        rows = raw if isinstance(raw, list) else raw.get("requirements", [])
    else:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
    return [
        RequirementRecord(
            requirement_id=str(row.get("requirement_id", "")).strip(),
            requirement_title=str(row.get("requirement_title", "")).strip(),
            requirement_text=str(row.get("requirement_text", "")).strip(),
            case_id=str(row.get("case_id", "")).strip(),
            feature=str(row.get("feature", "")).strip(),
            module=str(row.get("module", "")).strip(),
        )
        for row in rows
    ]


def scan_test_cases(repo_path: Path) -> list[TestCaseRecord]:
    records: list[TestCaseRecord] = []
    for path in repo_path.rglob("test*.py"):
        if ".venv" in path.parts or "__pycache__" in path.parts:
            continue
        source = path.read_text(encoding="utf-8", errors="ignore")
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
                function_source = ast.get_source_segment(source, node) or ""
                case_id = _extract_case_id(node, source, function_source)
                if case_id:
                    records.append(
                        TestCaseRecord(
                            case_id=case_id,
                            test_file=str(path.relative_to(repo_path)),
                            test_symbol=node.name,
                            source=function_source,
                        )
                    )
    return records


def scan_lib_capabilities(repo_path: Path) -> list[LibCapabilityRecord]:
    records: list[LibCapabilityRecord] = []
    lib_root = _select_lib_root(repo_path)
    if lib_root is None:
        return records
    for path in lib_root.rglob("*.py"):
        if "__pycache__" in path.parts or path.name.startswith("test_"):
            continue
        source = path.read_text(encoding="utf-8", errors="ignore")
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        module_name = _module_name(lib_root, path)
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                node_source = ast.get_source_segment(source, node) or ""
                records.append(
                    LibCapabilityRecord(
                        lib_module=module_name,
                        class_or_function=node.name,
                        capability_type=_infer_capability_type(node.name, node_source),
                        source=node_source,
                    )
                )
            elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                class_source = ast.get_source_segment(source, node) or ""
                records.append(
                    LibCapabilityRecord(
                        lib_module=module_name,
                        class_or_function=node.name,
                        capability_type=_infer_capability_type(node.name, class_source, is_class=True),
                        source=class_source,
                    )
                )
    return records


def read_optional_table(path: Path | None) -> list[dict[str, str]]:
    if path is None or not path.exists():
        return []
    if path.suffix.lower() == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, list) else raw.get("items", [])
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def summarize_assertions(source: str) -> dict[str, int | bool]:
    total = sum(len(pattern.findall(source)) for pattern in ASSERT_PATTERNS)
    return {
        "assertion_count": total,
        "has_assertions": total > 0,
        "line_count": len([line for line in source.splitlines() if line.strip()]),
        "uses_sleep": bool(SLEEP_PATTERN.search(source)),
    }


def _extract_case_id(node: ast.FunctionDef, module_source: str, function_source: str) -> str:
    for decorator in node.decorator_list:
        text = ast.get_source_segment(module_source, decorator) or ast.unparse(decorator)
        for pattern in CASE_ID_PATTERNS:
            match = pattern.search(text)
            if match:
                return match.group(1)
    docstring = ast.get_docstring(node) or ""
    for haystack in (docstring, function_source, node.name):
        for pattern in CASE_ID_PATTERNS:
            match = pattern.search(haystack)
            if match:
                return match.group(1)
    return ""


def _select_lib_root(repo_path: Path) -> Path | None:
    for name in ("lib", "src", "automation_lib", "libs"):
        candidate = repo_path / name
        if candidate.exists() and candidate.is_dir():
            return candidate
    py_dirs = [p for p in repo_path.iterdir() if p.is_dir() and not p.name.startswith(".") and p.name not in {"tests", "test"}]
    return py_dirs[0] if py_dirs else None


def _module_name(root: Path, path: Path) -> str:
    return ".".join(path.relative_to(root).with_suffix("").parts)


def _infer_capability_type(name: str, source: str, is_class: bool = False) -> str:
    lowered = f"{name}\n{source}".lower()
    if "assert" in lowered or "expect" in lowered:
        return "page_assertion"
    if "wait" in lowered or "retry" in lowered:
        return "wait_retry_helper"
    if "api" in lowered or "client" in lowered or "request" in lowered:
        return "api_client_operation"
    if "fixture" in lowered or "setup" in lowered:
        return "fixture_toolkit"
    if "data" in lowered or "seed" in lowered or "factory" in lowered:
        return "data_helper"
    if "flow" in lowered or "journey" in lowered or "scenario" in lowered:
        return "business_flow_helper"
    if is_class:
        return "page_object" if "page" in lowered else "class_capability"
    return "page_action"
