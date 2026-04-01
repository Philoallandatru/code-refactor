from __future__ import annotations

import argparse
from pathlib import Path

from .ingest import read_optional_table, read_requirements, scan_lib_capabilities, scan_test_cases
from .indexer import build_indexes
from .llm import HeuristicSemanticReviewer
from .report import write_reports
from .rules import analyze_cases, analyze_lib_capabilities, build_requirement_matrix


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze Python automation assets.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    analyze = subparsers.add_parser("analyze", help="Analyze automation lib, tests, and requirement alignment.")
    analyze.add_argument("--repo-path", required=True, type=Path)
    analyze.add_argument("--requirements", required=True, type=Path)
    analyze.add_argument("--output-dir", required=True, type=Path)
    analyze.add_argument("--bugs", type=Path)
    analyze.add_argument("--changes", type=Path)
    args = parser.parse_args()
    if args.command == "analyze":
        run_analysis(args.repo_path, args.requirements, args.output_dir, args.bugs, args.changes)


def run_analysis(
    repo_path: Path,
    requirements_path: Path,
    output_dir: Path,
    bugs_path: Path | None = None,
    changes_path: Path | None = None,
) -> None:
    requirements = read_requirements(requirements_path)
    test_cases = scan_test_cases(repo_path)
    lib_capabilities = scan_lib_capabilities(repo_path)
    read_optional_table(bugs_path)
    read_optional_table(changes_path)

    _, case_index, lib_index = build_indexes(requirements, test_cases, lib_capabilities)
    case_index = analyze_cases(case_index)
    lib_index = analyze_lib_capabilities(lib_index)
    matrix_rows = build_requirement_matrix(requirements, case_index)

    reviewer = HeuristicSemanticReviewer()
    matrix_by_requirement = {row.requirement_id: row for row in matrix_rows}
    requirements_by_case: dict[str, list] = {}
    for requirement in requirements:
        requirements_by_case.setdefault(requirement.case_id, []).append(requirement)

    for case_id, reqs in requirements_by_case.items():
        case = case_index.get(case_id)
        for requirement in reqs:
            related = [cap for cap in lib_index.values() if case and cap.capability_id in case.called_lib_capabilities]
            review = reviewer.review_requirement_case(requirement, case, related, matrix_by_requirement.get(requirement.requirement_id))
            row = matrix_by_requirement[requirement.requirement_id]
            row.alignment_status = review.alignment_status
            row.evidence_snippets = review.evidence_snippets
            row.suggested_additions = sorted(set(row.suggested_additions + review.suggested_test_scope))
            if case:
                case.review_flags = sorted(set(case.review_flags + review.optimization_flags))

    write_reports(output_dir, matrix_rows, case_index, lib_index)
