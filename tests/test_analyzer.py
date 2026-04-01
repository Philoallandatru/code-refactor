from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from code_refactor.cli import run_analysis


class AnalyzerTestCase(unittest.TestCase):
    def test_end_to_end_analysis(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo_path = tmp_path / "repo"
            tests_path = repo_path / "tests"
            lib_path = repo_path / "lib"
            tests_path.mkdir(parents=True)
            lib_path.mkdir(parents=True)

            (lib_path / "user_flow.py").write_text(
                """
import time

class UserPage:
    def click_submit(self):
        time.sleep(1)
        return True

def wait_for_ready():
    time.sleep(2)
    return True
""",
                encoding="utf-8",
            )
            (tests_path / "test_user_flow.py").write_text(
                '''
import pytest
from lib.user_flow import UserPage

@pytest.mark.case_id("C123")
def test_submit_user():
    page = UserPage()
    page.click_submit()
    assert True
''',
                encoding="utf-8",
            )
            requirements = tmp_path / "requirements.csv"
            requirements.write_text(
                "requirement_id,requirement_title,requirement_text,case_id,feature,module\n"
                "REQ-1,Submit user,Submit user should succeed and handle invalid data,C123,user,user_flow\n"
                "REQ-2,Missing case,Deletion should be denied,C999,user,user_flow\n",
                encoding="utf-8",
            )

            output_dir = tmp_path / "out"
            run_analysis(repo_path, requirements, output_dir)

            matrix = json.loads((output_dir / "requirement_case_matrix.json").read_text(encoding="utf-8"))
            case_review = json.loads((output_dir / "case_review.json").read_text(encoding="utf-8"))
            lib_review = json.loads((output_dir / "lib_review.json").read_text(encoding="utf-8"))

            self.assertEqual(len(matrix), 2)
            self.assertTrue(any(row["requirement_id"] == "REQ-2" and row["alignment_status"] == "not_covered" for row in matrix))
            self.assertTrue(any(item["case_id"] == "C123" for item in case_review))
            self.assertTrue(any(item["lib_capability"].endswith("UserPage") for item in lib_review))
            self.assertTrue((output_dir / "summary.html").exists())


if __name__ == "__main__":
    unittest.main()
