
import os
import base64
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq

load_dotenv(override=True)

api_key = os.getenv("GROQ_API_KEY")
model = os.getenv("GROQ_VISION_MODEL")

image_path = Path("materials.jpg")

if not image_path.exists():
    print("ERROR: materials.jpg not found.")
    raise SystemExit(1)

client = Groq(api_key=api_key)

encoded_image = base64.b64encode(
    image_path.read_bytes()
).decode("utf-8")

print("Testing vision model:", model)

try:
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Identify the visible materials in this image "
                            "that could be used in classroom science experiments. "
                            "List their names and estimated quantities. "
                            "Clearly mention any uncertainty. "
                            "Do not invent objects."
                        )
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{encoded_image}"
                        }
                    }
                ]
            }
        ],
        max_completion_tokens=2000
    )

    print("\nVision API Successful!\n")
    print(response.choices[0].message.content)

except Exception as error:
    print("Vision API test failed.")
    print(type(error).__name__)
    print(str(error).replace(api_key, "[REDACTED]"))
