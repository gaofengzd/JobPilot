"""File workflow regression tests use injected services, never a live model."""

import json

from fastapi.testclient import TestClient

from app.api.main import create_app
from tests.test_api import CapturingResumeParser, services
from tests.test_resume_parser import write_text_pdf


def test_upload_keeps_pdf_document_provenance(tmp_path):
    class Parser(CapturingResumeParser):
        def parse_document(self, document, *, request_id):
            self.document = document
            return super().parse_document(document, request_id=request_id)

    parser = Parser()
    pdf = tmp_path / "candidate.pdf"
    write_text_pdf(pdf, ["Skills: Python", "Built a Python API"])
    client = TestClient(create_app(services(resume_parser=parser)))
    response = client.post(
        "/agent/run-file",
        files={"file": ("candidate.pdf", pdf.read_bytes(), "application/pdf")},
        data={"payload": json.dumps({"raw_jobs": ["Python"], "need_advice": False})},
    )
    assert response.status_code == 200
    assert parser.document.locate_quote("Python") == "page:1 line:1"
    assert parser.source_ids == ["resume:candidate.pdf"]
    assert response.headers["x-request-id"] == response.json()["request_id"]


def test_file_validation_precedes_model_execution():
    parser = CapturingResumeParser()
    client = TestClient(create_app(services(resume_parser=parser)))
    for payload, filename, content, expected in [
        ("{}", "resume.txt", b"Python", 422),
        ("{bad", "resume.txt", b"Python", 422),
        ('{"raw_jobs":["Python","Docker"]}', "resume.txt", b"Python", 422),
        ('{"raw_jobs":["Python"]}', "resume.docx", b"Python", 400),
        ('{"raw_jobs":["Python"]}', "resume.txt", b"", 400),
        ('{"raw_jobs":["Python"]}', "resume.txt", b"x" * (5 * 1024 * 1024 + 1), 413),
    ]:
        response = client.post(
            "/agent/run-file", data={"payload": payload}, files={"file": (filename, content)}
        )
        assert response.status_code == expected, response.text
        assert response.headers.get("x-request-id")
    assert parser.source_ids == []


def test_text_workflow_request_id_and_cors():
    client = TestClient(create_app(services()))
    response = client.post(
        "/agent/run",
        json={"resume_text": "Built a Python API", "raw_jobs": ["Python"], "need_advice": False},
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 200
    assert response.headers["x-request-id"] == response.json()["request_id"]
    assert "X-Request-ID" in response.headers["access-control-expose-headers"]


def test_grounding_content_is_opt_in(monkeypatch):
    from app.core.logging import content_fields

    monkeypatch.delenv("LOG_CAPTURE_CONTENT", raising=False)
    assert "unsupported_preview" not in content_fields("private resume", prefix="unsupported")
    monkeypatch.setenv("LOG_CAPTURE_CONTENT", "true")
    assert (
        content_fields("private resume", prefix="unsupported")["unsupported_preview"]
        == "private resume"
    )


def test_json_job_limit_is_checked_before_parsing():
    parser = CapturingResumeParser()
    response = TestClient(create_app(services(resume_parser=parser))).post(
        "/agent/run", json={"resume_text": "Built a Python API", "raw_jobs": ["Python", "Docker"]}
    )
    assert response.status_code == 422
    assert parser.source_ids == []


def test_live_acceptance_uses_json_contract_semantics():
    from app.schemas.report import FinalReport

    response = TestClient(create_app(services())).post(
        "/agent/run", json={"resume_text": "Built a Python API", "raw_jobs": ["Python"]}
    )
    # JSON object keys are strings; JSON-mode validation restores strict int keys.
    report = FinalReport.model_validate_json(response.content)
    assert report.status == "success"
    assert 0 in report.job_gaps


def test_cli_graph_context_is_propagated_and_restored():
    from app.core.logging import request_id_context
    from app.graph.workflow import _logged_node

    observed = []

    def node(state):
        observed.append(request_id_context.get())
        return {}

    before = request_id_context.get()
    _logged_node("test", node)({"request_id": "cli-request"})
    assert observed == ["cli-request"]
    assert request_id_context.get() == before


def test_graph_context_restored_after_failure():
    import pytest

    from app.core.logging import request_id_context
    from app.graph.workflow import _logged_node

    def node(state):
        assert request_id_context.get() == "failed-request"
        raise RuntimeError("synthetic failure")

    before = request_id_context.get()
    with pytest.raises(RuntimeError):
        _logged_node("test", node)({"request_id": "failed-request"})
    assert request_id_context.get() == before
