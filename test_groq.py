import httpx
from openai import OpenAI
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

# Pass a custom httpx client with SSL verification disabled
client = OpenAI(
    api_key=api_key,
    base_url="https://api.groq.com/openai/v1",
    http_client=httpx.Client(verify=False)
)

response = client.chat.completions.create(
    model="openai/gpt-oss-20b",  # also fix the model name (see note below)
    messages=[{"role": "user", "content": "Say hello"}]
)

print(response.choices[0].message.content)