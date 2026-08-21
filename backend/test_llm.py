from llm import parse_and_validate_llm_json, generate_summary_and_tags, LLMResponseError


def test_valid_json():
    raw = '{"summary": "A short summary.", "tags": ["notes", "meetings", "draft"]}'
    result = parse_and_validate_llm_json(raw)
    assert result == {
        "summary": "A short summary.",
        "tags": ["notes", "meetings", "draft"],
    }


def test_json_wrapped_in_code_fences():
    raw = """```json
{"summary": "Fenced summary", "tags": ["one", "two", "three"]}
```"""
    result = parse_and_validate_llm_json(raw)
    assert result["summary"] == "Fenced summary"
    assert result["tags"] == ["one", "two", "three"]


def test_malformed_json_returns_none():
    assert parse_and_validate_llm_json("{not json") is None
    assert parse_and_validate_llm_json("") is None
    assert parse_and_validate_llm_json("just some prose") is None


def test_wrong_tag_count_returns_none():
    too_few = '{"summary": "Ok", "tags": ["one", "two"]}'
    too_many = '{"summary": "Ok", "tags": ["a", "b", "c", "d"]}'
    assert parse_and_validate_llm_json(too_few) is None
    assert parse_and_validate_llm_json(too_many) is None


def test_empty_summary_or_tags_returns_none():
    empty_summary = '{"summary": "  ", "tags": ["a", "b", "c"]}'
    empty_tag = '{"summary": "Ok", "tags": ["a", "", "c"]}'
    assert parse_and_validate_llm_json(empty_summary) is None
    assert parse_and_validate_llm_json(empty_tag) is None


def test_generate_retries_once_then_succeeds(monkeypatch):
    calls = {"n": 0}

    def fake_client():
        return object()

    def fake_call(_client, _text, _system):
        calls["n"] += 1
        if calls["n"] == 1:
            return "not json"
        return '{"summary": "Recovered", "tags": ["a", "b", "c"]}'

    monkeypatch.setattr("llm._get_client", fake_client)
    monkeypatch.setattr("llm._call_model", fake_call)

    result = generate_summary_and_tags("hello world")
    assert result["summary"] == "Recovered"
    assert calls["n"] == 2


def test_generate_raises_after_two_invalid_responses(monkeypatch):
    monkeypatch.setattr("llm._get_client", lambda: object())
    monkeypatch.setattr("llm._call_model", lambda *_args: "still not json")

    try:
        generate_summary_and_tags("hello world")
        assert False, "expected LLMResponseError"
    except LLMResponseError:
        pass
