import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv(override=True)

api_key = os.getenv("GROQ_API_KEY")
model = os.getenv("GROQ_MODEL")

client = Groq(api_key=api_key)

print("Testing model:", model)

try:
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": "Explain air pressure to a Grade 7 student in three sentences."
            }
        ],
        max_completion_tokens=1000
    )

    print("\nAPI Connection Successful!\n")
    print(response.choices[0].message.content)

except Exception as error:
    print("API test failed.")
    print(type(error).__name__)
    print(str(error).replace(api_key, "[REDACTED]"))