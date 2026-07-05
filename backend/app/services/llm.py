import json
import asyncio
from typing import AsyncGenerator
from openai import AsyncOpenAI
# Placeholder import for google genai, assuming standard async usage
# from google import genai 
from app.core.config import settings

# Initialize clients if keys exist
openai_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY) if settings.OPENAI_API_KEY else None

from app.services.tools.registry import ToolRegistry
from app.services.tools.engine import ToolExecutionEngine
from sqlalchemy.ext.asyncio import AsyncSession

async def stream_openai(messages: list, model: str = "gpt-4", db: AsyncSession = None, user_id: int = None) -> AsyncGenerator[str, None]:
    if not openai_client:
        yield "data: " + json.dumps({"error": "OpenAI API key not configured"}) + "\n\n"
        return
        
    registry = ToolRegistry.get_instance()
    tools_schema = registry.get_all_schemas()
    
    # We might need to loop if a tool is called
    while True:
        try:
            kwargs = {
                "model": model,
                "messages": messages,
                "stream": False, # Setting to False for simpler tool call logic in prototype
            }
            if tools_schema:
                kwargs["tools"] = tools_schema
                kwargs["tool_choice"] = "auto"
                
            response = await openai_client.chat.completions.create(**kwargs)
            
            message = response.choices[0].message
            
            if message.tool_calls:
                # LLM wants to call a tool
                # Convert the message object to a dictionary for OpenAI compatibility
                msg_dict = message.model_dump(exclude_unset=True)
                messages.append(msg_dict)
                
                engine = ToolExecutionEngine(db, user_id)
                for tool_call in message.tool_calls:
                    function_name = tool_call.function.name
                    arguments = json.loads(tool_call.function.arguments)
                    
                    # Execute tool
                    tool_result = await engine.execute_tool(function_name, arguments)
                    
                    # OpenAI expects tool response in a specific format
                    messages.append({
                        "tool_call_id": tool_call.id,
                        "role": "tool",
                        "name": function_name,
                        "content": tool_result["content"],
                    })
                
                # Continue loop to send tool results back to LLM
                continue 
            else:
                # No tool calls, standard message. Yield as simulated stream for UI compatibility
                # In production, we'd handle streaming tool calls (which is complex).
                yield "data: " + json.dumps({"content": message.content}) + "\n\n"
                break
                
        except Exception as e:
            yield "data: " + json.dumps({"error": str(e)}) + "\n\n"
            break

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

async def generate_chat_stream(provider: str, model: str, messages: list, db: AsyncSession = None, user_id: int = None) -> AsyncGenerator[str, None]:
    """Unified generator router based on provider."""
    formatted_messages = []
    
    # Format messages depending on provider if needed (OpenAI format is standard here)
    for msg in messages:
        # Ignore tool messages in base format if provider doesn't support them. Openai handles them.
        formatted_messages.append({"role": msg["role"], "content": msg["content"]})
        
    if provider == "openai":
        async for chunk in stream_openai(messages, model, db, user_id): # Pass raw messages for OpenAI tool compatibility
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
