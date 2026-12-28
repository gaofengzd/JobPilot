import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = Path("eval/datasets/workbench_regressions.json")
REQUIRED_REVIEW_IDS = {
    "fixture-profile",
    "fixture-run-jobs",
    "kit-local-zero-llm",
    "answer-scope-expired",
    "debrief-sensitive-copy",
    "guard-cjk-number",
    "variant-stale-guard",
    "variant-reject-fragment",
    "kit-repeated-channel",
    "kit-placeholder-export",
    "approval-picker-refresh",
    "kit-draft-attempt",
    "board-legacy-stage",
    "board-out-of-order",
    "event-key-date",
    "reminder-postpone",
    "interview-evidence-owner",
    "note-missing-refresh",
    "usage-repair-accounting",
}


def validate_problem_index(data: list[dict], root: Path) -> list[str]:
    errors: list[str] = []
    counts = Counter(item.get("id") for item in data)
    errors.extend(f"duplicate problem id: {key}" for key, count in counts.items() if count > 1)
    review_items = {item.get("id"): item for item in data if item.get("round")}
    for missing in sorted(REQUIRED_REVIEW_IDS - review_items.keys()):
        errors.append(f"missing review problem id: {missing}")
    for identity, item in review_items.items():
        if item.get("status") == "covered" and not item.get("test"):
            errors.append(f"covered problem has no executable test: {identity}")
        for field in ("test", "related_test"):
            reference = item.get(field)
            if not reference:
                continue
            path_text, separator, node = reference.partition("::")
            path = root / path_text
            if not path.is_file():
                errors.append(f"{identity}: missing test file {path_text}")
            elif separator and node not in path.read_text(encoding="utf-8"):
                errors.append(f"{identity}: missing test node {node}")
    return errors


def check_problem_index(root: Path) -> list[str]:
    return validate_problem_index(json.loads((root / INDEX).read_text(encoding="utf-8")), root)


def main() -> int:
    data = json.loads((ROOT / INDEX).read_text(encoding="utf-8"))
    errors = check_problem_index(ROOT)
    if errors:
        print("\n".join(errors))
        return 1
    review = [item for item in data if item.get("round")]
    covered = sum(item.get("status") == "covered" for item in review)
    print(
        f"Problem index passed: {len(review)} review cases, "
        f"{covered} covered, {len(review) - covered} pending"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
