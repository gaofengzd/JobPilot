"""Regression tests covering high- and medium-priority audit fixes."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Lock
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app.agents.reflection import Reflection
from app.agents.resume_optimizer import (
    ResumeOptimizer,
    _ResumeSuggestionsDraft,
    _SuggestionDraftItem,
)
from app.api.dependencies import ApiServices
from app.api.main import create_app
from app.business.batch_analyzer import BatchAnalyzer
from app.business.education import compare_education
from app.business.workbench import compare_conditions, prepare_application
from app.core.config import Settings
from app.core.exceptions import ModelCallError
from app.graph.nodes import WorkflowDependencies, WorkflowNodes
from app.graph.state import create_initial_state
from app.schemas.candidate import CandidateProfile, Education, Project
from app.schemas.common import EvidenceRef
from app.schemas.gap import SkillGap
from app.schemas.job import JobProfile
from app.schemas.library import JobDraft
from app.schemas.match import MatchResult
from app.schemas.pros_cons import JobPoint, JobProsCons
from app.schemas.report import FinalReport, ResumeSuggestion
from app.schemas.workbench import Preferences
from app.services.job_import import PublicJobImporter, html_text
from app.services.library import LibraryStore
from app.utils.resume_files import ResumeDocument


def test_library_store_uses_wal_and_caches_schema_init(tmp_path):
    store = LibraryStore(tmp_path / "library.sqlite3")
    assert store.jobs() == []
    with sqlite3.connect(store.path) as db:
        mode = db.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode.lower() == "wal"
    initial_version = store._schema_version
    assert initial_version is not None
    # Subsequent read-only calls reuse the cached schema version without re-running DDL.
    assert store.resumes() == []
    assert store._schema_version == initial_version


def test_lever_html_preserves_generics_and_escaped_script_text():
    raw_lever_html = (
        "<p>Experience with List&lt;String&gt; and &lt;script&gt; tags in docs.</p>"
        "<script>ignored_js()</script><p>Tail line</p>"
    )
    extracted = html_text(raw_lever_html)
    assert "List<String>" in extracted
    assert "<script> tags in docs." in extracted
    assert "ignored_js" not in extracted
    assert "Tail line" in extracted

    encoded_greenhouse_html = "&lt;p&gt;Build Python APIs&lt;/p&gt;"
    assert html_text(encoded_greenhouse_html, unescape_html=True) == "Build Python APIs"


def test_public_job_search_skips_malformed_items():
    payload = {
        "jobs": [
            {"id": "101", "title": "Broken", "location": "not-a-dict"},
            {"id": "102", "title": "Python Intern", "location": {"name": "Beijing"}},
        ]
    }
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=json.dumps(payload)))
    importer = PublicJobImporter(transport=transport)
    results = importer.search("https://boards.greenhouse.io/demo", "Python")
    assert len(results) == 1
    assert results[0]["title"] == "Python Intern"


def test_job_card_label_rejects_oversized_payload(tmp_path):
    client = TestClient(create_app(library_path=tmp_path / "lib.sqlite3"))
    job = client.post("/library/jobs", json={"text": "Title: Backend\nPython"}).json()
    response = client.patch(
        f"/library/jobs/{job['id']}/label",
        json={"label": "A" * 2001},
    )
    assert response.status_code == 422


def test_generate_detail_deduplicates_concurrent_requests(tmp_path):
    path = tmp_path / "lib.sqlite3"
    store = LibraryStore(path)
    resume = store.add_resume(
        "demo.txt",
        ResumeDocument(source_id="resume:demo", text="Python", lines=(("line:1", "Python"),)),
        activate=True,
    )
    job = store.add_job(JobDraft(text="Title: Backend\nRequired skills: Python"))

    candidate = CandidateProfile(
        skills=["Python"],
        evidence=[EvidenceRef(source_id="resume:demo", quote="Python", locator="line:1")],
    )
    job_profile = JobProfile(
        job_index=0,
        title="Backend",
        required_skills=["Python"],
        evidence=[
            EvidenceRef(source_id="job:0", quote="Required skills: Python", locator="line:2")
        ],
    )
    match = MatchResult(
        job_index=0,
        matched_required_skills=["Python"],
        missing_required_skills=[],
        matched_preferred_skills=[],
        missing_preferred_skills=[],
        required_skill_coverage=1.0,
        preferred_skill_coverage=0.0,
        project_similarity=0.0,
        project_similarity_available=False,
        evidence=[],
        score=100.0,
    )
    base_report = FinalReport(
        request_id=str(uuid4()),
        status="success",
        candidate_profile=candidate,
        job_profiles=[job_profile],
        match_results=[match],
        selected_job_index=0,
    )
    saved = store.add_run(resume.id, resume.name, [job], base_report, {})

    calls = 0
    calls_lock = Lock()
    barrier = Barrier(2)

    class SlowWorkflow:
        def invoke(self, state):
            nonlocal calls
            with calls_lock:
                calls += 1
            return {
                "final_report": base_report.model_copy(update={"request_id": state["request_id"]})
            }

    services = ApiServices(
        settings=Settings(llm_model="m", llm_api_key="k"),
        resume_parser=object(),
        jd_analyzer=object(),
        matching_engine=object(),
        batch_analyzer=BatchAnalyzer(),
        workflow=SlowWorkflow(),
    )
    app = create_app(services=services, library_path=path)

    def hit():
        barrier.wait()
        with TestClient(app) as client:
            return client.post(f"/library/runs/{saved.id}/detail/0").status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(lambda _: hit(), range(2)))

    assert statuses == [200, 200]
    assert calls == 1


def test_workbench_strict_only_bullet_city_and_dedup():
    checks = compare_conditions(
        "仅限每周至少到岗 4 天\n- 工作地点：北京海淀区\nLocation: Beijing",
        Preferences(city="北京", days_per_week=3),
        0,
    )
    by_key = {item.key: item for item in checks}
    assert by_key["days_per_week"].status == "conflict"
    assert by_key["city"].status == "fit"

    candidate = CandidateProfile(
        skills=["Python", "FastAPI"],
        evidence=[
            EvidenceRef(
                source_id="resume:1", quote="使用 Python 和 FastAPI 开发接口", locator="line:1"
            )
        ],
    )
    job = JobProfile(
        job_index=0,
        title="Backend",
        required_skills=["Python"],
        preferred_skills=["FastAPI"],
        evidence=[EvidenceRef(source_id="job:0", quote="Python, FastAPI", locator="line:1")],
    )
    match = MatchResult(
        job_index=0,
        matched_required_skills=["Python"],
        missing_required_skills=[],
        matched_preferred_skills=["FastAPI"],
        missing_preferred_skills=[],
        required_skill_coverage=1.0,
        preferred_skill_coverage=1.0,
        project_similarity=0.0,
        project_similarity_available=False,
        evidence=[],
        score=100.0,
    )
    report = FinalReport(
        request_id="req-1",
        status="success",
        candidate_profile=candidate,
        job_profiles=[job],
        match_results=[match],
        selected_job_index=0,
    )
    prep = prepare_application(report, 0, [])
    assert prep.intro.count("Python") == 1
    assert prep.intro.count("FastAPI") == 1


def test_education_rules_enrolled_or_graduated_cohort_and_english_boundary():
    doc = ResumeDocument(
        source_id="resume:1",
        text="Education\nExample Univ Bachelor\nExperience\nScrum Master",
        lines=(
            ("line:1", "Education"),
            ("line:2", "Example Univ Bachelor"),
            ("line:3", "Experience"),
            ("line:4", "Scrum Master"),
        ),
    )
    candidate = CandidateProfile(
        education=[Education(degree="本科")],
        evidence=[
            EvidenceRef(source_id="resume:1", quote="Example Univ Bachelor", locator="line:2")
        ],
    )
    conflict = compare_education("硕士及以上学历", "硕士及以上学历", candidate, doc, 0)
    assert conflict is not None and conflict.status == "conflict"
    assert conflict.additional_evidence

    cohort = compare_education(
        "学历要求：2026届本科毕业", "学历要求：2026届本科毕业", candidate, doc, 0
    )
    assert cohort is not None and cohort.status == "unknown"

    grad_doc = ResumeDocument(
        source_id="resume:2",
        text="教育经历\n示例大学 本科 已毕业",
        lines=(("line:1", "教育经历"), ("line:2", "示例大学 本科 已毕业")),
    )
    grad_candidate = CandidateProfile(
        education=[Education(degree="本科", end_date="已毕业")],
        evidence=[
            EvidenceRef(source_id="resume:2", quote="示例大学 本科 已毕业", locator="line:2")
        ],
    )
    both = compare_education(
        "学历要求：本科在读或已毕业", "学历要求：本科在读或已毕业", grad_candidate, grad_doc, 0
    )
    assert both is not None and both.status == "fit"


def test_resume_optimizer_uses_project_technologies_and_word_boundaries():
    candidate = CandidateProfile(
        skills=["JavaScript"],
        projects=[
            Project(
                name="API Platform",
                description="Built service with Python",
                technologies=["Python"],
                achievements=[],
            )
        ],
        evidence=[
            EvidenceRef(
                source_id="resume:1", quote="Built frontend with JavaScript", locator="line:1"
            ),
            EvidenceRef(source_id="resume:1", quote="Built service with Python", locator="line:2"),
        ],
    )
    job = JobProfile(
        job_index=0,
        title="Backend",
        required_skills=["Python", "Java"],
        evidence=[EvidenceRef(source_id="job:0", quote="Required: Python, Java", locator="line:1")],
    )
    suggestions = ResumeOptimizer().optimize(candidate, job, [])
    assert len(suggestions) == 1
    assert "Python" in suggestions[0].suggested_text
    assert "JavaScript" not in suggestions[0].suggested_text


def test_reflection_skill_gap_failure_preserves_independent_pros_cons():
    nodes = WorkflowNodes(
        WorkflowDependencies(
            resume_parser=object(),
            jd_analyzer=object(),
            matching_engine=object(),
            gap_analyzer=object(),
            batch_analyzer=BatchAnalyzer(),
            learning_planner=object(),
            resume_optimizer=ResumeOptimizer(),
            reflection=Reflection(),
        )
    )
    state = create_initial_state(resume_text="Python", raw_jobs=["Title: Dev"])
    point = JobProsCons(
        job_index=0,
        pros=[
            JobPoint(
                summary="弹性办公",
                detail="支持弹性办公",
                evidence=[EvidenceRef(source_id="job:0", quote="支持弹性办公", locator="line:1")],
            )
        ],
    )
    state["pros_cons"] = [point]
    state["repair_target"] = "skill_gaps"
    state["validation_issues"] = ["skill_gaps:Docker:missing JD support"]
    state["retry_count"] = 2

    updates = nodes.finalize_reflection_failure(state)
    assert "pros_cons" not in updates


def test_resume_optimizer_llm_filters_stack_lines_and_blocks_bad_rewrites():
    captured_payloads = []

    class FakeLLM:
        def structured(self, schema, *, instruction, text, request_id):
            captured_payloads.append(json.loads(text))
            return _ResumeSuggestionsDraft(
                suggestions=[
                    # Valid substantive rewrite with explicit placeholder
                    _SuggestionDraftItem(
                        evidence_index=0,
                        suggested_text=(
                            "主导基于 Python 与 Pydantic 的结构化校验与日志模块开发，"
                            "提升接口稳定性（[待补充：接口数量或异常拦截率]）。"
                        ),
                        reason=(
                            "对齐岗位工程规范要求，前置 Pydantic 校验与日志实践，删去入门语法描述。"
                        ),
                        questions_to_confirm=[
                            "该模块覆盖了多少个核心接口？建议补充真实可核实的测试数据。",
                            "岗位还要求 Kubernetes，可基于当前 Docker 项目先完成"
                            "最小 K8s 部署练习再写入简历。",
                        ],
                    ),
                    # Invalid: invents a number (45%) absent from resume
                    _SuggestionDraftItem(
                        evidence_index=1,
                        suggested_text="基于 FastAPI 重构核心服务，接口吞吐量提升 45%。",
                        reason="补充性能指标。",
                        questions_to_confirm=[],
                    ),
                    # Invalid: claims forbidden missing gap skill Kubernetes
                    _SuggestionDraftItem(
                        evidence_index=2,
                        suggested_text="使用 Python 与 Kubernetes 部署后端服务。",
                        reason="对齐岗位要求。",
                        questions_to_confirm=[],
                    ),
                ]
            )

    candidate = CandidateProfile(
        skills=["Python", "FastAPI", "Pydantic", "Docker"],
        projects=[
            Project(
                name="JobPilot",
                description="使用 Python、Pydantic 和 FastAPI 开发岗位分析服务",
                technologies=["Python", "FastAPI", "Pydantic"],
                achievements=[],
            )
        ],
        evidence=[
            EvidenceRef(
                source_id="resume:1",
                quote="技术栈：Python+MySQL+Redis+Docker",
                locator="line:1",
            ),
            EvidenceRef(
                source_id="resume:1",
                quote="熟悉 Python 核心语法，掌握 Pydantic 数据建模校验与日志管理",
                locator="line:2",
            ),
            EvidenceRef(
                source_id="resume:1",
                quote="使用 FastAPI 搭建后端接口服务并完成单元测试",
                locator="line:3",
            ),
            EvidenceRef(
                source_id="resume:1",
                quote="使用 Docker 打包应用并在本地验证部署流程",
                locator="line:4",
            ),
        ],
    )
    job = JobProfile(
        job_index=0,
        title="Backend Engineer",
        required_skills=["Python", "FastAPI", "Kubernetes"],
        responsibilities=["负责高稳定后端接口设计与工程化落地"],
        evidence=[
            EvidenceRef(
                source_id="job:0", quote="Required: Python, FastAPI, Kubernetes", locator="line:1"
            )
        ],
    )
    gaps = [
        SkillGap(
            skill="Kubernetes",
            requirement_type="required",
            reason="简历中未提及该岗位必需技能。",
            evidence_status="not_mentioned",
            jd_evidence=[EvidenceRef(source_id="job:0", quote="Kubernetes", locator="line:1")],
            priority=1,
        )
    ]

    suggestions = ResumeOptimizer(FakeLLM()).optimize(candidate, job, gaps, request_id="req-opt")
    sent_texts = [item["text"] for item in captured_payloads[0]["evidence_items"]]
    assert "技术栈：Python+MySQL+Redis+Docker" not in sent_texts
    assert len(suggestions) == 1
    assert "[待补充：" in suggestions[0].suggested_text
    assert "45%" not in suggestions[0].suggested_text
    assert "Kubernetes" not in suggestions[0].suggested_text


def test_resume_optimizer_llm_error_degrades_to_empty():
    class FailingLLM:
        def structured(self, schema, *, instruction, text, request_id):
            raise ModelCallError("timeout")

    candidate = CandidateProfile(
        skills=["Python"],
        evidence=[
            EvidenceRef(
                source_id="resume:1",
                quote="使用 Python 开发数据清洗脚本与后端接口",
                locator="line:1",
            )
        ],
    )
    job = JobProfile(job_index=0, title="Backend", required_skills=["Python"])
    assert ResumeOptimizer(FailingLLM()).optimize(candidate, job, []) == []


def test_reflection_rejects_unverified_numbers_and_excess_suggestions():
    ev = EvidenceRef(source_id="resume:1", quote="使用 Python 开发后端接口", locator="line:1")
    candidate = CandidateProfile(skills=["Python"], evidence=[ev])
    job = JobProfile(
        job_index=0,
        title="Backend",
        required_skills=["Python"],
        evidence=[EvidenceRef(source_id="job:0", quote="Python", locator="line:1")],
    )
    match = MatchResult(
        job_index=0,
        matched_required_skills=["Python"],
        missing_required_skills=[],
        matched_preferred_skills=[],
        missing_preferred_skills=[],
        required_skill_coverage=1.0,
        preferred_skill_coverage=0.0,
        project_similarity=0.0,
        project_similarity_available=False,
        evidence=[],
        score=100.0,
    )
    state = create_initial_state(resume_text="Python", raw_jobs=["Python"])
    state["candidate_profile"] = candidate
    state["job_profiles"] = [job]
    state["match_results"] = [match]
    state["resume_suggestions"] = [
        ResumeSuggestion(
            original_text=ev.quote,
            suggested_text="使用 Python 开发高并发后端接口，延迟降低 60%。",
            reason="量化结果",
            candidate_evidence=[ev],
        )
    ] * 4

    issues = Reflection().validate(state)
    assert any("exceeds limit of 3" in item for item in issues)
    assert any("unverified numbers" in item for item in issues)
