"""Process-local LRU per configured model, prompt and schema revision."""

import logging
from collections import OrderedDict
from hashlib import sha256
from threading import RLock

from app.core.logging import log_event

logger = logging.getLogger("jobpilot")


class Memo:
    def __init__(self, name, capacity):
        self.name = name
        self.capacity = capacity
        self.entries = OrderedDict()
        self.lock = RLock()

    def get(self, key):
        with self.lock:
            found = key in self.entries
            log_event(logger, "cache.lookup", node=self.name, status="hit" if found else "miss")
            if found:
                self.entries.move_to_end(key)
                return self.entries[key]
            return None

    def put(self, key, value):
        with self.lock:
            self.entries[key] = value
            self.entries.move_to_end(key)
            if len(self.entries) > self.capacity:
                self.entries.popitem(last=False)
                log_event(logger, "cache.evicted", node=self.name, status="evicted")


def digest(text):
    return sha256(text.encode()).digest()


def _component_key(component) -> tuple:
    llm = getattr(component, "llm", None)
    settings = getattr(llm, "settings", None)
    return (
        type(component).__qualname__,
        getattr(settings, "llm_model", None),
        getattr(settings, "llm_structured_method", None),
    )


class CachedResume:
    def __init__(self, parser):
        self.parser = parser
        self.memo = Memo("resume", 12)

    def parse_text(self, *args, **kwargs):
        return self.parser.parse_text(*args, **kwargs)

    def parse_document(self, document, *, request_id):
        key = digest(
            repr((_component_key(self.parser), document.source_id, document.lines, document.text))
        )
        profile = self.memo.get(key)
        if profile is None:
            profile = self.parser.parse_document(document, request_id=request_id)
            self.memo.put(key, profile)
        return profile.model_copy(deep=True)


class CachedJob:
    def __init__(self, analyzer):
        self.analyzer = analyzer
        self.memo = Memo("jd", 128)

    def analyze(self, text, *, job_index, source_id, request_id):
        key = digest(repr((_component_key(self.analyzer), text)))
        profile = self.memo.get(key)
        if profile is None:
            profile = self.analyzer.analyze(
                text, job_index=job_index, source_id=source_id, request_id=request_id
            )
            self.memo.put(key, profile)
        result = profile.model_copy(deep=True)
        result.job_index = job_index
        for ref in result.evidence:
            ref.source_id = source_id
        return result
