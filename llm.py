import os
import re
from dotenv import load_dotenv
import google.generativeai as genai
from google.generativeai.types import RequestOptions
from google import genai as genai_sdk
from google.genai import errors as genai_errors
import httpx2

load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

model = genai.GenerativeModel("gemini-3.5-flash-lite")
IMAGE_MODEL = "gemini-nano-banana-2.1"
IMAGE_REQUEST_PATTERN = re.compile(
    r"\b(?:diagram|flowchart|infographic)\b|"
    r"\b(?:image|picture|illustration)\s+(?:creation|generation|rendering)\b|"
    r"\b(?:generate|create|draw|make|design|show|render|visualize|visualise)\b"
    r".{0,50}\b(?:image|picture|illustration|chart|graph|diagram|flowchart|infographic)\b|"
    r"\b(?:image|picture|illustration|chart|graph|diagram|flowchart|infographic)\b"
    r".{0,50}\b(?:generate|create|draw|make|design|show|render|visualize|visualise)\b",
    re.IGNORECASE,
)


class ImageGenerationError(RuntimeError):
    pass


def ask_llm(question, code_chunks):
    context = "\n\n".join(
        f"File: {c['file']}\nFunction: {c['function']}\nCode:\n{c['code']}"
        for c in code_chunks
    )

    prompt = f"""You are a code assistant. Use ONLY the code context below to answer the question.

Code context:
{context}

Question: {question}

Answer clearly and concisely, referencing the specific function(s) involved.
"""

    response = model.generate_content(
        prompt,
        request_options=RequestOptions(timeout=90),
    )
    return response.text


def is_image_request(question):
    return bool(IMAGE_REQUEST_PATTERN.search(question))


def generate_image(question, code_chunks):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ImageGenerationError(
            "GEMINI_API_KEY must be configured to generate images."
        )

    context = "\n\n".join(
        f"File: {chunk['file']}\nFunction: {chunk['function']}\nCode:\n{chunk['code']}"
        for chunk in code_chunks
    )
    prompt = f"""Create a clear, readable image in response to the user's request.
When the request concerns this repository, use only the code context as factual
source material and do not invent entities, relationships, or behavior. For
diagrams, label components and relationships using the names from the context.

User request:
{question}

Code context:
{context}
"""

    try:
        client = genai_sdk.Client(api_key=api_key)
        interaction = client.interactions.create(
            model=IMAGE_MODEL,
            input=prompt,
            timeout=180,
        )
    except (
        genai_errors.APIError,
        genai_errors.ContinuationInterruptedError,
        httpx2.HTTPError,
    ) as error:
        raise ImageGenerationError(
            f"Gemini image generation failed: {error}"
        ) from error

    image = interaction.output_image
    if image is None or not image.data:
        raise ImageGenerationError(
            "Gemini completed the request without returning image data."
        )

    return {
        "data": image.data,
        "mime_type": image.mime_type or "image/png",
    }


if __name__ == "__main__":
    dummy_chunk = {
        "file": "sample.py",
        "function": "login",
        "code": '''def login(self, username, password):
    if username == "admin":
        return True
    return False''',
    }

    answer = ask_llm("how does login work", [dummy_chunk])
    print(answer)