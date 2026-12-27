from dataclasses import replace
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.main import create_app
from tests.test_api import services


class FakeVectors:
    def embed_documents(self, texts):
        return [[1.0, 0.0] for _ in texts]


def test_material_lifecycle_and_quotes(tmp_path):
    def rank(query, texts):
        return [1 if "索引" in t else 0 for t in texts]

    app = create_app(
        replace(
            services(), matching_engine=SimpleNamespace(embedding=FakeVectors()), reranker=rank
        ),
        library_path=tmp_path / "test.db",
    )
    client = TestClient(app)
    url = "/library/materials"

    def search(skill):
        return client.post(url + "/search", json={"skill": skill}).json()

    assert search("Java") == {"hits": [], "reranked": False}
    ids = []
    for content in ["Redis 维护索引", "JavaScript 使用 Redis"]:
        r = client.post(url, json={"name": "项目", "content": content})
        assert r.status_code == 201 and "content" not in r.json()
        ids.append(r.json()["id"])
    assert len(client.get(url).json()) == 2
    assert not search("Java")["hits"]
    result = search("Redis")
    assert result["reranked"]
    hit = result["hits"][0]
    assert hit["quote"] == "Redis 维护索引" and hit["line"] == 1 and hit["doc_id"] == ids[0]
    app.state.services = replace(app.state.services, reranker=None)
    assert search("Redis")["reranked"] is False
    for identity in ids:
        assert client.delete(url + "/" + identity).status_code == 204
    assert search("Redis")["hits"] == []
    assert client.get("/library/resumes").json() == []
