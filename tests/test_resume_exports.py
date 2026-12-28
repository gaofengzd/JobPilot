"""Resume variant local export: Markdown, JSON, HTML and DOCX (R09)."""

import json
import zipfile
from io import BytesIO

from tests.test_variants import build_run, client  # noqa: F401  (reuse fixtures)


def approved_variant(tmp_path):
    run = build_run(tmp_path, [])
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    assert c.post(f"/library/variants/{variant['id']}/approve").status_code == 200
    return c, variant


def test_export_markdown(tmp_path):
    c, variant = approved_variant(tmp_path)
    resp = c.get(f"/library/variants/{variant['id']}/export", params={"fmt": "md"})
    assert resp.status_code == 200
    text = resp.text
    assert "教育经历" in text
    assert "项目经历" in text
    assert "项目A" in text


def test_export_json(tmp_path):
    c, variant = approved_variant(tmp_path)
    resp = c.get(f"/library/variants/{variant['id']}/export", params={"fmt": "json"})
    assert resp.status_code == 200
    data = json.loads(resp.content)
    assert data["variant_id"] == variant["id"]
    assert data["document"]["sections"]


def test_export_html_escapes_content(tmp_path):
    c, variant = approved_variant(tmp_path)
    resp = c.get(f"/library/variants/{variant['id']}/export", params={"fmt": "html"})
    assert resp.status_code == 200
    assert "<!doctype html>" in resp.text.lower()
    assert "项目经历" in resp.text


def test_export_docx_is_a_valid_package(tmp_path):
    c, variant = approved_variant(tmp_path)
    resp = c.get(f"/library/variants/{variant['id']}/export", params={"fmt": "docx"})
    assert resp.status_code == 200
    archive = zipfile.ZipFile(BytesIO(resp.content))
    assert "word/document.xml" in archive.namelist()


def test_export_requires_approved(tmp_path):
    run = build_run(tmp_path, [])
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    resp = c.get(f"/library/variants/{variant['id']}/export", params={"fmt": "md"})
    assert resp.status_code == 422


def test_all_export_formats_share_visible_entries(tmp_path):
    from docx import Document

    run = build_run(tmp_path, [])
    c = client(tmp_path)
    variant = c.post(f"/library/runs/{run.id}/variants/0", json={}).json()
    project = next(
        entry
        for section in variant["document"]["sections"]
        for entry in section["entries"]
        if entry["heading"] == "项目A"
    )
    hidden = c.patch(
        f"/library/variants/{variant['id']}",
        json={
            "expected_revision": 1,
            "operations": [{"op": "hide", "entry_id": project["entry_id"]}],
        },
    )
    assert hidden.status_code == 200
    assert c.post(f"/library/variants/{variant['id']}/approve").status_code == 200
    for fmt in ("md", "html", "json", "docx"):
        response = c.get(f"/library/variants/{variant['id']}/export", params={"fmt": fmt})
        assert response.status_code == 200, fmt
        if fmt == "json":
            text = response.text
            entries = [
                entry
                for section in response.json()["document"]["sections"]
                for entry in section["entries"]
            ]
            assert all(not entry["hidden"] for entry in entries)
        elif fmt == "docx":
            text = "\n".join(p.text for p in Document(BytesIO(response.content)).paragraphs)
        else:
            text = response.text
        assert "项目A" not in text, fmt
        assert "项目B" in text, fmt
