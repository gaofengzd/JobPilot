"""Retrieve only locally supplied quotes, never candidate facts."""

import logging
from threading import Lock

from app.business.matching_engine import skill_pattern
from app.core.logging import log_event
from app.rag.loader import KnowledgeDocument
from app.rag.splitter import split_documents
from app.rag.vectorstore import FaissVectorStore
from app.schemas.material import MaterialHit, MaterialResult

logger = logging.getLogger("jobpilot")


class LocalReranker:
    def __init__(self, settings):
        self.settings = settings
        self.model = None
        self.lock = Lock()

    def __call__(self, query, texts):
        with self.lock:
            if self.model is None:
                from sentence_transformers import CrossEncoder

                self.model = CrossEncoder(
                    str(self.settings.reranker_model_path),
                    device=self.settings.embedding_device,
                    local_files_only=True,
                    max_length=512,
                )
            return self.model.predict([(query, text) for text in texts], show_progress_bar=False)


def search_materials(rows, query, embedding, reranker):
    originals = {r["id"]: r["content"] for r in rows}
    documents = [KnowledgeDocument(r["id"], r["name"], r["content"]) for r in rows]
    term = skill_pattern(query.skill)
    chunks = [
        c
        for c in split_documents(documents, chunk_size=260, chunk_overlap=40)
        if term.search(c.content)
    ]
    if not chunks:
        log_event(logger, "materials.empty", node="personal", item_count=0)
        return MaterialResult(hits=[], reranked=False)
    index = FaissVectorStore(embedding)
    index.build(chunks)
    prompt = f"{query.skill} {query.context}".strip()
    matches = index.search(prompt, top_k=8)
    reranked = False
    try:
        scores = reranker(prompt, [m.content for m in matches])
        ranked = sorted(zip(scores, matches, strict=True), key=lambda x: float(x[0]), reverse=True)
        matches = [match for _, match in ranked]
        reranked = True
    except Exception as exc:
        log_event(
            logger,
            "materials.rerank.failed",
            node="personal",
            level=logging.WARNING,
            status="fallback",
            error_type=type(exc).__name__,
        )
    hits = []
    for match in matches:
        source = originals[match.doc_id]
        offset = source.find(match.content)
        if offset < 0 or any(hit.quote == match.content for hit in hits):
            continue
        hits.append(
            MaterialHit(
                doc_id=match.doc_id,
                source=match.source,
                chunk_id=match.chunk_id,
                quote=match.content,
                line=source.count("\n", 0, offset) + 1,
            )
        )
        if len(hits) == 3:
            break
    log_event(
        logger,
        "materials.searched",
        node="personal",
        item_count=len(hits),
        status="reranked" if reranked else "fallback",
    )
    return MaterialResult(hits=hits, reranked=reranked)
