"""Tests use a fake transport or HTTPX MockTransport, never a live model."""

import io
import json
from pathlib import Path

import httpx
import pytest
from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from pydantic import SecretStr, ValidationError

from app.core.config import Settings, load_settings
from app.core.exceptions import ConfigurationError, ModelCallError, StructuredOutputError
from app.core.logging import configure_logging, log_event
from app.schemas.common import MAX_JOBS_PER_REQUEST, Contract, NonEmptyText
from app.services.llm import LLMClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Answer(Contract):
    message: NonEmptyText


def settings(**overrides):
    values = dict(
        _env_file=None,
        llm_model="test-model",
        llm_api_key=SecretStr("synthetic-key"),
        llm_base_url=None,
        llm_structured_method="function_calling",
    )
    values.update(overrides)
    return Settings(**values)


class FakeModel:
    def __init__(self, response=None, error=None):
        self.response, self.error = response, error
        self.calls = 0

    def bind_tools(self, tools, **kwargs):
        self.schema, self.options = tools[0], kwargs
        return self

    def bind(self, **kwargs):
        self.options = kwargs
        return self

    def invoke(self, messages):
        self.calls += 1
        self.messages = messages
        if self.error:
            raise self.error
        return self.response


def test_missing_credentials_fail_before_model_creation():
    with pytest.raises(ConfigurationError, match="LLM_MODEL.*LLM_API_KEY"):
        LLMClient(settings(llm_model="", llm_api_key=SecretStr("")))


def test_invalid_config_values():
    for values in (
        {"max_jobs": 0},
        {"max_jobs": MAX_JOBS_PER_REQUEST + 1},
        {"max_repair_attempts": 3},
        {"request_timeout_seconds": 0},
        {"llm_base_url": "not-a-url"},
    ):
        with pytest.raises(ValidationError):
            settings(**values)


def test_shipped_env_example_loads_with_project_defaults(tmp_path, monkeypatch):
    """The template and the local .env must both satisfy the multi-JD contract.

    A stale MAX_JOBS value here is invisible to the rest of the suite because every
    other test constructs Settings explicitly; only a real load_settings() call fails.
    """
    for env_name in (".env", ".env.example"):
        env_path = PROJECT_ROOT / env_name
        if not env_path.is_file():
            continue
        for key in ("LLM_MODEL", "LLM_API_KEY", "MAX_JOBS", "MAX_REPAIR_ATTEMPTS"):
            monkeypatch.delenv(key, raising=False)
        config = Settings(_env_file=env_path)
        assert 1 <= config.max_jobs <= MAX_JOBS_PER_REQUEST, (
            f"{env_name} must keep MAX_JOBS within the {MAX_JOBS_PER_REQUEST}-JD bound"
        )
        assert config.max_jobs > 1, f"{env_name} must allow more than one JD per request"


def test_settings_load_env_file_and_hide_secret(tmp_path, monkeypatch):
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    env = tmp_path / ".env"
    env.write_text("LLM_MODEL=local-test\nLLM_API_KEY=private-value\n", encoding="utf-8")
    config = Settings(_env_file=env)
    assert config.llm_model == "local-test"
    assert "private-value" not in repr(config)
    assert "private-value" not in config.model_dump_json()


def test_load_settings_redacts_invalid_value(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "secret-invalid-endpoint")
    with pytest.raises(ConfigurationError) as error:
        load_settings()
    assert "llm_base_url" in str(error.value)
    assert "secret-invalid-endpoint" not in str(error.value)


def test_logging_allowlist_and_idempotence():
    stream = io.StringIO()
    configure_logging(stream=stream)
    logger = configure_logging(stream=stream)
    log_event(
        logger,
        "test.event",
        request_id="one",
        node="test",
        resume_text="private-resume",
        api_key="private-key",
        status="success",
    )
    lines = stream.getvalue().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["request_id"] == "one"
    assert "private-" not in lines[0]


def test_logging_timestamp_uses_configured_timezone(tmp_path, monkeypatch):
    monkeypatch.setenv("LOG_TIMEZONE", "Asia/Shanghai")
    logger = configure_logging(log_dir=tmp_path)
    log_event(logger, "timezone.check")
    payload = json.loads((tmp_path / "jobpilot.log").read_text(encoding="utf-8").splitlines()[-1])
    assert payload["timestamp"].endswith("+08:00")


def test_structured_success_and_usage_logged_without_prompt():
    stream = io.StringIO()
    configure_logging(stream=stream)
    fake = FakeModel(
        response=AIMessage(
            content="private-output",
            tool_calls=[
                {
                    "name": "Answer",
                    "args": {"message": "ok"},
                    "id": "call_test",
                    "type": "tool_call",
                }
            ],
            usage_metadata={
                "input_tokens": 3,
                "output_tokens": 2,
                "total_tokens": 5,
            },
        )
    )
    result = LLMClient(settings(), model=fake).structured(
        Answer,
        instruction="Extract only",
        text="private-resume",
        request_id="test",
    )
    assert result.message == "ok"
    assert fake.options == {"tool_choice": "auto"}
    events = [json.loads(line) for line in stream.getvalue().splitlines()]
    assert events[-1]["total_tokens"] == 5
    assert "private-" not in stream.getvalue()


@pytest.mark.parametrize(
    "response",
    [
        None,
        {"parsed": None},
        {"parsed": {"wrong": "field"}},
        {"parsed": {"message": "ok"}, "parsing_error": ValueError("private-payload")},
    ],
)
def test_invalid_structured_output_is_safe(response):
    with pytest.raises(StructuredOutputError) as error:
        LLMClient(settings(), model=FakeModel(response=response)).structured(
            Answer,
            instruction="Extract",
            text="private-resume",
            request_id="test",
        )
    assert "private" not in str(error.value)


def test_provider_failure_is_redacted_and_not_retried_by_wrapper():
    fake = FakeModel(error=RuntimeError("private-key private-resume"))
    with pytest.raises(ModelCallError) as error:
        LLMClient(settings(), model=fake).structured(
            Answer,
            instruction="Extract",
            text="private-resume",
            request_id="test",
        )
    assert "private" not in str(error.value)
    assert fake.calls == 1


class FallbackFakeModel:
    """function_calling 路径返回无效 tool call，json_object 路径返回带围栏 JSON。"""

    def __init__(self, payload):
        self.payload = payload
        self.mode = None
        self.calls = 0

    def bind_tools(self, tools, **kwargs):
        self.mode = "function_calling"
        self.options = kwargs
        return self

    def bind(self, **kwargs):
        self.mode = "json_object"
        self.options = kwargs
        return self

    def invoke(self, messages):
        self.calls += 1
        if self.mode == "function_calling":
            return AIMessage(
                content="",
                invalid_tool_calls=[
                    {
                        "name": "Answer",
                        "args": "{not json",
                        "error": "parse error",
                        "id": "call_1",
                        "type": "invalid_tool_call",
                    }
                ],
            )
        return AIMessage(
            content="```json\n" + json.dumps(self.payload, ensure_ascii=False) + "\n```"
        )


def test_function_calling_repairs_then_falls_back_to_json_object():
    fake = FallbackFakeModel(payload={"message": "recovered"})
    result = LLMClient(settings(), model=fake).structured(
        Answer,
        instruction="Extract",
        text="private-resume",
        request_id="test",
    )
    assert result.message == "recovered"
    # function_calling 失败 → 修复重试失败 → json_object 兜底成功。
    assert fake.calls == 3


class RepairFakeModel:
    """function_calling 首次无效，修复重试后返回合法 tool call。"""

    def __init__(self):
        self.attempts = 0
        self.options = None

    def bind_tools(self, tools, **kwargs):
        self.options = kwargs
        return self

    def invoke(self, messages):
        self.attempts += 1
        if self.attempts == 1:
            return AIMessage(
                content="",
                invalid_tool_calls=[
                    {
                        "name": "Answer",
                        "args": "{not json",
                        "error": "parse error",
                        "id": "call_1",
                        "type": "invalid_tool_call",
                    }
                ],
            )
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "Answer",
                    "args": {"message": "recovered"},
                    "id": "call_2",
                    "type": "tool_call",
                }
            ],
        )


def test_function_calling_repair_succeeds_without_fallback():
    fake = RepairFakeModel()
    result = LLMClient(settings(), model=fake).structured(
        Answer,
        instruction="Extract",
        text="private-resume",
        request_id="test",
    )
    assert result.message == "recovered"
    # 一次失败 + 一次修复成功，不触发 json_object 兜底。
    assert fake.attempts == 2


def test_real_adapter_with_mock_http_transport():
    """Exercise installed LangChain/OpenAI serialization without a network."""
    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "id": "synthetic",
                "object": "chat.completion",
                "created": 0,
                "model": "test-model",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_test",
                                    "type": "function",
                                    "function": {
                                        "name": "Answer",
                                        "arguments": '{"message":"ok"}',
                                    },
                                }
                            ],
                        },
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        model = ChatOpenAI(
            model="test-model",
            api_key="synthetic-key",
            http_client=http,
            base_url="https://example.invalid/v1",
            max_retries=0,
        )
        result = LLMClient(settings(), model=model).structured(
            Answer,
            instruction="Return a message",
            text="test",
            request_id="test",
        )
    assert result.message == "ok"
    assert requests[0]["tool_choice"] == "auto"
    assert requests[0]["tools"][0]["function"]["name"] == "Answer"


def test_local_retrieval_model_paths_are_configurable(tmp_path):
    config = settings(
        embedding_model_path=tmp_path / "embedding",
        embedding_device="cpu",
        reranker_model_path=tmp_path / "reranker",
    )
    assert config.embedding_model_path == tmp_path / "embedding"
    assert config.embedding_device == "cpu"
    assert config.reranker_model_path == tmp_path / "reranker"


def test_private_structured_call_never_captures_content_previews(tmp_path):
    stream = io.StringIO()
    configure_logging(stream=stream, log_dir=tmp_path)
    fake = FakeModel(
        response=AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "Answer",
                    "args": {"message": "SENTINEL-OUTPUT"},
                    "id": "private",
                    "type": "tool_call",
                }
            ],
        )
    )
    result = LLMClient(settings(log_capture_content=True), model=fake).structured(
        Answer,
        instruction="Extract",
        text="SENTINEL-INPUT",
        request_id="private",
        private=True,
    )
    assert result.message == "SENTINEL-OUTPUT"
    logs = stream.getvalue() + (tmp_path / "jobpilot.log").read_text(encoding="utf-8")
    assert "SENTINEL-INPUT" not in logs
    assert "SENTINEL-OUTPUT" not in logs
    assert '"input_preview"' not in logs
    assert '"output_preview"' not in logs


def test_structured_attempts_aggregate_all_three_usages():
    from eval.workbench_eval import Usage

    class UsageFallbackFakeModel(FallbackFakeModel):
        def invoke(self, messages):
            response = super().invoke(messages)
            response.usage_metadata = {"input_tokens": 10, "output_tokens": 2, "total_tokens": 12}
            return response

    stream = io.StringIO()
    configure_logging(stream=stream)
    fake = UsageFallbackFakeModel(payload={"message": "recovered"})
    result = LLMClient(settings(), model=fake).structured(
        Answer,
        instruction="Extract",
        text="synthetic",
        request_id="usage",
    )
    assert result.message == "recovered"
    events = [json.loads(line) for line in stream.getvalue().splitlines()]
    attempts = [event for event in events if event["event"] == "llm.attempt_finished"]
    completed = [event for event in events if event["event"] == "llm.completed"]
    assert len(attempts) == 3
    assert [event["attempt_no"] for event in attempts] == [1, 2, 3]
    assert [event["method"] for event in attempts] == ["function_calling"] * 2 + ["json_object"]
    assert len(completed) == 1
    assert completed[0]["input_tokens"] == 30
    assert completed[0]["output_tokens"] == 6
    usage = Usage()
    for event in events:
        usage.emit(type("Record", (), {"msg": event["event"], **event})())
    report = usage.report(None)
    assert report["operations"] == 1
    assert report["completed_calls"] == 3
    assert report["input_tokens"] == 30
    assert report["output_tokens"] == 6


def test_json_object_alias_and_transport_retry_accounting():
    assert settings(llm_structured_method="json_object").llm_structured_method == "json_object"

    class APIConnectionError(Exception):
        pass

    stream = io.StringIO()
    configure_logging(stream=stream)
    fake = FakeModel(error=APIConnectionError("synthetic transport failure"))
    with pytest.raises(ModelCallError):
        LLMClient(settings(llm_max_retries=1), model=fake).structured(
            Answer,
            instruction="Extract",
            text="synthetic",
            request_id="retry",
        )
    assert fake.calls == 2
    events = [json.loads(line) for line in stream.getvalue().splitlines()]
    attempts = [event for event in events if event["event"] == "llm.attempt_finished"]
    assert [event["attempt_no"] for event in attempts] == [1, 2]
    assert [event["result"] for event in attempts] == ["retry", "failed"]
