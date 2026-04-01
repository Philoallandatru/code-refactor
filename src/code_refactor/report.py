from __future__ import annotations

import json
from pathlib import Path

from .models import LibCapabilityRecord, RequirementCaseMatrixRow, TestCaseRecord


def write_reports(
    output_dir: Path,
    matrix_rows: list[RequirementCaseMatrixRow],
    cases: dict[str, TestCaseRecord],
    lib_index: dict[str, LibCapabilityRecord],
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "requirement_case_matrix.json").write_text(
        json.dumps([row.to_dict() for row in matrix_rows], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (output_dir / "case_review.json").write_text(
        json.dumps([case.to_dict() for case in cases.values()], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    lib_payload = []
    for capability in lib_index.values():
        item = capability.to_dict()
        item["usage_status"] = "used" if capability.used_by_case_ids else "unused"
        lib_payload.append(item)
    (output_dir / "lib_review.json").write_text(
        json.dumps(lib_payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (output_dir / "summary.html").write_text(_render_html(matrix_rows, cases, lib_index), encoding="utf-8")


def _render_html(
    matrix_rows: list[RequirementCaseMatrixRow],
    cases: dict[str, TestCaseRecord],
    lib_index: dict[str, LibCapabilityRecord],
) -> str:
    uncovered = [row for row in matrix_rows if row.coverage_status == "not_covered"]
    misaligned = [row for row in matrix_rows if row.alignment_status in {"mapped_but_misaligned", "partially_aligned"}]
    weak_cases = [case for case in cases.values() if case.review_flags]
    risky_lib = [cap for cap in lib_index.values() if cap.risk_flags]
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Automation Asset Review Summary</title>
<style>
body {{ font-family: Arial, sans-serif; margin: 24px; color: #1f2937; }}
.grid {{ display: grid; grid-template-columns: repeat(3, minmax(180px, 1fr)); gap: 16px; margin: 20px 0; }}
.card {{ background: #f3f4f6; border-radius: 10px; padding: 16px; }}
table {{ border-collapse: collapse; width: 100%; margin: 14px 0 24px; }}
th, td {{ border: 1px solid #d1d5db; padding: 8px; text-align: left; vertical-align: top; }}
th {{ background: #e5e7eb; }}</style></head><body>
<h1>Automation Asset Review Summary</h1>
<div class="grid">
<div class="card"><strong>Requirements</strong><br>{len(matrix_rows)}</div>
<div class="card"><strong>Cases With Findings</strong><br>{len(weak_cases)}</div>
<div class="card"><strong>Lib Findings</strong><br>{len(risky_lib)}</div>
</div>
<h2>Uncovered Requirements</h2>{_render_requirement_rows(uncovered)}
<h2>Potentially Misaligned Cases</h2>{_render_requirement_rows(misaligned)}
<h2>Low Quality Testcases</h2>{_render_case_rows(weak_cases)}
<h2>Fragile Or Unused Lib Capabilities</h2>{_render_lib_rows(risky_lib)}
</body></html>"""


def _render_requirement_rows(rows: list[RequirementCaseMatrixRow]) -> str:
    if not rows:
        return "<p>None.</p>"
    body = "".join(
        f"<tr><td>{row.requirement_id}</td><td>{row.mapped_case_id}</td><td>{row.alignment_status}</td><td>{row.risk_reason}</td></tr>"
        for row in rows
    )
    return f"<table><tr><th>Requirement</th><th>Case ID</th><th>Status</th><th>Risk</th></tr>{body}</table>"


def _render_case_rows(rows: list[TestCaseRecord]) -> str:
    if not rows:
        return "<p>None.</p>"
    body = "".join(
        f"<tr><td>{case.case_id}</td><td>{case.test_file}<br>{case.test_symbol}</td><td>{', '.join(case.review_flags)}</td></tr>"
        for case in rows
    )
    return f"<table><tr><th>Case ID</th><th>Location</th><th>Flags</th></tr>{body}</table>"


def _render_lib_rows(rows: list[LibCapabilityRecord]) -> str:
    if not rows:
        return "<p>None.</p>"
    body = "".join(
        f"<tr><td>{cap.capability_id}</td><td>{cap.capability_type}</td><td>{', '.join(cap.risk_flags)}</td></tr>"
        for cap in rows
    )
    return f"<table><tr><th>Lib Capability</th><th>Type</th><th>Flags</th></tr>{body}</table>"
