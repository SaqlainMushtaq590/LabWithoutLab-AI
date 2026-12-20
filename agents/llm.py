import json
import math
import os
from typing import Type, TypeVar
from dotenv import load_dotenv
from groq import Groq
from pydantic import BaseModel, ValidationError

load_dotenv()

T = TypeVar("T", bound=BaseModel)

class ModelFailure(RuntimeError):
    """Expose only a safe error category and optional status code."""
    def __init__(self, error):
        self.invalid_response = isinstance(error, (ValidationError, json.JSONDecodeError))
        self.status_code = getattr(error, "status_code", None)
        self.retry_after = None
        if self.status_code == 429:
            # Read only the numeric delay. Never retain a response, request or key.
            headers = getattr(getattr(error, "response", None), "headers", {}) or {}
            try:
                delay = float(headers.get("retry-after", headers.get("Retry-After")))
                if math.isfinite(delay) and delay >= 0:
                    self.retry_after = max(1, math.ceil(delay))
            except (TypeError, ValueError, OverflowError):
                pass
        super().__init__("Model call failed: " + type(error).__name__)


def _client():
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Groq is not configured")
    return Groq(api_key=key, timeout=32.0, max_retries=0)

PRIMARY_MODEL = os.getenv("GROQ_MODEL_PRIMARY") or os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b"
FAST_MODEL = os.getenv("GROQ_MODEL_FAST", "openai/gpt-oss-20b")


def call_structured_llm(
    system_prompt: str,
    user_prompt: str,
    response_model: Type[T],
    *,
    model: str = PRIMARY_MODEL,
    temperature: float = 0.3,
    max_retries: int = 0,
) -> T:
    """
    Calls Groq API and returns a validated Pydantic object matching `response_model`.
    """
    client = _client()
    schema = response_model.model_json_schema()
    last_error = None

    for _ in range(max_retries + 1):
        try:
            completion = client.chat.completions.create(
                model=model,
                temperature=temperature,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": response_model.__name__,
                        "strict": False,
                        "schema": schema,
                    },
                },
            )
            content = completion.choices[0].message.content
            data = json.loads(content)
            return response_model.model_validate(data)
        except Exception as exc:
            last_error = exc
            if getattr(exc, "status_code", None) == 429:
                break

    raise ModelFailure(last_error) from None
