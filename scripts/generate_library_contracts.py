import json
from pathlib import Path

from app.schemas.application_kit import ApplicationKit, KitItem
from app.schemas.common import EvidenceRef
from app.schemas.dossier import UserProfile
from app.schemas.interview_session import InterviewPlan, InterviewSession
from app.schemas.library import LibraryJob, SavedRun
from app.schemas.report import FinalReport
from app.schemas.resume_variant import ResumeDocument, VariantDetail
from app.schemas.tracking import ApplicationStats, Attempt, Timeline
from app.schemas.workbench import ConditionResult

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "frontend" / "e2e" / "fixtures" / "library-contracts.json"
TS_OUTPUT = ROOT / "frontend" / "e2e" / "fixtures" / "library-contracts.ts"
REPORT = ROOT / "frontend" / "e2e" / "fixtures" / "report.json"
RESUME_ID = "00000000-0000-4000-8000-000000000001"
RUN_ID = "00000000-0000-4000-8000-000000000201"
JOB_IDS = ("00000000-0000-4000-8000-000000000101", "00000000-0000-4000-8000-000000000102")
VARIANT_ID = "00000000-0000-4000-8000-000000000301"
KIT_ID = "00000000-0000-4000-8000-000000000401"
ATTEMPT_ID = "00000000-0000-4000-8000-000000000501"
SESSION_ID = "00000000-0000-4000-8000-000000000601"
CREATED_AT = "2026-12-02T00:00:00Z"


def build_contract_fixtures() -> dict[str, object]:
    report = FinalReport.model_validate_json(REPORT.read_text(encoding="utf-8"))
    jobs = [
        LibraryJob(
            id=JOB_IDS[0],
            text="Backend intern\n本科/硕士在读\nPython",
            source="https://example.com/jobs/backend",
            title="Job 0",
            company="Example A",
            city="上海",
            interest="pending",
            note="",
            card_label="Backend intern",
            created_at=CREATED_AT,
            updated_at=CREATED_AT,
        ),
        LibraryJob(
            id=JOB_IDS[1],
            text="仅有标题的岗位",
            source=None,
            title="仅有标题的岗位",
            company="Example B",
            city=None,
            interest="pending",
            note="",
            card_label="仅有标题的岗位",
            created_at=CREATED_AT,
            updated_at=CREATED_AT,
        ),
    ]
    evidence = EvidenceRef(source_id="job:0", quote="本科/硕士在读", locator="line:2")
    profile = UserProfile()
    saved_run = SavedRun(
        id=RUN_ID,
        resume_id=RESUME_ID,
        resume_name="Current resume",
        created_at=CREATED_AT,
        job_count=2,
        status="success",
        jobs=jobs,
        report=report,
        conditions={
            0: [
                ConditionResult(key="education", status="fit", detail="学历符合", evidence=evidence)
            ]
        },
        detail_reports={},
    )
    variant = VariantDetail(
        id=VARIANT_ID,
        run_id=RUN_ID,
        job_index=0,
        job_id=JOB_IDS[0],
        resume_id=RESUME_ID,
        jd_digest="synthetic-jd-digest",
        source_digest="synthetic-source-digest",
        state="approved",
        revision=1,
        created_at=CREATED_AT,
        finalized_at=CREATED_AT,
        document=ResumeDocument(sections=[]),
        changes=[],
        fact_refs=[],
        template_id="general",
    )
    kit = ApplicationKit(
        id=KIT_ID,
        run_id=RUN_ID,
        job_index=0,
        job_id=JOB_IDS[0],
        variant_id=VARIANT_ID,
        variant_revision=1,
        revision=1,
        state="approved",
        created_at=CREATED_AT,
        items=[
            KitItem(
                item_id="greeting-0", kind="greeting", body="合成招呼语", status="ready", revision=1
            )
        ],
    )
    attempt = Attempt(id=ATTEMPT_ID, job_id=JOB_IDS[0], ordinal=1, revision=1)
    timeline = Timeline(job_id=JOB_IDS[0], attempts=[attempt], events=[], current_stage="ready")
    session = InterviewSession(
        id=SESSION_ID,
        run_id=RUN_ID,
        job_index=0,
        job_id=JOB_IDS[0],
        variant_id=VARIANT_ID,
        status="active",
        revision=1,
        plan=InterviewPlan(
            session_id=SESSION_ID,
            job_id=JOB_IDS[0],
            job_title="Job 0",
            source_label="合成历史报告",
            variant_id=VARIANT_ID,
            questions=[],
        ),
        turns=[],
        debrief=None,
        created_at=CREATED_AT,
    )
    stats = ApplicationStats(
        from_="2026-12-01T00:00:00+08:00",
        to="2027-01-01T00:00:00+08:00",
        cutoff="2026-12-28T12:00:00+08:00",
        included=0,
        unknown_date=0,
        distinct_jobs=0,
        pending=0,
        feedback_numerator=0,
        interview_numerator=0,
        offer_numerator=0,
        decided_offer_numerator=0,
        decided_offer_denominator=0,
        groups=[],
        excluded_reasons=[],
        sample_note="合成空样本",
    )
    models = {
        "profile": profile,
        "saved_run": saved_run,
        "variant": variant,
        "application_kit": kit,
        "attempt": attempt,
        "timeline": timeline,
        "session": session,
        "stats": stats,
    }
    return {key: json.loads(value.model_dump_json(by_alias=True)) for key, value in models.items()}


def render_typescript() -> str:
    payload = json.dumps(build_contract_fixtures(), ensure_ascii=False, indent=2)
    return (
        """// Generated by python -m scripts.generate_library_contracts; do not edit.
import type { UserProfile } from '../../src/dossier'
import type { SavedRun } from '../../src/library'
import type { VariantDetail } from '../../src/variants'
import type { ApplicationKit } from '../../src/kits'
import type { Attempt, Timeline, ApplicationStats } from '../../src/tracking'
import type { InterviewSession } from '../../src/interview'

export const libraryContracts: {
  profile: UserProfile
  saved_run: SavedRun
  variant: VariantDetail
  application_kit: ApplicationKit
  attempt: Attempt
  timeline: Timeline
  session: InterviewSession
  stats: ApplicationStats
} = """
        + payload
        + "\n"
    )


def main() -> None:
    OUTPUT.write_text(
        json.dumps(build_contract_fixtures(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    TS_OUTPUT.write_text(render_typescript(), encoding="utf-8")
    print("library.contracts.generated")


if __name__ == "__main__":
    main()
