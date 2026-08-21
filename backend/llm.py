import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError, ConnectTimeoutError, ReadTimeoutError

load_dotenv(Path(__file__).resolve().parent / ".env", override=True)

DEFAULT_MODEL = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
LLM_TIMEOUT_SECONDS = 20.0
MAX_TEXT_LENGTH = 8000


def _env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name, default)
    if value is None:
        return None
    cleaned = value.strip().strip("\ufeff").strip('"').strip("'")
    return cleaned or None

SYSTEM_PROMPT = """You summarize user-provided text and assign tags.

Return STRICT JSON only. No markdown, no code fences, no commentary.
The JSON object must have exactly this shape:
{"summary": "<concise summary>", "tags": ["tag-1", "tag-2", "tag-3"]}

Rules:
- summary: a non-empty string, 1-3 sentences.
- tags: an array of exactly 3 non-empty strings (lowercase kebab-case preferred).
"""

RETRY_SYSTEM_PROMPT = """Your previous reply was invalid. Return ONLY a raw JSON object, with no markdown fences and no extra text.

Required shape (exactly 3 tags):
{"summary": "<non-empty concise summary>", "tags": ["tag-one", "tag-two", "tag-three"]}
"""


class LLMConfigError(Exception):
    pass


class LLMTimeoutError(Exception):
    pass


class LLMResponseError(Exception):
    pass


def strip_markdown_fences(raw: str) -> str:
    text = (raw or "").strip()
    match = re.match(r"^```(?:json)?\s*\n?(.*?)\n?```$", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return text


def parse_and_validate_llm_json(raw: str) -> dict | None:
    """Parse model output into {summary, tags} or return None if invalid."""
    try:
        data = json.loads(strip_markdown_fences(raw))
    except (json.JSONDecodeError, TypeError, ValueError):
        return None

    if not isinstance(data, dict):
        return None

    summary = data.get("summary")
    tags = data.get("tags")

    if not isinstance(summary, str) or not summary.strip():
        return None
    if not isinstance(tags, list) or len(tags) != 3:
        return None
    if not all(isinstance(tag, str) and tag.strip() for tag in tags):
        return None

    return {
        "summary": summary.strip(),
        "tags": [tag.strip() for tag in tags],
    }


def _get_client():
    region = _env("AWS_REGION", "us-east-1") or "us-east-1"
    bedrock_token = _env("AWS_BEARER_TOKEN_BEDROCK") or _env("BEDROCK_API_KEY")
    aws_access = _env("AWS_ACCESS_KEY_ID")
    aws_secret = _env("AWS_SECRET_ACCESS_KEY")
    aws_session = _env("AWS_SESSION_TOKEN")

    config = Config(
        connect_timeout=5,
        read_timeout=int(LLM_TIMEOUT_SECONDS),
        retries={"max_attempts": 1},
    )
    kwargs = {"region_name": region, "config": config}

    if bedrock_token:
        os.environ["AWS_BEARER_TOKEN_BEDROCK"] = bedrock_token
    elif aws_access and aws_secret:
        kwargs["aws_access_key_id"] = aws_access
        kwargs["aws_secret_access_key"] = aws_secret
        if aws_session:
            kwargs["aws_session_token"] = aws_session
    else:
        raise LLMConfigError(
            "Bedrock credentials are not set. Add AWS_BEARER_TOKEN_BEDROCK (or BEDROCK_API_KEY), "
            "or AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY."
        )

    return boto3.client("bedrock-runtime", **kwargs)


def _extract_text(response: dict) -> str:
    parts = []
    for block in response.get("output", {}).get("message", {}).get("content", []) or []:
        text = block.get("text")
        if text:
            parts.append(text)
    return "".join(parts).strip()


def _call_model(client, user_text: str, system: str) -> str:
    model_id = _env("BEDROCK_MODEL_ID", DEFAULT_MODEL) or DEFAULT_MODEL
    try:
        response = client.converse(
            modelId=model_id,
            system=[{"text": system}],
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "text": f"Summarize and tag the following text:\n\n{user_text}",
                        }
                    ],
                }
            ],
            inferenceConfig={"maxTokens": 512},
        )
    except (ReadTimeoutError, ConnectTimeoutError) as exc:
        raise LLMTimeoutError("The AI request timed out.") from exc
    except ClientError as exc:
        err = exc.response.get("Error", {}) if getattr(exc, "response", None) else {}
        code = err.get("Code", "ClientError")
        msg = err.get("Message") or str(exc)
        raise LLMResponseError(f"The AI provider returned an error ({code}): {msg}") from exc
    except BotoCoreError as exc:
        raise LLMResponseError(f"The AI provider returned an error: {exc}") from exc

    text = _extract_text(response)
    if not text:
        raise LLMResponseError("The AI returned an empty response.")
    return text


def generate_summary_and_tags(text: str) -> dict:
    """Call Claude, parse/validate JSON, retry once if needed."""
    client = _get_client()
    raw = _call_model(client, text, SYSTEM_PROMPT)
    parsed = parse_and_validate_llm_json(raw)
    if parsed:
        return parsed

    raw_retry = _call_model(client, text, RETRY_SYSTEM_PROMPT)
    parsed_retry = parse_and_validate_llm_json(raw_retry)
    if parsed_retry:
        return parsed_retry

    raise LLMResponseError(
        "The AI returned an invalid response. Please try again."
    )
