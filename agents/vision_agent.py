import base64
import json
import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from groq import Groq
from pydantic import BaseModel, Field

from .schemas import MaterialItem

load_dotenv()


class DetectedMaterials(BaseModel):
    materials: List[MaterialItem] = Field(
        default_factory=list,
        description="List of classroom or household materials visible in the image.",
    )
    notes: str = Field(
        default="",
        description="Brief note on image clarity or anything uncertain.",
    )


def _encode_image_to_base64(image_path: str) -> str:
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")
    return base64.b64encode(path.read_bytes()).decode("utf-8")


def _get_mime_type(image_path: str) -> str:
    ext = Path(image_path).suffix.lower()
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(ext, "image/jpeg")


def detect_materials_from_image(
    image_path: str,
    model: str | None = None,
) -> DetectedMaterials:
    """
    Takes a local image path, sends it to Groq Vision, and returns
    a validated DetectedMaterials object compatible with TeacherRequest.
    """
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY is missing in .env")

    vision_model = model or os.getenv(
        "GROQ_VISION_MODEL",
        "qwen/qwen3.8-27b",
    )

    client = Groq(api_key=api_key,
                  timeout=25.0, max_retries=0,
                  )
    base64_image = _encode_image_to_base64(image_path)
    mime_type = _get_mime_type(image_path)

    prompt = (
        "List each visible material once. Use singular names and counts as digits. Never guess a liquid volume. Identify all usable classroom, kitchen, or household items in this photo "
        "that could be used for a school science experiment (Grades 5-10). "
        "Return ONLY valid JSON matching this exact structure:\n"
        '{"materials": [{"name": "item name", "quantity": "estimated count or amount"}], '
        '"notes": "short note"}'
    )

    response = client.chat.completions.create(
        model=vision_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{base64_image}"
                        },
                    },
                ],
            }
        ],
        temperature=0.1,
        max_tokens=1200,
        response_format={"type": "json_object"},
    )

    raw_text = response.choices[0].message.content or "{}"
    data = json.loads(raw_text)
    return DetectedMaterials.model_validate(data)