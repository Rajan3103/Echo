import httpx
from typing import List, Dict, Any
from app.models.llm import ModelInfo

OLLAMA_BASE_URL = "http://localhost:11434/api"

class OllamaClient:
    async def list_models(self) -> List[ModelInfo]:
        """Fetches installed models from Ollama."""
        try:
            async with httpx.AsyncClient() as client:
                res = await client.get(f"{OLLAMA_BASE_URL}/tags")
                if res.status_code == 200:
                    data = res.json()
                    models = []
                    for m in data.get("models", []):
                        size_gb = m.get("size", 0) / (1024**3)
                        models.append(ModelInfo(
                            name=m.get("name"),
                            size_gb=round(size_gb, 2),
                            modified_at=m.get("modified_at", ""),
                            digest=m.get("digest", "")
                        ))
                    return models
                return []
        except httpx.RequestError:
            # Ollama not running or installed
            return []

    async def pull_model(self, model_name: str) -> bool:
        """Initiates a model download. In a real app, this should stream the response."""
        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                # Fire and forget for MVP, wait for completion
                res = await client.post(f"{OLLAMA_BASE_URL}/pull", json={"name": model_name, "stream": False})
                return res.status_code == 200
        except httpx.RequestError:
            return False

    async def delete_model(self, model_name: str) -> bool:
        """Deletes a model."""
        try:
            async with httpx.AsyncClient() as client:
                res = await client.request("DELETE", f"{OLLAMA_BASE_URL}/delete", json={"name": model_name})
                return res.status_code == 200
        except httpx.RequestError:
            return False
