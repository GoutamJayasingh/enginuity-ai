
import os

from app.core.llm_config import get_async_groq_client


async def generate_llm_response(
    messages: list[dict],
    tools: list[dict] | None = None,
    response_format: dict | None = None,
):

    client = get_async_groq_client()

    request_parameters = {
        "model": os.getenv(
            "GROQ_MODEL",
            "openai/gpt-oss-20b",
        ),
        "messages": messages,
        "temperature": 0.2,
    }

    if tools:
        request_parameters["tools"] = tools
        request_parameters["tool_choice"] = "auto"

    if response_format:
        request_parameters["response_format"] = response_format

    response = await client.chat.completions.create(
        **request_parameters
    )

    return response
