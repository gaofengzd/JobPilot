"""Grounding guarantees for interview plans and practice (R13.1–13.6)."""

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.business.interview_plan import build_plan
from app.schemas.common import EvidenceRef
from app.schemas.library import JobDraft
from app.services.library import LibraryStore
from app.utils.resume_files import ResumeDocument
from tests.test_api import services
from tests.test_interview_sessions import build_run, client


def _plan_text(plan) -> str:
    parts = [plan.source_label, plan.job_title]
    for question in plan.questions:
        parts.append(question.prompt)
        parts.extend(question.outline)
        parts.extend(step.prompt for step in question.star)
        parts.extend(question.missing_fields)
        parts.extend(ref.quote for ref in question.jd_refs)
    return "\n".join(parts)


def test_plan_never_fabricates_skill_or_metric(tmp_path):
    run, _ = build_run(tmp_path)
    report = run.report
    plan = build_plan(
        report,
        0,
        session_id=run.id,
        job_id=run.jobs[0].id,
        source_label="无实投版本",
        variant_id=None,
        fact_refs=[],
        conditions=[],
        company_notes=[],
    )
    text = _plan_text(plan)
    assert "Docker" not in text
    assert "提速" not in text
    assert "20%" not in text


def test_missing_result_is_flagged_not_guessed(tmp_path):
    run, _ = build_run(tmp_path)
    plan = build_plan(
        run.report,
        0,
        session_id=run.id,
        job_id=run.jobs[0].id,
        source_label="无实投版本",
        variant_id=None,
        fact_refs=[],
        conditions=[],
        company_notes=[],
    )
    flagged = [q for q in plan.questions if q.missing_fields]
    assert flagged
    assert any("结果" in field for q in flagged for field in q.missing_fields)


def test_attempt_without_variant_rejected(tmp_path):
    run, job = build_run(tmp_path)
    c = client(tmp_path)
    attempt = c.post(f"/library/applications/{job.id}/attempts", json={}).json()
    resp = c.post("/library/interview-sessions", json={"attempt_id": attempt["id"]})
    assert resp.status_code == 422


def test_cross_question_answer_rejected(tmp_path):
    run, _ = build_run(tmp_path)
    c = client(tmp_path)
    session = c.post(
        "/library/interview-sessions", json={"run_id": str(run.id), "job_index": 0}
    ).json()
    resp = c.post(
        f"/library/interview-sessions/{session['id']}/answers",
        json={"question_id": "q-not-exist", "answer": "随便回答"},
    )
    assert resp.status_code == 422


def test_practice_does_not_touch_tracking(tmp_path):
    run, job = build_run(tmp_path)
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    c.post(f"/library/variants/{variant['id']}/approve")
    attempt = c.post(
        f"/library/applications/{job.id}/attempts",
        json={"variant_id": variant["id"], "variant_revision": variant["revision"]},
    ).json()
    c.post(
        f"/library/attempts/{attempt['id']}/events",
        json={"kind": "submitted", "occurred_at": "2026-01-05T09:00:00Z", "expected_revision": 1},
    )
    before = c.get(f"/library/applications/{job.id}/timeline").json()
    before_event_count = len(before["events"])

    session = c.post(
        "/library/interview-sessions", json={"run_id": str(run.id), "job_index": 0}
    ).json()
    qid = session["plan"]["questions"][0]["question_id"]
    c.post(
        f"/library/interview-sessions/{session['id']}/answers",
        json={"question_id": qid, "answer": "我用 Python 实现了检索接口。"},
    )
    c.post(f"/library/interview-sessions/{session['id']}/debrief", json={"reflection": "复盘"})

    after = c.get(f"/library/applications/{job.id}/timeline").json()
    assert len(after["events"]) == before_event_count
    assert [e["kind"] for e in after["events"]] == [e["kind"] for e in before["events"]]


def test_same_company_notes_not_confused(tmp_path):
    store = LibraryStore(tmp_path / "notes.sqlite3")
    store.add_resume(
        "CV",
        ResumeDocument(source_id="resume:test", text="x", lines=(("line:1", "x"),)),
        activate=False,
    )
    a = store.add_job(JobDraft(text="JD-A", source=None, title="后端", company="甲公司"))
    b = store.add_job(JobDraft(text="JD-B", source=None, title="前端", company="甲公司"))
    c = TestClient(create_app(services(), library_path=tmp_path / "notes.sqlite3"))
    c.post(
        f"/library/jobs/{a.id}/company-notes",
        json={"title": "业务", "excerpt": "云服务", "observed_on": "2026-12-21"},
    )
    assert len(c.get(f"/library/jobs/{a.id}/company-notes").json()) == 1
    assert c.get(f"/library/jobs/{b.id}/company-notes").json() == []


def test_conflicting_notes_both_listed(tmp_path):
    run, job = build_run(tmp_path)
    c = client(tmp_path)
    c.post(
        f"/library/jobs/{job.id}/company-notes",
        json={
            "title": "规模",
            "excerpt": "约 500 人",
            "observed_on": "2026-12-20",
            "category": "unverified",
        },
    )
    c.post(
        f"/library/jobs/{job.id}/company-notes",
        json={
            "title": "规模",
            "excerpt": "约 2000 人",
            "observed_on": "2026-12-21",
            "category": "unverified",
        },
    )
    notes = c.get(f"/library/jobs/{job.id}/company-notes").json()
    assert len(notes) == 2  # 冲突来源并列，不做合并或编造


def test_local_feedback_never_calls_model(tmp_path):
    from app.agents.interview_coach import feedback_for
    from app.schemas.interview_session import PlanQuestion

    question = PlanQuestion(
        question_id="q-project-0",
        category="project",
        prompt="请用一个例子说明你怎样使用 Python 解决问题。",
        jd_refs=[EvidenceRef(source_id="job:0", quote="要求 Python", locator="line:1")],
        outline=["说明项目目标"],
        star=[],
        missing_fields=[],
    )
    result = feedback_for(
        question, "我用 Python 实现检索接口，性能提速 50%。", "assisted", llm=None
    )
    assert result is not None
    # 未在题目证据中的数字被标记为待核实，而不是当作有据内容。
    assert any("50" in item for item in result.unverified)


def test_local_feedback_uses_personal_evidence_not_jd_metrics():
    from app.agents.interview_coach import local_feedback
    from app.schemas.interview_session import PlanQuestion, StarStep

    jd = EvidenceRef(source_id="job:0", quote="降低20%", locator="line:1")
    personal = EvidenceRef(source_id="resume:a", quote="降低8%", locator="line:2")
    question = PlanQuestion(
        question_id="q1",
        category="project",
        prompt="介绍优化结果",
        jd_refs=[jd],
        star=[StarStep(label="result", prompt="结果", evidence=[personal])],
    )
    jd_answer = local_feedback(question, "我降低20%")
    personal_answer = local_feedback(question, "我降低8%")
    assert jd_answer.grounded == []
    assert "20%" in jd_answer.unverified
    assert personal_answer.grounded == ["降低8%"]
    assert personal_answer.unverified == []


def test_assisted_feedback_uses_typed_structured_adapter_and_keeps_local_unverified():
    from app.agents.interview_coach import feedback_for
    from app.schemas.interview_session import PlanQuestion, StarStep

    class FakeLLM:
        def structured(self, schema, **kwargs):
            assert kwargs["private"] is True
            return schema(
                grounded=["不应升级"], suggestions=["建议"], unverified=[], follow_up=None
            )

    personal = EvidenceRef(source_id="resume:a", quote="降低8%", locator="line:2")
    question = PlanQuestion(
        question_id="q1",
        category="project",
        prompt="介绍优化结果",
        star=[StarStep(label="result", prompt="结果", evidence=[personal])],
    )
    result = feedback_for(question, "我降低20%", "assisted", FakeLLM())
    assert result.grounded == []
    assert result.unverified == ["20%"]
