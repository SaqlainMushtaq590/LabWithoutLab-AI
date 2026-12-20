import json
import os
from typing import Type, TypeVar
from dotenv import load_dotenv
from groq import Groq
from pydantic import BaseModel

load_dotenv()

T = TypeVar("T", bound=BaseModel)

def _client():
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Groq is not configured")
    return Groq(api_key=key, timeout=20.0, max_retries=0)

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

    raise RuntimeError(f"Could not obtain a valid {response_model.__name__} ({type(last_error).__name__})") from None
