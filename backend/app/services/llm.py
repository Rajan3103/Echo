import json
import asyncio
from typing import AsyncGenerator
from openai import AsyncOpenAI
# Placeholder import for google genai, assuming standard async usage
# from google import genai 
from app.core.config import settings

# Initialize clients if keys exist
openai_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY) if settings.OPENAI_API_KEY else None

async def stream_openai(messages: list, model: str = "gpt-4") -> AsyncGenerator[str, None]:
    if not openai_client:
        yield "data: " + json.dumps({"error": "OpenAI API key not configured"}) + "\n\n"
        return
        
    try:
        stream = await openai_client.chat.completions.create(
            model=model,
            messages=messages,
            stream=True,
        )
        async for chunk in stream:
            content = chunk.choices[0].delta.content
            if content is not None:
                yield "data: " + json.dumps({"content": content}) + "\n\n"
    except Exception as e:
        yield "data: " + json.dumps({"error": str(e)}) + "\n\n"

async def stream_gemini(messages: list, model: str = "gemini-pro") -> AsyncGenerator[str, None]:
    # Placeholder for actual Gemini async stream logic
    if not settings.GEMINI_API_KEY:
         yield "data: " + json.dumps({"error": "Gemini API key not configured"}) + "\n\n"
         return
         
    yield "data: " + json.dumps({"content": "[Gemini streaming placeholder...]\n"}) + "\n\n"
    await asyncio.sleep(1)
    yield "data: " + json.dumps({"content": "This is a simulated stream."}) + "\n\n"

async def stream_ollama(messages: list, model: str = "llama3") -> AsyncGenerator[str, None]:
    # Placeholder for Ollama streaming using httpx
    import httpx
    try:
        async with httpx.AsyncClient() as client:
            async with client.stream(
                "POST", 
                f"{settings.OLLAMA_BASE_URL}/api/chat",
                json={"model": model, "messages": messages, "stream": True}
            ) as response:
                async for line in response.aiter_lines():
                    if line:
                        data = json.loads(line)
                        if "message" in data and "content" in data["message"]:
                            yield "data: " + json.dumps({"content": data["message"]["content"]}) + "\n\n"
    except Exception as e:
        yield "data: " + json.dumps({"error": f"Ollama connection error: {str(e)}"}) + "\n\n"

async def generate_chat_stream(provider: str, model: str, messages: list) -> AsyncGenerator[str, None]:
    """Unified generator router based on provider."""
    formatted_messages = []
    
    # Format messages depending on provider if needed (OpenAI format is standard here)
    for msg in messages:
        formatted_messages.append({"role": msg["role"], "content": msg["content"]})
        
    if provider == "openai":
        async for chunk in stream_openai(formatted_messages, model):
            yield chunk
    elif provider == "google":
        async for chunk in stream_gemini(formatted_messages, model):
            yield chunk
    elif provider == "ollama":
        async for chunk in stream_ollama(formatted_messages, model):
            yield chunk
    else:
        yield "data: " + json.dumps({"error": "Unknown provider"}) + "\n\n"
    
    # Signal completion
    yield "data: [DONE]\n\n"
