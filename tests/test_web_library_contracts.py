import json

import pytest
from pydantic import ValidationError

from app.schemas.application_kit import ApplicationKit
from app.schemas.dossier import UserProfile
from app.schemas.interview_session import InterviewSession
from app.schemas.library import SavedRun
from app.schemas.resume_variant import VariantDetail
from app.schemas.tracking import ApplicationStats, Attempt, Timeline
from scripts.generate_library_contracts import (
    OUTPUT,
    TS_OUTPUT,
    build_contract_fixtures,
    render_typescript,
)

MODELS = {
    "profile": UserProfile,
    "saved_run": SavedRun,
    "variant": VariantDetail,
    "application_kit": ApplicationKit,
    "attempt": Attempt,
    "timeline": Timeline,
    "session": InterviewSession,
    "stats": ApplicationStats,
}


@pytest.mark.parametrize(("key", "model"), MODELS.items())
def test_frontend_fixture_matches_pydantic_serialization(key, model):
    fixture = json.loads(OUTPUT.read_text(encoding="utf-8"))[key]
    validated = model.model_validate_json(json.dumps(fixture, ensure_ascii=False))
    assert json.loads(validated.model_dump_json(by_alias=True)) == fixture


def test_frontend_fixture_is_regenerable_without_hidden_defaults():
    assert json.loads(OUTPUT.read_text(encoding="utf-8")) == build_contract_fixtures()
    assert TS_OUTPUT.read_text(encoding="utf-8") == render_typescript()
    profile = build_contract_fixtures()["profile"]
    assert profile["preferences"] == {
        "city": None,
        "days_per_week": None,
        "months": None,
        "available_from": None,
    }
    assert profile["contact"] == {"phone": None, "email": None, "wechat": None, "city": None}
    assert "from_" in build_contract_fixtures()["stats"]
    assert "from" not in build_contract_fixtures()["stats"]


def test_saved_run_and_stats_reject_wrong_alias_or_missing_snapshot_fields():
    fixture = build_contract_fixtures()
    with pytest.raises(ValidationError):
        SavedRun.model_validate(
            {key: value for key, value in fixture["saved_run"].items() if key != "jobs"}
        )
    with pytest.raises(ValidationError):
        ApplicationStats.model_validate({**fixture["stats"], "from": fixture["stats"]["from_"]})
