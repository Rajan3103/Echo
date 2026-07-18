from pydantic import BaseModel, Field
from typing import List, Optional

class HardwareProfile(BaseModel):
    has_gpu: bool = False
    gpu_name: str = "Unknown"
    vram_total_mb: int = 0
    ram_total_mb: int = 0
    recommended_quantization: str = "q4_0"

class ModelInfo(BaseModel):
    name: str
    size_gb: float
    modified_at: str
    digest: str

class BenchmarkResult(BaseModel):
    model: str
    prompt_eval_time_ms: float
    eval_time_ms: float
    tokens_per_second: float
    time_to_first_token_ms: float
