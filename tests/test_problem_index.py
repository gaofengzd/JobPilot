import json
from pathlib import Path

from scripts.check_problem_index import (
    INDEX,
    REQUIRED_REVIEW_IDS,
    ROOT,
    check_problem_index,
    validate_problem_index,
)


def test_review_problem_ids_are_registered_with_executable_coverage():
    data = json.loads((ROOT / INDEX).read_text(encoding="utf-8"))
    assert {item["id"] for item in data if item.get("round")} == REQUIRED_REVIEW_IDS
    assert check_problem_index(ROOT) == []


def test_problem_index_rejects_duplicate_and_nonexistent_coverage(tmp_path: Path):
    valid = json.loads((ROOT / INDEX).read_text(encoding="utf-8"))
    covered = next(item for item in valid if item.get("status") == "covered")
    duplicate = [*valid, covered]
    assert "duplicate problem id: fixture-profile" in validate_problem_index(duplicate, ROOT)
    broken = [
        {**item, "test": "tests/missing.py::missing"} if item.get("round") else item
        for item in valid
    ]
    assert any("missing test file" in error for error in validate_problem_index(broken, ROOT))
