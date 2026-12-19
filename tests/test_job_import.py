"""Test the public import boundary and local OCR with synthetic input."""

from io import BytesIO

import httpx
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

from app.api.main import create_app
from app.services.job_import import PublicJobImporter


def test_link_preview_search_and_unsupported_url(tmp_path):
    seen = []

    def respond(request):
        seen.append(str(request.url))
        assert request.url.host == "boards-api.greenhouse.io"
        if request.url.path.endswith("/123"):
            return httpx.Response(
                200,
                json={
                    "title": "Backend Intern",
                    "company_name": "Example",
                    "location": {"name": "Shanghai"},
                    "content": "&lt;p&gt;Required skills: Python&lt;/p&gt;",
                },
            )
        return httpx.Response(
            200,
            json={
                "jobs": [
                    {"id": 123, "title": "Backend Intern", "location": {"name": "Shanghai"}},
                    {"id": 456, "title": "Frontend Intern", "location": {"name": "Beijing"}},
                ]
            },
        )

    app = create_app(library_path=tmp_path / "test.sqlite3")
    app.state.public_importer = PublicJobImporter(httpx.MockTransport(respond))
    client = TestClient(app)
    board = "https://job-boards.greenhouse.io/example"
    results = client.post("/library/import/search", json={"url": board, "query": "Shanghai"}).json()
    assert [hit["url"] for hit in results] == [board + "/jobs/123"]
    draft = client.post("/library/import/link", json={"url": results[0]["url"]}).json()
    assert draft["city"] == "Shanghai"
    assert "Required skills: Python" in draft["text"]
    assert client.get("/library/jobs").json() == []
    for url in [
        "https://127.0.0.1/",
        "https://job-boards.greenhouse.io@localhost/example/jobs/123",
        "https://job-boards.greenhouse.io:444/example/jobs/123",
    ]:
        assert client.post("/library/import/link", json={"url": url}).status_code == 422
    assert len(seen) == 2


def test_deduplicate_and_confirm_revision(tmp_path):
    client = TestClient(create_app(library_path=tmp_path / "test.sqlite3"))
    path = "/library/jobs"
    source = "https://example.com/job?id=12"
    a = client.post(path, json={"text": "Old JD", "source": source}).json()
    b = client.post(path, json={"text": "Old JD", "source": source + "&utm_source=x"}).json()
    assert a["id"] == b["id"]
    update = {"text": "New JD", "source": source}
    assert client.post(path, json=update).status_code == 409
    result = client.post(path + "?replace_existing=true", json=update).json()
    assert result["id"] == a["id"]
    revisions = client.get(f"{path}/{a['id']}/revisions").json()
    assert revisions[0]["text"] == "Old JD"
    c = client.post(path, json={"text": "New JD", "source": source.replace("12", "13")}).json()
    assert c["id"] != a["id"]


def test_screenshot_route_runs_real_local_ocr():
    client = TestClient(create_app())
    route = "/library/import/screenshots"
    invalid = client.post(route, files={"images": ("fake.png", b"no image", "image/png")})
    assert invalid.status_code == 422
    image = Image.new("RGB", (720, 180), "white")
    drawing = ImageDraw.Draw(image)
    drawing.text((30, 40), "Python Developer", font=ImageFont.load_default(size=48), fill="black")
    output = BytesIO()
    image.save(output, "PNG")
    recognized = client.post(route, files={"images": ("jd.png", output.getvalue(), "image/png")})
    assert recognized.status_code == 200, recognized.text
    assert "python" in recognized.json()["text"].lower()
