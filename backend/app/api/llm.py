from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.llm_manager.hardware import get_hardware_profile
from app.services.llm_manager.ollama_client import OllamaClient
from app.services.llm_manager.benchmarker import ModelBenchmarker

router = APIRouter()
ollama = OllamaClient()
benchmarker = ModelBenchmarker()

class PullRequest(BaseModel):
    model_name: str

@router.get("/hardware")
async def get_hardware():
    return get_hardware_profile()

@router.get("/models")
async def list_models():
    models = await ollama.list_models()
    return {"models": models}

@router.post("/pull")
async def pull_model(req: PullRequest):
    success = await ollama.pull_model(req.model_name)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to pull model. Ensure Ollama is running.")
    return {"status": "success"}

@router.delete("/models/{model_name}")
async def delete_model(model_name: str):
    success = await ollama.delete_model(model_name)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to delete model.")
    return {"status": "success"}

@router.post("/benchmark")
async def benchmark_model(req: PullRequest):
    res = await benchmarker.benchmark_model(req.model_name)
    if res.tokens_per_second == 0:
        raise HTTPException(status_code=500, detail="Failed to benchmark model.")
    return res
