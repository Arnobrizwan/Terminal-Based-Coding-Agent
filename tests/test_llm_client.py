import pytest

from codeagent.llm_client import JSONExtractionError, OpenAIClient
from codeagent.models import ModelConfig, ModelProvider


class StubOpenAIClient(OpenAIClient):
    """Stubbed OpenAI client that bypasses real API calls."""

    def __init__(self, response: str):
        config = ModelConfig(
            provider=ModelProvider.PUTER,
            model_name="stub-model",
            temperature=0.0,
        )
        super().__init__(config)
        self._stub_response = response

    def _call_puter_api(self, *_, **__) -> str:  # type: ignore[override]
        return self._stub_response


def test_generate_intent_parses_code_block_json():
    response = """
Sure, here's the structured intent:

```json
{
  "intent": "modify",
  "target_files": ["app.py"],
  "description": "Update greeting message",
  "requires_execution": false,
  "reasoning": "User asked to change message"
}
```
"""
    client = StubOpenAIClient(response)
    intent = client.generate_intent("update greeting", context=None)

    assert intent.intent == "modify"
    assert intent.target_files == ["app.py"]


def test_generate_intent_missing_fields_raises():
    response = '{"intent": "modify"}'
    client = StubOpenAIClient(response)

    with pytest.raises(JSONExtractionError) as exc:
        client.generate_intent("update greeting", context=None)

    assert "validation" in str(exc.value).lower()


def test_analyze_error_validates_required_keys():
    response = '{"root_cause": "bug"}'
    client = StubOpenAIClient(response)

    with pytest.raises(JSONExtractionError) as exc:
        client.analyze_error("traceback", "print('hello')", context=None)

    assert "missing field" in str(exc.value).lower()
